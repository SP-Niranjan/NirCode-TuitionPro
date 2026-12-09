"""Inspect the live catalog and API surface without returning application records."""
import json
import sys
from urllib.error import HTTPError
from urllib.request import Request, build_opener

import psycopg
from psycopg.conninfo import conninfo_to_dict

from verify_supabase import HTTPRedirectHandler, database, main, storage_metadata


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def report_catalog(values, cert):
    params = conninfo_to_dict(values["DATABASE_URL"])
    allowed = {k: params[k] for k in ("host", "user", "dbname", "password")}
    with psycopg.connect(**allowed, port=5432, sslmode="verify-full", sslrootcert=str(cert),
                         connect_timeout=5, options="-c default_transaction_read_only=on -c statement_timeout=12000") as conn:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT n.nspname, count(*) FILTER (WHERE c.relkind IN ('r', 'p')),
                       count(*) FILTER (WHERE c.relkind IN ('r', 'p') AND c.relrowsecurity),
                       (SELECT count(*) FROM pg_policies WHERE schemaname = n.nspname)
                FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname IN ('public', 'storage')
                GROUP BY n.nspname ORDER BY n.nspname
            """)
            for schema, tables, rls, policies in cursor.fetchall():
                print(f"{schema}: {tables} tables, {rls} with RLS, {policies} policies.")
            cursor.execute("""
                SELECT r.rolname,
                       count(*) FILTER (WHERE c.relkind = 'S' AND has_sequence_privilege(r.oid, c.oid, 'USAGE,SELECT,UPDATE')),
                       count(*) FILTER (WHERE c.relkind IN ('r','p') AND NOT c.relrowsecurity AND
                           (has_table_privilege(r.oid, c.oid, 'SELECT,INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER,MAINTAIN')
                           OR has_any_column_privilege(r.oid, c.oid, 'SELECT,INSERT,UPDATE,REFERENCES')))
                FROM pg_roles r CROSS JOIN pg_class c
                WHERE c.relnamespace = 'public'::regnamespace AND r.rolname IN ('anon','authenticated','service_role')
                GROUP BY r.rolname ORDER BY r.rolname
            """)
            for role, sequences, tables in cursor.fetchall():
                print(f"{role}: {sequences} accessible public sequences, {tables} granted public tables without RLS.")
            cursor.execute("""
                SELECT EXISTS (
                    SELECT FROM pg_db_role_setting d
                    CROSS JOIN LATERAL unnest(d.setconfig) AS cfg
                    WHERE d.setrole = 'authenticator'::regrole
                      AND d.setdatabase IN (0, (SELECT oid FROM pg_database WHERE datname = current_database()))
                      AND cfg LIKE 'pgrst.db_schemas=%'
                )
            """)
            print(f"Explicit authenticator schema setting visible: {cursor.fetchone()[0]}.")
            cursor.execute("SELECT count(*) FROM storage.objects WHERE bucket_id = 'student-photos'")
            print(f"Private student-photos objects: {cursor.fetchone()[0]}.")
            cursor.execute("SHOW server_version_num")
            print(f"Remote PostgreSQL version number: {cursor.fetchone()[0]}.")


def direct_tls(values, cert, project_host):
    params = conninfo_to_dict(values["DATABASE_URL"])
    with psycopg.connect(
        host="db." + project_host, user=params["user"].split(".", 1)[0], dbname=params["dbname"],
        password=params["password"], port=5432, sslmode="verify-full", sslrootcert=str(cert),
        connect_timeout=5, options="-c default_transaction_read_only=on",
    ) as conn:
        with conn.cursor() as cursor:
            cursor.execute("SELECT ssl FROM pg_stat_ssl WHERE pid = pg_backend_pid()")
            if not conn.pgconn.ssl_in_use or cursor.fetchone() != (True,):
                raise RuntimeError
    print("Direct database TLS verified.")


def data_api(values, project_host):
    key = values["SUPABASE_STORAGE_SERVICE_KEY"]
    headers = {"apikey": key}
    if not key.startswith("sb_secret_"):
        headers["Authorization"] = f"Bearer {key}"
    for label, path in (
        ("migration history", "/rest/v1/django_migrations?select=id&limit=0"),
        ("payments", "/rest/v1/billing_payment?select=id&limit=0"),
        ("GraphQL schema", "/graphql/v1?query=%7B__typename%7D"),
    ):
        request = Request(f"https://{project_host}{path}", headers=headers)
        try:
            with build_opener(NoRedirect()).open(request, timeout=8) as response:
                print(f"Data API probe for {label}: HTTP {response.status}.")
        except HTTPError as exc:
            try:
                code = json.loads(exc.read(4096)).get("code")
            except (ValueError, AttributeError):
                code = None
            detail = {
                "42501": "database privilege denial",
                "PGRST106": "PostgREST schema restriction",
                "PGRST205": "relation absent from the PostgREST schema cache",
            }.get(code, "cause unverified") if isinstance(code, str) else "cause unverified"
            print(f"Data API probe for {label}: HTTP {exc.code} ({detail}).")


if __name__ == "__main__":
    try:
        values, cert, host = main()
    except Exception as exc:
        print(f"Configuration check failed ({type(exc).__name__}).")
        sys.exit(1)
    failed = False
    for action, args in (
        (database, (values, cert)), (report_catalog, (values, cert)),
        (storage_metadata, (values, host)), (data_api, (values, host)),
        (direct_tls, (values, cert, host)),
    ):
        try:
            action(*args)
        except Exception as exc:
            failed = True
            print(f"{action.__name__} failed ({type(exc).__name__}).")
    sys.exit(int(failed))
