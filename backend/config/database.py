import os
from pathlib import Path
from urllib.parse import urlsplit

from django.core.exceptions import ImproperlyConfigured
from psycopg.conninfo import conninfo_to_dict

LOOPBACK = {"localhost", "127.0.0.1", "::1"}


def postgres_settings(environment):
    testing = environment == "test"
    key = "TEST_DATABASE_URL" if testing else "DATABASE_URL"
    url = os.environ.get(key)
    if not url or not url.startswith(("postgresql://", "postgres://")):
        raise ImproperlyConfigured(f"Set {key} to a PostgreSQL connection URI.")
    try:
        if urlsplit(url).netloc.count("@") > 1:
            raise ValueError
        parts = conninfo_to_dict(url)
    except Exception:
        raise ImproperlyConfigured(f"{key} is invalid.") from None

    host = parts.get("host", "")
    name = parts.get("dbname", "")
    if not host or not name or not parts.get("user") or "," in host:
        raise ImproperlyConfigured(f"{key} must name one host, database and user.")
    if testing and (host not in LOOPBACK or name != "tuitionpro_test"):
        raise ImproperlyConfigured("Tests require a loopback tuitionpro_test database.")
    if environment == "production" and parts["user"].split(".", 1)[0] == "postgres":
        raise ImproperlyConfigured("Use a dedicated production database role.")
    try:
        max_age = int(os.getenv("DATABASE_CONN_MAX_AGE", "60")) if environment == "production" else 0
        if not 0 <= max_age <= 600:
            raise ValueError
    except ValueError:
        raise ImproperlyConfigured("DATABASE_CONN_MAX_AGE must be between 0 and 600 seconds.") from None
    remote = host not in LOOPBACK or environment == "production"
    options = {"sslmode": "verify-full" if remote else "prefer", "connect_timeout": 5}
    if testing:
        options["hostaddr"] = "::1" if host == "::1" else "127.0.0.1"
    if remote:
        certificate = os.environ.get("DATABASE_SSLROOTCERT")
        if not certificate or not Path(certificate).is_file():
            raise ImproperlyConfigured("Set DATABASE_SSLROOTCERT for verified PostgreSQL TLS.")
        options["sslrootcert"] = certificate

    database = {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": name,
        "USER": parts["user"],
        "PASSWORD": parts.get("password", ""),
        "HOST": host,
        "PORT": parts.get("port", "5432"),
        "OPTIONS": options,
        "CONN_MAX_AGE": max_age,
        "CONN_HEALTH_CHECKS": True,
    }
    if testing:
        database["TEST"] = {"NAME": "test_tuitionpro"}
    return database
