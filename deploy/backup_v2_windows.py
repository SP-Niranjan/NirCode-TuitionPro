"""Create a Windows user-bound encrypted V2 backup and verify a disposable restore."""
import base64
import csv
import hashlib
import os
import re
import secrets
import socket
import subprocess
import sys
import tempfile
from pathlib import Path
from uuid import uuid4

import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict

from verify_supabase import ROOT, main


def run(args, env=None, data=None, timeout=240, quiet=False, cwd=None):
    result = subprocess.run(args, env=env, input=data, stdout=subprocess.DEVNULL if quiet else subprocess.PIPE,
                            stderr=subprocess.DEVNULL if quiet else subprocess.PIPE,
                            stdin=subprocess.DEVNULL if data is None else None,
                            timeout=timeout, cwd=cwd)
    if result.returncode:
        status = next((category for category in (
            b'already exists', b'does not exist', b'could not find block', b'could not read',
            b'permission denied', b'failed to connect', b'unsupported version',
        ) if category in (result.stderr or b"")), b"redacted")
        raise RuntimeError(f"{Path(args[0]).name} returned {result.returncode} ({status.decode()})")
    return result.stdout


def protect_directory(path):
    sid = next(csv.reader(run(["whoami", "/user", "/fo", "csv", "/nh"]).decode().splitlines()))[1]
    run(["icacls", str(path), "/inheritance:r", "/grant:r", f"*{sid}:(OI)(CI)F",
         "*S-1-5-18:(OI)(CI)F"])


def dpapi(data, operation):
    command = (
        "$ErrorActionPreference='Stop'; Add-Type -AssemblyName System.Security; "
        "$data=[Convert]::FromBase64String([Console]::In.ReadToEnd()); "
        f"$result=[Security.Cryptography.ProtectedData]::{operation}"
        "($data,$null,[Security.Cryptography.DataProtectionScope]::CurrentUser); "
        "[Console]::Write([Convert]::ToBase64String($result))"
    )
    return base64.b64decode(run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
                                data=base64.b64encode(data)), validate=True)


def baseline(conn):
    with conn.cursor() as cursor:
        cursor.execute("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY 1")
        tables = [row[0] for row in cursor.fetchall()]
        counts = {}
        for name in tables:
            cursor.execute(sql.SQL("SELECT count(*) FROM public.{}").format(sql.Identifier(name)))
            counts[name] = cursor.fetchone()[0]
        cursor.execute("SELECT app, name FROM public.django_migrations ORDER BY 1,2")
        migrations = cursor.fetchall()
        cursor.execute("""
            SELECT
              (SELECT sum(base_total) FROM public.billing_monthlybill),
              (SELECT sum(amount) FROM public.billing_payment WHERE reversed_at IS NULL),
              (SELECT sum(amount) FROM public.billing_payment WHERE reversed_at IS NOT NULL),
              (SELECT sum(amount) FROM public.billing_paymentallocation),
              (SELECT count(*) FROM public.billing_paymentallocation a
               JOIN public.billing_payment p ON p.id = a.payment_id
               JOIN public.billing_monthlybill b ON b.id = a.bill_id
               JOIN public.students_student s ON s.id = b.student_id
               WHERE p.centre_id <> s.centre_id OR p.student_id <> b.student_id),
              (SELECT count(*) FROM pg_constraint WHERE connamespace = 'public'::regnamespace),
              (SELECT count(*) FROM pg_indexes WHERE schemaname = 'public')
        """)
        return counts, migrations, cursor.fetchone()


