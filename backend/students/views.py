import re
import uuid

from django.db import IntegrityError, transaction
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from workspace.models import AuditEvent, Membership
from workspace.tenancy import centre_access
from .exports import student_export
from .models import AcademicOption, Batch, Guardian, PhotoDeletion, STANDARDS, Student
from .photos import MAX_BYTES, normalized_photo, photo_store, process_deletion
from .serializers import (
    AcademicOptionSerializer, BatchSerializer, BillingProfileSerializer, RosterSerializer,
    StudentSerializer, duplicate_constraint,
)


class CentreStudentsView(APIView):
    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.centre, self.role = centre_access(request.user, kwargs["centre_id"])
        self.manager = self.role in ("super_admin", Membership.Role.ADMINISTRATOR)

    def finalize_response(self, *args, **kwargs):
        response = super().finalize_response(*args, **kwargs)
        response["Cache-Control"] = "private, no-store"
        return response

    def require_manager(self):
        if not self.manager:
            raise PermissionDenied()

    def students(self, *, details=True):
        queryset = Student.objects.filter(centre=self.centre)
        if not self.manager:
            queryset = queryset.filter(archived_at__isnull=True)
        if self.role == Membership.Role.TEACHER:
            queryset = queryset.filter(
                batch__teacher__user=self.request.user,
                batch__teacher__centre=self.centre,
                batch__teacher__role=Membership.Role.TEACHER,
            )
        if details:
            queryset = queryset.select_related("board", "medium", "batch").prefetch_related("guardians")
        return queryset

    def locked_student(self, student_id):
        self.require_manager()
        return get_object_or_404(self.students(details=False).select_for_update(), id=student_id)

    def audit(self, action):
        AuditEvent.objects.create(actor=self.request.user, centre=self.centre, action=action)


class CatalogView(CentreStudentsView):
    def get(self, request, centre_id):
        options = AcademicOption.objects.filter(centre=self.centre).order_by("name")
        batches = Batch.objects.filter(centre=self.centre).select_related("teacher__user").order_by("name")
        if self.role == Membership.Role.TEACHER:
            batches = batches.filter(teacher__user=request.user, teacher__centre=self.centre)
        teachers = []
        if self.manager:
            teachers = list(Membership.objects.filter(
                centre=self.centre, role=Membership.Role.TEACHER, user__is_active=True,
            ).order_by("user__username").values("id", "user__username"))
        return Response({"options": AcademicOptionSerializer(options, many=True).data,
                         "batches": BatchSerializer(batches, many=True).data,
                         "standards": [value for value, _ in STANDARDS], "teachers": teachers})


class CatalogItemView(CentreStudentsView):
    def post(self, request, centre_id, item_type):
        return self.save_item(request, item_type)

    def patch(self, request, centre_id, item_type, item_id):
        return self.save_item(request, item_type, item_id)

    @transaction.atomic
    def save_item(self, request, item_type, item_id=None):
        self.require_manager()
        if item_type == "batches":
            model, serializer_class, constraint = Batch, BatchSerializer, "unique_batch_name"
        elif item_type == "options":
            model, serializer_class, constraint = AcademicOption, AcademicOptionSerializer, "unique_academic_option"
        else:
            raise NotFound()
        instance = None
        if item_id is not None:
            instance = get_object_or_404(model.objects.select_for_update(), centre=self.centre, pk=item_id)
        serializer = serializer_class(instance, data=request.data, partial=instance is not None,
                                      context={"centre": self.centre})
        serializer.is_valid(raise_exception=True)
        if isinstance(instance, AcademicOption) and serializer.validated_data.get("kind", instance.kind) != instance.kind:
            raise ValidationError({"kind": "The category of an existing option cannot change."})
        try:
            with transaction.atomic():
                serializer.save(centre=self.centre)
        except IntegrityError as error:
            if duplicate_constraint(error) == constraint:
                raise ValidationError({"name": "That name already exists."}) from error
            raise
        self.audit(f"student_catalog.{item_type}.{'update' if instance else 'create'}")
        return Response(serializer.data, status=200 if instance else 201)


class StudentFilters(serializers.Serializer):
    q = serializers.CharField(max_length=160, required=False, allow_blank=True)
    standard = serializers.ChoiceField(choices=STANDARDS, required=False)
    board = serializers.IntegerField(min_value=1, required=False)
    medium = serializers.IntegerField(min_value=1, required=False)
    batch = serializers.IntegerField(min_value=1, required=False)
    status = serializers.ChoiceField(choices=Student.Status, required=False)
    archived = serializers.BooleanField(required=False)


