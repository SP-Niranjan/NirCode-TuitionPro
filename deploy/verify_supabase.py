"""Run from the checkout to inventory V2 without writing database or Storage data."""
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from urllib.request import HTTPRedirectHandler, build_opener

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))


def main():
    from psycopg.conninfo import conninfo_to_dict

    values = dotenv_values(ROOT / ".env", interpolate=False)
    uri = values["DATABASE_URL"]
    parsed = urlsplit(uri)
    if (not uri.startswith("postgresql://") or parsed.netloc.count("@") != 1
            or not parsed.password or re.search(r"%(?![0-9a-fA-F]{2})", parsed.password)
            or not re.fullmatch(r"(?:[A-Za-z0-9._~!$&'()*+,;=:-]|%[0-9a-fA-F]{2})+", parsed.password)):
        raise ValueError
    parts = conninfo_to_dict(uri)
    host = parts["host"]
    direct = re.fullmatch(r"db\.([a-z0-9]+)\.supabase\.co", host)
    pooler = re.fullmatch(r"[a-z0-9-]+\.pooler\.supabase\.com", host)
    storage = urlsplit(values["SUPABASE_URL"])
    storage_match = re.fullmatch(r"([a-z0-9]+)\.supabase\.co", storage.netloc)
    ref = direct[1] if direct else parts["user"].partition(".")[2]
    if (not (direct or pooler) or parts.get("port", "5432") != "5432"
            or not storage_match or storage.scheme != "https" or storage.path not in {"", "/"}
            or storage.query or storage.fragment or not ref or ref != storage_match[1]):
        raise ValueError
    expected = os.getenv("EXPECTED_SUPABASE_PROJECT_REF") or values.get("EXPECTED_SUPABASE_PROJECT_REF")
    if expected and ref != expected:
        raise ValueError
    cert = Path(values["DATABASE_SSLROOTCERT"])
    if not cert.is_absolute():
        cert = ROOT / cert
    if not cert.is_file():
        raise FileNotFoundError
    print("PostgreSQL URI encoding, CA file and DB/Storage project reference match verified.")
    print("Dashboard project reference verified." if expected else "Dashboard project name was not independently verified.")
    print("Database login is the default privileged role." if parts["user"].split(".", 1)[0] == "postgres"
          else "Database login is distinct from the default privileged role.")
    return values, cert, storage.netloc


def database(values, cert):
    import django
    from django.db import connection, transaction
    from django.db.migrations.executor import MigrationExecutor

    os.environ.update(DJANGO_SETTINGS_MODULE="config.settings", DJANGO_ENV="development",
                      DATABASE_URL=values["DATABASE_URL"], DATABASE_SSLROOTCERT=str(cert))
    django.setup()
    options = connection.settings_dict["OPTIONS"]
    options["options"] = "-c default_transaction_read_only=on -c statement_timeout=12000"
    with transaction.atomic(), connection.cursor() as cursor:
        cursor.execute("SET TRANSACTION READ ONLY")
        cursor.execute("SELECT 1")
        if cursor.fetchone() != (1,) or not connection.connection.pgconn.ssl_in_use:
            raise RuntimeError
        print("Django SELECT 1 passed with verify-full and client TLS.")
        cursor.execute("SELECT tablename FROM pg_tables WHERE schemaname = 'public' ORDER BY 1")
        tables = [name for name, in cursor.fetchall()]
        print("Public tables:", ", ".join(tables) or "none")
        cursor.execute("""
            SELECT (SELECT count(*) FROM pg_constraint WHERE connamespace = 'public'::regnamespace),
                   (SELECT count(*) FROM pg_indexes WHERE schemaname = 'public'),
                   (SELECT ssl FROM pg_stat_ssl WHERE pid = pg_backend_pid())
        """)
        constraints, indexes, backend_tls = cursor.fetchone()
        print(f"Public constraints: {constraints}. Public indexes: {indexes}. Server-side TLS: {backend_tls}.")
        cursor.execute("""
            SELECT r.rolname, count(*) FILTER (
                WHERE has_table_privilege(r.oid, c.oid, 'SELECT,INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER')
                   OR has_any_column_privilege(r.oid, c.oid, 'SELECT,INSERT,UPDATE,REFERENCES')
            )
            FROM pg_roles r
            CROSS JOIN pg_class c
            WHERE r.rolname IN ('anon', 'authenticated', 'service_role')
              AND c.relnamespace = 'public'::regnamespace AND c.relkind IN ('r', 'p')
            GROUP BY r.rolname ORDER BY r.rolname
        """)
        print("Public tables with Data API role grants:", ", ".join(f"{role}={count}" for role, count in cursor.fetchall()))
        cursor.execute("""
            SELECT rolname FROM pg_roles
            WHERE rolname IN ('tuitionpro_migrate', 'tuitionpro_runtime') AND rolcanlogin
            ORDER BY rolname
        """)
        print("Prepared role names found:", ", ".join(name for name, in cursor.fetchall()) or "none")
        executor = MigrationExecutor(connection)
        executor.loader.check_consistent_history(connection)
        print("Applied migration count:", len(executor.loader.applied_migrations))
        print("Pending migrations:", ", ".join(
            f"{m.app_label}.{m.name}" for m, _ in executor.migration_plan(
                executor.loader.graph.leaf_nodes()
            )
        ) or "none")
        extras = executor.loader.applied_migrations.keys() - executor.loader.disk_migrations.keys()
        print("Applied migrations absent from checkout:", len(extras))


def storage_metadata(values, project_host):
    bucket = values.get("SUPABASE_STUDENT_PHOTO_BUCKET") or "student-photos"
    if bucket != "student-photos":
        raise ValueError
    secret = values["SUPABASE_STORAGE_SERVICE_KEY"]
    headers = {"apikey": secret}
    if not secret.startswith("sb_secret_"):
        headers["Authorization"] = f"Bearer {secret}"
    request = Request(f"https://{project_host}/storage/v1/bucket/{bucket}", headers=headers)
    # Refuse redirects so the privileged header is sent to the verified origin only.
    class NoRedirect(HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            return None

    with build_opener(NoRedirect()).open(request, timeout=8) as response:
        result = json.load(response)
    if result.get("public") is not False or result.get("id") != bucket:
        raise ValueError
    print("Backend Storage authentication and private student-photos bucket verified.")


if __name__ == "__main__":
    try:
        vals, ca, project_host = main()
    except Exception as exc:
        print(f"Local configuration check failed ({type(exc).__name__}).")
        sys.exit(1)
    failed = False
    for label, check, arg in (("Database", database, ca), ("Storage metadata", storage_metadata, project_host)):
        try:
            check(vals, arg)
        except Exception as exc:
            failed = True
            cause = exc.__cause__ or exc
            print(f"{label} failed ({type(cause).__name__}, status: {getattr(cause, 'code', None) or getattr(cause, 'sqlstate', None) or 'unavailable'}).")
    sys.exit(int(failed))
