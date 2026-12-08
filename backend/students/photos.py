import io
import json
import logging
import re
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from django.conf import settings
from PIL import Image, ImageOps, UnidentifiedImageError
from rest_framework.exceptions import APIException, ValidationError

from .models import PhotoDeletion

MAX_BYTES = 5 * 1024 * 1024
MAX_PIXELS = 16_000_000
logger = logging.getLogger(__name__)


class PhotoUnavailable(APIException):
    status_code = 503
    default_detail = "Photo storage is unavailable. Try again later."


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def normalized_photo(file):
    if not file or file.size > MAX_BYTES:
        raise ValidationError({"photo": "Upload a JPEG or PNG image up to 5 MB."})
    try:
        with Image.open(file, formats=["JPEG", "PNG"]) as image:
            if image.width * image.height > MAX_PIXELS:
                raise ValidationError({"photo": "Photo resolution is too large."})
            if getattr(image, "n_frames", 1) != 1:
                raise ValidationError({"photo": "Upload a single-frame photo."})
            photo = ImageOps.exif_transpose(image).convert("RGB")
            photo.thumbnail((1200, 1200))
            # Construct a clean image so the encoder receives pixels only.
            clean = Image.new("RGB", photo.size)
            clean.paste(photo)
            output = io.BytesIO()
            clean.save(output, "JPEG", quality=85, optimize=True)
            return output.getvalue()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, ValueError) as error:
        raise ValidationError({"photo": "Upload a valid JPEG or PNG image."}) from error


class LocalPhotos:
    def path(self, key):
        return settings.STUDENT_PHOTO_ROOT / key

    def upload(self, key, data):
        try:
            path = self.path(key)
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with path.open("xb") as file:
                file.write(data)
        except OSError:
            raise PhotoUnavailable() from None

    def fetch(self, key):
        try:
            return self.path(key).read_bytes()
        except OSError:
            raise PhotoUnavailable() from None

    def delete(self, key):
        try:
            self.path(key).unlink(missing_ok=True)
        except OSError:
            raise PhotoUnavailable() from None


class SupabasePhotos:
    def __init__(self):
        url = urlsplit(settings.SUPABASE_URL)
        bucket = settings.SUPABASE_STUDENT_PHOTO_BUCKET
        secret = settings.SUPABASE_STORAGE_SERVICE_KEY
        if (url.scheme != "https" or not url.hostname or url.username or url.password
                or url.path not in ("", "/") or url.query or url.fragment
                or not re.fullmatch(r"[A-Za-z0-9_-]+", bucket) or not secret):
            raise PhotoUnavailable("Configure private Supabase photo storage.")
        self.base = settings.SUPABASE_URL.rstrip("/") + "/storage/v1/object/"
        self.bucket = quote(bucket, safe="")
        self.headers = {"apikey": secret}
        if not secret.startswith("sb_secret_"):
            self.headers["Authorization"] = f"Bearer {secret}"

    def request(self, method, path, data=None, mime="application/json"):
        request = Request(self.base + path, data=data, method=method, headers={
            **self.headers, "Content-Type": mime,
        })
        try:
            with build_opener(NoRedirects()).open(request, timeout=12) as response:
                result = response.read(MAX_BYTES + 1)
                if len(result) > MAX_BYTES:
                    raise PhotoUnavailable()
                return result
        except HTTPError as error:
            if method == "DELETE" and error.code == 404:
                return b""
            raise PhotoUnavailable() from None
        except (URLError, OSError):
            raise PhotoUnavailable() from None

    def upload(self, key, data):
        self.request("POST", self.bucket + "/" + quote(key), data, "image/jpeg")

    def fetch(self, key):
        return self.request("GET", "authenticated/" + self.bucket + "/" + quote(key))

    def delete(self, key):
        self.request("DELETE", self.bucket, json.dumps({"prefixes": [key]}).encode())


def photo_store():
    if settings.STUDENT_PHOTO_STORAGE == "local" and not settings.PRODUCTION:
        return LocalPhotos()
    return SupabasePhotos()


def process_deletion(job):
    try:
        photo_store().delete(job.object_key)
    except PhotoUnavailable:
        logger.warning("Student photo cleanup deferred.")
        return False
    job.delete()
    return True
