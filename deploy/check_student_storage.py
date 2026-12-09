"""Approval-gated synthetic Storage round-trip. No application rows are used."""
import argparse
import io
import json
import os
import secrets
import sys
from urllib.error import HTTPError
from urllib.request import Request, build_opener
from uuid import uuid4

from PIL import Image

from audit_supabase import NoRedirect
from verify_supabase import main, storage_metadata


def denied(url):
    try:
        with build_opener(NoRedirect()).open(Request(url), timeout=8):
            raise RuntimeError("Unexpected anonymous Storage access")
    except HTTPError as exc:
        if exc.code not in (400, 401, 403, 404):
            raise


def check(store):
    key = "_release-verification/" + uuid4().hex + ".jpg"
    fixture = io.BytesIO()
    Image.new("RGB", (16, 16), (64, 112, 160)).save(fixture, format="JPEG")
    data = fixture.getvalue()
    print(f"Synthetic object path: {key}")
    store.upload(key, data)
    try:
        if not secrets.compare_digest(store.fetch(key), data):
            raise RuntimeError("Retrieved object differed from synthetic JPEG")
        denied(store.base + f"public/{store.bucket}/{key}")
        denied(store.base + f"authenticated/{store.bucket}/{key}")
    finally:
        store.delete(key)
        request = Request(store.base + f"authenticated/{store.bucket}/{key}", headers=store.headers)
        try:
            with build_opener(NoRedirect()).open(request, timeout=8):
                raise RuntimeError("Synthetic object remained after cleanup")
        except HTTPError as exc:
            if exc.code == 400:
                result = json.loads(exc.read(2048))
                if str(result.get("statusCode")) != "404" and result.get("code") != "NoSuchKey":
                    raise
            elif exc.code != 404:
                raise
    print("Synthetic upload, matching retrieval, anonymous denial and exact-object cleanup passed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute-approved-round-trip", action="store_true")
    args = parser.parse_args()
    if not args.execute_approved_round_trip:
        print("Dry run. No upload or cleanup attempted.")
        sys.exit(0)
    try:
        values, cert, host = main()
        if not (os.getenv("EXPECTED_SUPABASE_PROJECT_REF") or values.get("EXPECTED_SUPABASE_PROJECT_REF")):
            raise RuntimeError("Dashboard project reference required")
        # The production adapter imports Django models.
        import django

        os.environ.update(DJANGO_SETTINGS_MODULE="config.settings", DJANGO_ENV="development",
                          DATABASE_URL=values["DATABASE_URL"], DATABASE_SSLROOTCERT=str(cert),
                          SUPABASE_URL=f"https://{host}",
                          SUPABASE_STORAGE_SERVICE_KEY=values["SUPABASE_STORAGE_SERVICE_KEY"],
                          SUPABASE_STUDENT_PHOTO_BUCKET="student-photos")
        django.setup()
        from students.photos import SupabasePhotos

        storage_metadata(values, host)
        check(SupabasePhotos())
    except Exception as exc:
        print(f"Storage check failed ({type(exc).__name__}). Review the synthetic path if one was printed.")
        sys.exit(1)