class FilteredStudentsView(CentreStudentsView):
    def filtered_students(self):
        source = self.request.data if self.request.method == "POST" else self.request.query_params
        if self.request.method == "GET" and "q" in source:
            raise ValidationError({"q": "Submit search terms in the search request body."})
        filters = StudentFilters(data=source)
        filters.is_valid(raise_exception=True)
        values = filters.validated_data
        query = values.pop("q", "")
        archived = values.pop("archived", False)
        if archived:
            self.require_manager()
        queryset = self.students().filter(archived_at__isnull=not archived, **values)
        if query:
            match = Q(full_name__icontains=query) | Q(code__icontains=query)
            phone = re.sub(r"[^0-9]", "", query)
            if self.role != Membership.Role.TEACHER and phone and not re.search(r"[A-Za-z]", query):
                guardian_matches = Guardian.objects.filter(
                    Q(phone__contains=phone) | Q(alternative_phone__contains=phone), student__centre=self.centre,
                ).values("student_id")
                match |= Q(pk__in=guardian_matches)
            queryset = queryset.filter(match)
        return queryset


class StudentListView(FilteredStudentsView):
    def get(self, request, centre_id):
        paginator = PageNumberPagination()
        paginator.page_size = 20
        page = paginator.paginate_queryset(self.filtered_students(), request, view=self)
        fields = RosterSerializer(page, many=True).data
        if self.role == Membership.Role.TEACHER:
            for record in fields:
                record.pop("primary_phone")
        return paginator.get_paginated_response(fields)

    @transaction.atomic
    def post(self, request, centre_id):
        self.require_manager()
        serializer = StudentSerializer(data=request.data, context={"centre": self.centre})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        self.audit("student.admit")
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class StudentSearchView(StudentListView):
    def post(self, request, centre_id):
        return self.get(request, centre_id)


class StudentDetailView(CentreStudentsView):
    def get(self, request, centre_id, student_id):
        student = get_object_or_404(self.students(), id=student_id)
        if self.manager:
            data = StudentSerializer(student, context={"centre": self.centre}).data
        else:
            data = BillingProfileSerializer(student).data
            if self.role == Membership.Role.TEACHER:
                data.pop("primary_phone")
                data.update(school_name=student.school_name, has_photo=bool(student.photo_key))
        return Response(data)

    @transaction.atomic
    def patch(self, request, centre_id, student_id):
        student = self.locked_student(student_id)
        serializer = StudentSerializer(student, data=request.data, partial=True, context={"centre": self.centre})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        self.audit("student.update")
        return Response(serializer.data)


class StudentArchiveView(CentreStudentsView):
    @transaction.atomic
    def post(self, request, centre_id, student_id):
        student = self.locked_student(student_id)
        if not student.archived_at:
            student.archived_at = timezone.now()
            student.status = Student.Status.DISCONTINUED
            student.save(update_fields=["archived_at", "status", "updated_at"])
            self.audit("student.archive")
        return Response(status=204)


class StudentExportView(FilteredStudentsView):
    @transaction.atomic
    def post(self, request, centre_id, extension):
        self.require_manager()
        if extension not in ("csv", "xlsx"):
            raise NotFound()
        response = student_export(self.filtered_students(), extension)
        self.audit(f"student.export.{extension}")
        return response


class StudentPhotoView(CentreStudentsView):
    parser_classes = [MultiPartParser]

    def get(self, request, centre_id, student_id):
        if self.role == Membership.Role.ACCOUNTANT:
            raise PermissionDenied()
        student = get_object_or_404(self.students(details=False), id=student_id)
        if not student.photo_key:
            raise NotFound()
        return HttpResponse(photo_store().fetch(student.photo_key), content_type="image/jpeg",
                            headers={"X-Content-Type-Options": "nosniff"})

    def post(self, request, centre_id, student_id):
        self.require_manager()
        length = request.headers.get("Content-Length", "")
        if length and (not length.isdecimal() or int(length) > MAX_BYTES + 65536):
            raise ValidationError({"photo": "Upload a photo up to 5 MB."})
        if len(request.FILES.getlist("photo")) != 1:
            raise ValidationError({"photo": "Upload one photo."})
        image = normalized_photo(request.FILES["photo"])
        key = f"{self.centre.id}/{student_id}/{uuid.uuid4().hex}.jpg"
        attempted = False
        try:
            with transaction.atomic():
                student = self.locked_student(student_id)
                if student.archived_at:
                    raise ValidationError("Archived students cannot be edited.")
                store = photo_store()
                attempted = True
                store.upload(key, image)
                self.replace_photo(student, key)
        except Exception:
            if attempted:
                job, _ = PhotoDeletion.objects.get_or_create(object_key=key)
                process_deletion(job)
            raise
        return Response({"has_photo": True}, status=201)

    @transaction.atomic
    def delete(self, request, centre_id, student_id):
        student = self.locked_student(student_id)
        if student.photo_key:
            self.replace_photo(student, "")
        return Response(status=204)

    def replace_photo(self, student, key):
        if student.photo_key:
            job = PhotoDeletion.objects.create(object_key=student.photo_key)
            transaction.on_commit(lambda: process_deletion(job), robust=True)
        student.photo_key = key
        student.save(update_fields=["photo_key", "updated_at"])
        self.audit("student.photo.update")
