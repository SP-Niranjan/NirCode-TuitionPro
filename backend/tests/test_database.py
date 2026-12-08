import pytest
from django.core.exceptions import ImproperlyConfigured

from config.database import postgres_settings


def test_remote_connection_always_verifies_tls(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", "postgresql://user@example.test/postgres?sslmode=disable")
    certificate = tmp_path / "ca.cer"
    certificate.touch()
    monkeypatch.setenv("DATABASE_SSLROOTCERT", str(certificate))
    config = postgres_settings("development")
    assert config["OPTIONS"]["sslmode"] == "verify-full"
    assert config["OPTIONS"]["sslrootcert"] == str(certificate)


def test_test_settings_reject_remote_and_unrelated_databases(monkeypatch):
    for uri in ("postgresql://test@example.test/tuitionpro_test",
                "postgresql://test@localhost/tuitionpro_dev"):
        monkeypatch.setenv("TEST_DATABASE_URL", uri)
        with pytest.raises(ImproperlyConfigured, match="loopback tuitionpro_test"):
            postgres_settings("test")

def test_production_rejects_default_database_owner(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://postgres.synthetic@pooler.example/postgres")
    with pytest.raises(ImproperlyConfigured, match="dedicated production database role"):
        postgres_settings("production")
