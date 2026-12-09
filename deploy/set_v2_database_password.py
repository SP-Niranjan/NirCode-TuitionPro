"""Verify a hidden password against V2 and save it in the private project dotenv."""
import getpass
import re
import subprocess
import sys
import warnings
from urllib.parse import quote, urlsplit

import psycopg
from psycopg.conninfo import conninfo_to_dict

from verify_supabase import ROOT, main


def update():
    if not sys.stdin.isatty():
        raise RuntimeError
    subprocess.run(["git", "check-ignore", "-q", "--", ".env"], cwd=ROOT, check=True)
    if subprocess.check_output(["git", "ls-files", "--", ".env"], cwd=ROOT):
        raise RuntimeError
    path = ROOT / ".env"
    original = path.read_bytes()
    values, ca, _ = main()
    if not values.get("EXPECTED_SUPABASE_PROJECT_REF"):
        raise RuntimeError
    uri = values["DATABASE_URL"]
    parsed = urlsplit(uri)
    user_info, _, endpoint = parsed.netloc.rpartition("@")
    raw_user, _, _ = user_info.partition(":")
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        password = getpass.getpass("Enter the working V2 PostgreSQL password: ")
    candidate = parsed._replace(netloc=f"{raw_user}:{quote(password, safe='')}@{endpoint}").geturl()
    params = conninfo_to_dict(candidate)
    with psycopg.connect(
        **{name: params[name] for name in ("host", "user", "dbname", "password")},
        port=5432, sslmode="verify-full", sslrootcert=str(ca), connect_timeout=8,
        options="-c default_transaction_read_only=on",
    ) as conn:
        if conn.execute("SELECT 1").fetchone() != (1,) or not conn.pgconn.ssl_in_use:
            raise RuntimeError
    pattern = rb"(?m)^((?:\xef\xbb\xbf)?[ \t]*(?:export[ \t]+)?DATABASE_URL[ \t]*=)[^\r\n]*"
    updated, count = re.subn(pattern, lambda match: match[1] + candidate.encode("utf-8"), original)
    if count != 1 or path.read_bytes() != original:
        raise RuntimeError
    path.write_bytes(updated)
    print("V2 authentication and verify-full SELECT 1 passed. DATABASE_URL saved privately.")


if __name__ == "__main__":
    try:
        update()
    except (Exception, KeyboardInterrupt):
        print("Password verification or private update failed.")
        sys.exit(1)