def local_restore(tools, archive, listing, expected, parent, env):
    with tempfile.TemporaryDirectory(prefix="restore-", dir=parent) as temp:
        work = Path(temp).resolve()
        if work.parent != parent.resolve():
            raise RuntimeError("Unexpected local restore path")
        protect_directory(work)
        cluster = work / "pg"
        password = secrets.token_hex(32)
        password_file = work / "init-password"
        password_file.write_text(password + "\n", encoding="ascii")
        run([tools / "initdb.exe", "-D", str(cluster), "-U", "postgres", "-A", "scram-sha-256",
             f"--pwfile={password_file}", "--locale=C", "--encoding=UTF8"], env)
        password_file.unlink()
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        control = [tools / "pg_ctl.exe", "-D", str(cluster), "-w", "-t", "25"]
        with (cluster / "postgresql.conf").open("a", encoding="ascii") as config:
            config.write(f"\nlisten_addresses = '127.0.0.1'\nport = {port}\n")
        run([*control, "-l", str(work / "server.log"), "start"], env, timeout=40, quiet=True)
        try:
            params = {"host": "127.0.0.1", "port": port, "user": "postgres",
                      "password": password, "dbname": "tuitionpro_recovery", "sslmode": "disable"}
            local_env = env | {f"PG{name.upper()}": str(value) for name, value in params.items()}
            run([tools / "createdb.exe", "tuitionpro_recovery"], local_env)
            toc = work / "restore.list"
            # A new PostgreSQL database has public already. Keep all application objects.
            toc.write_bytes(b"\n".join(line for line in listing.splitlines()
                                       if not re.match(rb"^\d+; \d+ \d+ SCHEMA - public ", line)) + b"\n")
            run([tools / "pg_restore.exe", "--exit-on-error", "--single-transaction", "--no-owner",
                 "--no-privileges", "--use-list", str(toc), "--dbname", "tuitionpro_recovery"], local_env, archive)
            with psycopg.connect(**params) as conn:
                if baseline(conn) != expected:
                    raise RuntimeError("Restore metadata or ledger mismatch")
        finally:
            run([*control, "-m", "fast", "stop"], env, timeout=40, quiet=True)


def backup(tools, values, ca, host, parent):
    source = conninfo_to_dict(values["DATABASE_URL"])
    env = {key: value for key, value in os.environ.items() if not key.upper().startswith("PG")}
    params = {"host": "db." + host, "port": 5432, "user": source["user"].split(".", 1)[0],
              "dbname": source["dbname"], "password": source["password"], "sslmode": "verify-full",
              "sslrootcert": str(ca), "connect_timeout": 8}
    dump_env = env | {f"PG{name.upper()}": str(value) for name, value in params.items()}
    with psycopg.connect(**params) as conn, conn.cursor() as cursor:
        cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        cursor.execute("SELECT ssl, pg_export_snapshot() FROM pg_stat_ssl WHERE pid = pg_backend_pid()")
        server_tls, snapshot = cursor.fetchone()
        if not server_tls or not conn.pgconn.ssl_in_use:
            raise RuntimeError("Direct TLS required")
        cursor.execute("SELECT count(*) FROM storage.objects")
        if cursor.fetchone()[0]:
            raise RuntimeError("A separate approved object backup is required")
        expected = baseline(conn)
        archive = run([tools / "pg_dump.exe", "--format=custom", "--schema=public", "--no-password",
                       "--snapshot", snapshot], dump_env)
    destination = parent / f"v2-{uuid4().hex}"
    destination.mkdir()
    protect_directory(destination)
    encrypted = destination / "application.pgcustom.dpapi"
    with encrypted.open("xb") as output:
        output.write(dpapi(archive, "Protect"))
    ciphertext = encrypted.read_bytes()
    restored_archive = dpapi(ciphertext, "Unprotect")
    if not secrets.compare_digest(hashlib.sha256(archive).digest(), hashlib.sha256(restored_archive).digest()):
        raise RuntimeError("Archive authentication failed")
    listing = run([tools / "pg_restore.exe", "--list"], env, restored_archive)
    if not listing or not restored_archive.startswith(b"PGDMP"):
        raise RuntimeError("Archive inventory failed")
    checksum = hashlib.sha256(ciphertext).hexdigest()
    (destination / "sha256.txt").write_text(checksum + "\n", encoding="ascii")
    print(f"Encrypted backup saved at {encrypted.relative_to(ROOT)}.", flush=True)
    local_restore(tools, restored_archive, listing, expected, destination, env)
    print("Verified encrypted archive, all table counts, migration identities, schema totals and ledger aggregates.")
    print("Storage object inventory was empty. Disposable local restore removed.")


if __name__ == "__main__":
    try:
        tool_dir = Path(sys.argv[1]).resolve(strict=True)
        values, cert, host = main()
        backup_root = (ROOT / ".local" / "v2-backups").resolve()
        if not backup_root.is_relative_to((ROOT / ".local").resolve()):
            raise RuntimeError("Unexpected backup destination")
        backup_root.mkdir(exist_ok=True)
        protect_directory(backup_root)
        backup(tool_dir, values, cert, host, backup_root)
    except Exception as exc:
        print(f"Backup or restore check failed ({type(exc).__name__}).")
        if isinstance(exc, RuntimeError):
            # RuntimeError messages are created only by this script and contain no private data.
            print(str(exc))
        sys.exit(1)
