import io
import json

import pytest

from students.photos import PhotoUnavailable, SupabasePhotos


@pytest.mark.parametrize("key,legacy", [("sb_secret_synthetic", False), ("synthetic.legacy.jwt", True)])
def test_supabase_private_storage_http_contract(settings, monkeypatch, key, legacy):
    settings.SUPABASE_URL = "https://synthetic.supabase.co"
    settings.SUPABASE_STORAGE_SERVICE_KEY = key
    settings.SUPABASE_STUDENT_PHOTO_BUCKET = "student-photos"
    requests = []

    class Gateway:
        def open(self, request, timeout):
            requests.append(request)
            return io.BytesIO(b"synthetic-response")

    monkeypatch.setattr("students.photos.build_opener", lambda *args: Gateway())
    store = SupabasePhotos()
    object_key = "tenant/student/random.jpg"
    store.upload(object_key, b"synthetic-jpeg")
    assert store.fetch(object_key) == b"synthetic-response"
    store.delete(object_key)
    posted, fetched, deleted = requests
    base = "https://synthetic.supabase.co/storage/v1/object/"
    assert posted.full_url == base + "student-photos/" + object_key
    assert posted.method == "POST" and posted.get_header("Content-type") == "image/jpeg"
    assert fetched.full_url == base + "authenticated/student-photos/" + object_key
    assert fetched.get_header("Apikey") == key
    assert fetched.get_header("Authorization") == (f"Bearer {key}" if legacy else None)
    assert deleted.full_url == base + "student-photos"
    assert deleted.method == "DELETE" and json.loads(deleted.data) == {"prefixes": [object_key]}


def test_supabase_storage_requires_https(settings):
    settings.SUPABASE_URL = "http://synthetic.supabase.co"
    settings.SUPABASE_STORAGE_SERVICE_KEY = "sb_secret_synthetic"
    with pytest.raises(PhotoUnavailable):
        SupabasePhotos()
