from django.conf import settings
from django.db import transaction
from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer, TokenRefreshSerializer
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.tokens import RefreshToken

from .models import AuditEvent, Membership
from .tenancy import centre_access, visible_centres

COOKIE = "tuitionpro_refresh"
COOKIE_PATH = "/api/auth/"


@method_decorator(csrf_protect, name="dispatch")
class AuthView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def get_authenticate_header(self, request):
        return "Bearer"

    def finalize_response(self, *args, **kwargs):
        response = super().finalize_response(*args, **kwargs)
        response["Cache-Control"] = "no-store"
        return response

    @staticmethod
    def token_response(data):
        response = Response({"access": data["access"]})
        response.set_cookie(
            COOKIE, data["refresh"], httponly=True, secure=settings.PRODUCTION,
            samesite="Strict", path=COOKIE_PATH,
            max_age=int(api_settings.REFRESH_TOKEN_LIFETIME.total_seconds()),
        )
        return response


class CsrfView(AuthView):
    def get(self, request):
        return Response({"csrfToken": get_token(request)})


class LoginView(AuthView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request):
        serializer = TokenObtainPairSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        AuditEvent.objects.create(actor=serializer.user, action="auth.login")
        return self.token_response(serializer.validated_data)


class RefreshView(AuthView):
    def post(self, request):
        serializer = TokenRefreshSerializer(data={"refresh": request.COOKIES.get(COOKIE, "")})
        try:
            if serializer.is_valid():
                return self.token_response(serializer.validated_data)
        except (AuthenticationFailed, TokenError):
            pass
        return Response({"detail": "Session expired. Sign in again."}, status=401)


class LogoutView(AuthView):
    def post(self, request):
        if cookie := request.COOKIES.get(COOKIE):
            try:
                RefreshToken(cookie).blacklist()
            except TokenError:
                pass
        response = Response(status=204)
        response.delete_cookie(COOKIE, path=COOKIE_PATH, samesite="Strict")
        return response


class AccountView(APIView):
    def get(self, request):
        user = request.user
        return Response({
            "username": user.get_username(),
            "platformRole": "super_admin" if user.is_superuser else None,
            "centres": list(visible_centres(user).values("id", "name", "slug")),
        }, headers={"Cache-Control": "no-store"})


class CentreName(serializers.Serializer):
    name = serializers.CharField(max_length=160)


class CentreView(APIView):
    @staticmethod
    def response(centre, role):
        return Response({"id": centre.pk, "name": centre.name, "slug": centre.slug, "role": role},
                        headers={"Cache-Control": "no-store"})

    def get(self, request, centre_id):
        centre, role = centre_access(request.user, centre_id)
        return self.response(centre, role)

    @transaction.atomic
    def patch(self, request, centre_id):
        centre, role = centre_access(request.user, centre_id)
        if role not in ("super_admin", Membership.Role.ADMINISTRATOR):
            raise PermissionDenied()
        serializer = CentreName(data=request.data)
        serializer.is_valid(raise_exception=True)
        centre.name = serializer.validated_data["name"]
        centre.save(update_fields=["name", "updated_at"])
        AuditEvent.objects.create(actor=request.user, centre=centre, action="centre.rename")
        return self.response(centre, role)
