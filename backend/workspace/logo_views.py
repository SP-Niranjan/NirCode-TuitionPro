import uuid

from django.db import transaction
from django.http import HttpResponse
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from students.models import PhotoDeletion
from students.photos import MAX_BYTES, normalized_photo, photo_store, process_deletion
from .models import AuditEvent, Centre, Membership
from .tenancy import centre_access


class CentreLogoView(APIView):
    parser_classes = [MultiPartParser]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.centre, role = centre_access(request.user, kwargs["centre_id"])
        if request.method not in ("GET", "HEAD", "OPTIONS") and role not in ("super_admin", Membership.Role.ADMINISTRATOR):
            raise PermissionDenied()

    def finalize_response(self, *args, **kwargs):
        response = super().finalize_response(*args, **kwargs)
        response["Cache-Control"] = "private, no-store"
        return response

    def get(self, request, centre_id):
        if not self.centre.logo_key:
            raise NotFound()
        return HttpResponse(photo_store().fetch(self.centre.logo_key), content_type="image/jpeg")

    def change(self, centre, key):
        if centre.logo_key:
            job = PhotoDeletion.objects.create(object_key=centre.logo_key)
            transaction.on_commit(lambda: process_deletion(job), robust=True)
        centre.logo_key = key
        centre.save(update_fields=["logo_key", "updated_at"])
        AuditEvent.objects.create(centre=centre, actor=self.request.user, action="centre.logo.update")

    def post(self, request, centre_id):
        length = request.headers.get("Content-Length", "")
        if length and (not length.isdecimal() or int(length) > MAX_BYTES + 65536):
            raise ValidationError({"photo": "Upload a logo up to 5 MB."})
        if len(request.FILES.getlist("photo")) != 1:
            raise ValidationError({"photo": "Upload one logo."})
        logo = normalized_photo(request.FILES["photo"])
        key = f"centre-logos/{centre_id}/{uuid.uuid4().hex}.jpg"
        attempted = False
        try:
            with transaction.atomic():
                centre = Centre.objects.select_for_update(no_key=True).get(pk=centre_id)
                store = photo_store()
                attempted = True
                store.upload(key, logo)
                self.change(centre, key)
        except Exception:
            if attempted:
                job, _ = PhotoDeletion.objects.get_or_create(object_key=key)
                process_deletion(job)
            raise
        return Response({"has_logo": True}, status=201)

    @transaction.atomic
    def delete(self, request, centre_id):
        centre = Centre.objects.select_for_update(no_key=True).get(pk=centre_id)
        if centre.logo_key:
            self.change(centre, "")
        return Response(status=204)
