from django.contrib.admin import AdminSite, ModelAdmin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin

from django.http import HttpResponse

from .auth_security import allow_login
from .models import Centre, Membership


class PlatformAdmin(AdminSite):
    site_header = "NirCode platform administration"

    def login(self, request, extra_context=None):
        if request.method == "POST" and not allow_login(request):
            return HttpResponse("Too many login attempts. Try again shortly.", status=429, headers={"Retry-After": "60"})
        return super().login(request, extra_context)

    def has_permission(self, request):
        return request.user.is_active and request.user.is_superuser


class CentreAdmin(ModelAdmin):
    list_display = ["name", "slug", "is_active"]
    list_filter = ["is_active"]
    search_fields = ["name", "slug"]


platform_admin = PlatformAdmin(name="platform")
platform_admin.register(get_user_model(), UserAdmin)
platform_admin.register(Centre, CentreAdmin)
platform_admin.register(Membership)
