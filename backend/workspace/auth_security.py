from datetime import timedelta
from ipaddress import ip_address

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import connection
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.utils import get_md5_hash_password

from .models import LoginSession


def client_address(request):
    raw = request.META.get("REMOTE_ADDR", "")
    try:
        address = ip_address(raw)
        if any(address in network for network in settings.TRUSTED_PROXY_NETWORKS):
            # The directly connected trusted proxy must append its peer address.
            address = ip_address(request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[-1].strip())
        return str(address)
    except ValueError:
        return "unknown"


def allow_login(request):
    key = salted_hmac("tuitionpro.login", client_address(request), algorithm="sha256").hexdigest()
    now = timezone.now()
    cutoff = now - timedelta(seconds=60)
    with connection.cursor() as cursor:
        cursor.execute("""
            INSERT INTO workspace_loginwindow (client_key, started_at, attempts)
            VALUES (%s, %s, 1)
            ON CONFLICT (client_key) DO UPDATE
            SET attempts = CASE WHEN workspace_loginwindow.started_at <= %s THEN 1
                                ELSE workspace_loginwindow.attempts + 1 END,
                started_at = CASE WHEN workspace_loginwindow.started_at <= %s THEN EXCLUDED.started_at
                                  ELSE workspace_loginwindow.started_at END
            WHERE workspace_loginwindow.started_at <= %s OR workspace_loginwindow.attempts < 15
            RETURNING attempts
        """, [key, now, cutoff, cutoff, cutoff])
        return cursor.fetchone() is not None


def new_session_tokens(user):
    session = LoginSession.objects.create(user=user, expires_at=timezone.now() + api_settings.REFRESH_TOKEN_LIFETIME)
    refresh = RefreshToken.for_user(user)
    refresh["sid"] = str(session.pk)
    # Simple JWT creates its outstanding row before custom claims are attached.
    from rest_framework_simplejwt.token_blacklist.models import OutstandingToken

    OutstandingToken.objects.filter(jti=refresh[api_settings.JTI_CLAIM]).update(token=str(refresh))
    return {"access": str(refresh.access_token), "refresh": str(refresh)}


def find_session(token, *, locked=False, include_revoked=False):
    rows = LoginSession.objects.select_related("user")
    if locked:
        rows = rows.select_for_update(of=("self",))
    if not include_revoked:
        rows = rows.filter(revoked_at__isnull=True, expires_at__gt=timezone.now())
    try:
        return rows.get(pk=token["sid"], user_id=token[api_settings.USER_ID_CLAIM])
    except (KeyError, LoginSession.DoesNotExist, ValidationError, ValueError, TypeError):
        raise AuthenticationFailed("Session expired. Sign in again.") from None


def validate_owner(token, user):
    if not user.is_active or not constant_time_compare(
        str(token.get(api_settings.REVOKE_TOKEN_CLAIM, "")), get_md5_hash_password(user.password)
    ):
        raise AuthenticationFailed("Session expired. Sign in again.")


class SessionAuthentication(JWTAuthentication):
    def get_user(self, validated_token):
        user = find_session(validated_token).user
        validate_owner(validated_token, user)
        return user
