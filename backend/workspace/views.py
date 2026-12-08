from django.conf import settings
from django.contrib.auth import get_user_model, password_validation
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.middleware.csrf import get_token
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.tokens import RefreshToken, UntypedToken

from .auth_security import allow_login, find_session, new_session_tokens, validate_owner
from .models import AuditEvent, LoginSession, Membership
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


class Credentials(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(max_length=1024, trim_whitespace=False, write_only=True)


def revoke_cookie(request):
    if cookie := request.COOKIES.get(COOKIE):
        try:
            token = UntypedToken(cookie)
            if token[api_settings.TOKEN_TYPE_CLAIM] == "refresh":
                session = find_session(token, locked=True)
                session.revoked_at = timezone.now()
                session.save(update_fields=["revoked_at"])
        except (AuthenticationFailed, KeyError, TokenError):
            pass


class LoginView(AuthView):
    def post(self, request):
        if not allow_login(request):
            return Response({"detail": "Too many login attempts. Try again shortly."},
                            status=429, headers={"Retry-After": "60"})
        form = Credentials(data=request.data)
        form.is_valid(raise_exception=True)
        from django.contrib.auth import authenticate

        user = authenticate(request=request, **form.validated_data)
        if user is None:
            raise AuthenticationFailed("Invalid username or password.")
        with transaction.atomic():
            revoke_cookie(request)
            data = new_session_tokens(user)
            AuditEvent.objects.create(actor=user, action="auth.login")
        return self.token_response(data)


class RefreshView(AuthView):
    @transaction.atomic
    def post(self, request):
        cookie = request.COOKIES.get(COOKIE)
        if cookie:
            try:
                token = RefreshToken(cookie)
                session = find_session(token, locked=True)
                validate_owner(token, session.user)
                # Rotation must recheck the blacklist after acquiring the session lock.
                serializer = TokenRefreshSerializer(data={"refresh": cookie})
                serializer.is_valid(raise_exception=True)
                return self.token_response(serializer.validated_data)
            except (AuthenticationFailed, TokenError):
                pass
        return Response({"detail": "Session expired. Sign in again."}, status=401)


class LogoutView(AuthView):
    @transaction.atomic
    def post(self, request):
        revoke_cookie(request)
        response = Response(status=204)
        response.delete_cookie(COOKIE, path=COOKIE_PATH, samesite="Strict")
        return response


class PasswordForm(serializers.Serializer):
    current_password = serializers.CharField(max_length=1024, trim_whitespace=False, write_only=True)
    new_password = serializers.CharField(max_length=1024, trim_whitespace=False, write_only=True)


class PasswordView(APIView):
    @transaction.atomic
    def post(self, request):
        form = PasswordForm(data=request.data)
        form.is_valid(raise_exception=True)
        user = get_user_model().objects.select_for_update(no_key=True).get(pk=request.user.pk)
        if not user.check_password(form.validated_data["current_password"]):
            raise serializers.ValidationError({"current_password": "Current password is incorrect."})
        password = form.validated_data["new_password"]
        try:
            password_validation.validate_password(password, user=user)
        except DjangoValidationError as error:
            raise serializers.ValidationError({"new_password": error.messages}) from None
        if user.check_password(password):
            raise serializers.ValidationError({"new_password": "Choose a different password."})
        user.set_password(password)
        user.save(update_fields=["password"])
        LoginSession.objects.filter(user=user, revoked_at__isnull=True).update(revoked_at=timezone.now())
        AuditEvent.objects.create(actor=user, action="auth.password.change")
        response = Response(status=204, headers={"Cache-Control": "no-store"})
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
        return Response({"id": centre.pk, "name": centre.name, "slug": centre.slug, "role": role, "has_logo": bool(centre.logo_key)},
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
