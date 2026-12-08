import pytest
from django.core.exceptions import ImproperlyConfigured

from config.database import postgres_settings


def test_remote_connection_always_verifies_tls(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://user@example.test/postgres?sslmode=disable")
    monkeypatch.setenv("DATABASE_SSLROOTCERT", "ca.cer")
    config = postgres_settings("development")
    assert config["OPTIONS"]["sslmode"] == "verify-full"
    assert config["OPTIONS"]["sslrootcert"] == "ca.cer"


def test_test_settings_reject_remote_and_unrelated_databases(monkeypatch):
    for uri in ("postgresql://test@example.test/tuitionpro_test",
                "postgresql://test@localhost/tuitionpro_dev"):
        monkeypatch.setenv("TEST_DATABASE_URL", uri)
        with pytest.raises(ImproperlyConfigured, match="loopback tuitionpro_test"):
            postgres_settings("test")
