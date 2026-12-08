from django.shortcuts import get_object_or_404

from .models import Centre, Membership


def visible_centres(user):
    centres = Centre.objects.filter(is_active=True).order_by("name", "pk")
    return centres if user.is_superuser else centres.filter(memberships__user=user)


def centre_access(user, centre_id):
    if user.is_superuser:
        return get_object_or_404(visible_centres(user), pk=centre_id), "super_admin"
    membership = get_object_or_404(
        Membership.objects.select_related("centre"), user=user, centre_id=centre_id,
        centre__is_active=True,
    )
    return membership.centre, membership.role
