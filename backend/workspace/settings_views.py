from django.contrib.auth import get_user_model, password_validation
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from billing.serializers import validate_year
from .models import AuditEvent, Centre, Membership
from .tenancy import centre_access


class ProfileForm(serializers.ModelSerializer):
    payment_methods = serializers.ListField(child=serializers.ChoiceField(
        choices=("cash", "upi", "bank", "cheque")), allow_empty=False, max_length=4, required=False)

    class Meta:
        model = Centre
        fields = ["address", "contact_phone", "academic_year", "payment_methods"]

    validate_academic_year = staticmethod(validate_year)

    def validate_payment_methods(self, value):
        if len(set(value)) != len(value):
            raise ValidationError("Choose distinct payment methods.")
        return value


class StaffForm(serializers.Serializer):
    username = serializers.CharField(max_length=150, validators=get_user_model()._meta.get_field("username").validators)
    password = serializers.CharField(max_length=1024, trim_whitespace=False, write_only=True)
    role = serializers.ChoiceField(choices=[Membership.Role.TEACHER, Membership.Role.ACCOUNTANT])


class CentreManagement(APIView):
    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.centre, role = centre_access(request.user, kwargs["centre_id"])
        if role not in ("super_admin", Membership.Role.ADMINISTRATOR):
            raise PermissionDenied()

    def finalize_response(self, *args, **kwargs):
        response = super().finalize_response(*args, **kwargs)
        response["Cache-Control"] = "private, no-store"
        return response

    def audit(self, action):
        AuditEvent.objects.create(centre=self.centre, actor=self.request.user, action=action)


class ProfileView(CentreManagement):
    def get(self, request, centre_id):
        return Response(ProfileForm(self.centre).data)

    @transaction.atomic
    def patch(self, request, centre_id):
        centre = Centre.objects.select_for_update(no_key=True).get(pk=self.centre.pk)
        form = ProfileForm(centre, data=request.data, partial=True)
        form.is_valid(raise_exception=True)
        for key, value in form.validated_data.items():
            setattr(centre, key, value)
        centre.save(update_fields=[*form.validated_data, "updated_at"])
        self.audit("centre.settings.update")
        return Response(form.data)


class StaffView(CentreManagement):
    def staff(self):
        return Membership.objects.filter(centre=self.centre, role__in=(Membership.Role.TEACHER, Membership.Role.ACCOUNTANT),
                                         user__is_superuser=False, user__is_staff=False).select_related("user")

    def get(self, request, centre_id):
        pager = PageNumberPagination()
        pager.page_size = 20
        page = pager.paginate_queryset(self.staff().order_by("user__username", "pk"), request)
        return pager.get_paginated_response([self.payload(member) for member in page])

    @staticmethod
    def payload(member):
        return {"id": member.pk, "username": member.user.get_username(), "role": member.role}

    @transaction.atomic
    def post(self, request, centre_id):
        form = StaffForm(data=request.data)
        form.is_valid(raise_exception=True)
        fields = form.validated_data
        user = get_user_model()(username=get_user_model().normalize_username(fields["username"]))
        try:
            password_validation.validate_password(fields["password"], user)
        except DjangoValidationError as error:
            raise ValidationError({"password": error.messages}) from None
        user.set_password(fields["password"])
        try:
            with transaction.atomic():
                user.save(force_insert=True)
        except IntegrityError:
            raise ValidationError({"username": "That username is unavailable."}) from None
        member = Membership.objects.create(user=user, centre=self.centre, role=fields["role"])
        self.audit("centre.staff.create")
        return Response(self.payload(member), status=201)


class StaffMemberView(StaffView):
    @transaction.atomic
    def delete(self, request, centre_id, member_id):
        member = get_object_or_404(self.staff().select_for_update(of=("self",)), pk=member_id)
        member.delete()
        self.audit("centre.staff.revoke")
        return Response(status=204)

    get = APIView.http_method_not_allowed
    post = APIView.http_method_not_allowed
