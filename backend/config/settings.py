import os
from datetime import timedelta
from ipaddress import ip_network
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from django.core.management.utils import get_random_secret_key
from dotenv import load_dotenv

from .database import postgres_settings

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR.parent / ".env")
ENVIRONMENT = os.getenv("DJANGO_ENV", "development")
if ENVIRONMENT not in {"development", "test", "production"}:
    raise ImproperlyConfigured("Unknown DJANGO_ENV.")
PRODUCTION = ENVIRONMENT == "production"
DEBUG = ENVIRONMENT == "development" and os.getenv("DJANGO_DEBUG", "false").lower() == "true"
SECRET_KEY = os.getenv("DJANGO_SECRET_KEY") or ("" if PRODUCTION else get_random_secret_key())

def env_list(key, fallback=""):
    return [value.strip() for value in os.getenv(key, fallback).split(",") if value.strip()]

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "" if PRODUCTION else "localhost,127.0.0.1,testserver")
if PRODUCTION and (len(SECRET_KEY) < 50 or not ALLOWED_HOSTS or "*" in ALLOWED_HOSTS):
    raise ImproperlyConfigured("Set a strong DJANGO_SECRET_KEY and explicit DJANGO_ALLOWED_HOSTS.")

DATABASES = {"default": postgres_settings(ENVIRONMENT)}
if DATABASES["default"]["HOST"] not in {"127.0.0.1", "::1", "localhost"}:
    DEBUG = False
try:
    TRUSTED_PROXY_NETWORKS = tuple(ip_network(value) for value in env_list("TRUSTED_PROXY_NETWORKS"))
    if any(network.prefixlen == 0 for network in TRUSTED_PROXY_NETWORKS):
        raise ValueError
except ValueError:
    raise ImproperlyConfigured("Configure explicit trusted proxy addresses or networks.") from None
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https") if TRUSTED_PROXY_NETWORKS else None
INSTALLED_APPS = [
    "django.contrib.admin", "django.contrib.auth", "django.contrib.contenttypes",
    "django.contrib.sessions", "django.contrib.messages", "django.contrib.staticfiles",
    "corsheaders", "rest_framework", "rest_framework_simplejwt.token_blacklist", "workspace", "students", "billing", "attendance", "notifications",
]
MIDDLEWARE = [
    "config.proxy.TrustedProxyHeaders",
    "django.middleware.security.SecurityMiddleware",
    "config.proxy.PrivateApiResponses",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
if PRODUCTION:
    MIDDLEWARE.insert(2, "whitenoise.middleware.WhiteNoiseMiddleware")
    WHITENOISE_ROOT = BASE_DIR.parent / "frontend" / "dist"
CORS_ALLOWED_ORIGINS = env_list("CORS_ALLOWED_ORIGINS")
CORS_URLS_REGEX = r"^/api/"
CORS_ALLOW_CREDENTIALS = True
CSRF_TRUSTED_ORIGINS = CORS_ALLOWED_ORIGINS
if PRODUCTION:
    from urllib.parse import urlsplit

    for origin in CORS_ALLOWED_ORIGINS:
        try:
            parsed = urlsplit(origin)
            valid = (parsed.scheme == "https" and parsed.hostname and not parsed.username and not parsed.password
                     and not parsed.path and not parsed.query and not parsed.fragment and "*" not in origin)
        except ValueError:
            valid = False
        if not valid:
            raise ImproperlyConfigured("Production CORS origins must be explicit HTTPS origins.")
ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]
if ENVIRONMENT == "test":
    PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": f"django.contrib.auth.password_validation.{validator}"}
    for validator in ("UserAttributeSimilarityValidator", "MinimumLengthValidator",
                      "CommonPasswordValidator", "NumericPasswordValidator")
]
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["workspace.auth_security.SessionAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "NUM_PROXIES": 0,
}
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=5),
    "REFRESH_TOKEN_LIFETIME": timedelta(hours=8),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "CHECK_REVOKE_TOKEN": True,
}
SESSION_COOKIE_SECURE = PRODUCTION
CSRF_COOKIE_SECURE = PRODUCTION
CSRF_COOKIE_HTTPONLY = True
SECURE_SSL_REDIRECT = PRODUCTION
SECURE_HSTS_SECONDS = 31536000 if PRODUCTION else 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = PRODUCTION and os.getenv("DJANGO_HSTS_INCLUDE_SUBDOMAINS") == "true"
SECURE_HSTS_PRELOAD = SECURE_HSTS_INCLUDE_SUBDOMAINS and os.getenv("DJANGO_HSTS_PRELOAD") == "true"
SECURE_REFERRER_POLICY = "same-origin"
SECURE_CONTENT_TYPE_NOSNIFF = True
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {"redacted_request": {"()": "config.logging_filters.RedactRequest"}},
    "handlers": {"redacted_http": {"class": "logging.StreamHandler", "filters": ["redacted_request"]}},
    "loggers": {
        name: {"handlers": ["redacted_http"], "propagate": False}
        for name in ("django.server", "django.request", "django.security")
    },
}
X_FRAME_OPTIONS = "DENY"
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
USE_TZ = True
TIME_ZONE = "Asia/Kolkata"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
SUPABASE_URL = os.getenv("SUPABASE_URL", "")
SUPABASE_STORAGE_SERVICE_KEY = os.getenv("SUPABASE_STORAGE_SERVICE_KEY", "")

SUPABASE_STUDENT_PHOTO_BUCKET = os.getenv("SUPABASE_STUDENT_PHOTO_BUCKET", "student-photos")
STUDENT_PHOTO_STORAGE = (
    "local" if ENVIRONMENT == "test" else os.getenv(
        "STUDENT_PHOTO_STORAGE", "supabase" if PRODUCTION or SUPABASE_URL else "local",
    )
)
STUDENT_PHOTO_ROOT = BASE_DIR.parent / ".local" / (
    "test-student-photos" if ENVIRONMENT == "test" else "student-photos"
)
