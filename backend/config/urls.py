from django.conf import settings
from django.urls import include, path, re_path

from .health import live, ready, spa
from reporting.views import PlatformDashboard
from workspace.admin import platform_admin
from workspace.logo_views import CentreLogoView
from workspace.settings_views import ProfileView, StaffMemberView, StaffView
from workspace.views import AccountView, CentreView, CsrfView, LoginView, LogoutView, PasswordView, RefreshView

urlpatterns = [
    path("health/live/", live),
    path("health/ready/", ready),
    path("api/platform/dashboard/", PlatformDashboard.as_view()),
    path("api/centres/<uuid:centre_id>/analytics/", include("reporting.urls")),
    path("api/centres/<uuid:centre_id>/notifications/", include("notifications.urls")),
    path("api/centres/<uuid:centre_id>/attendance/", include("attendance.urls")),
    path("api/centres/<uuid:centre_id>/billing/", include("billing.urls")),
    path("api/centres/<uuid:centre_id>/", include("students.urls")),
    path("admin/", platform_admin.urls),
    path("api/auth/csrf/", CsrfView.as_view()),
    path("api/auth/login/", LoginView.as_view()),
    path("api/auth/refresh/", RefreshView.as_view()),
    path("api/auth/logout/", LogoutView.as_view()),
    path("api/auth/password/", PasswordView.as_view()),
    path("api/me/", AccountView.as_view()),
    path("api/centres/<uuid:centre_id>/settings/", ProfileView.as_view()),
    path("api/centres/<uuid:centre_id>/logo/", CentreLogoView.as_view()),
    path("api/centres/<uuid:centre_id>/staff/", StaffView.as_view()),
    path("api/centres/<uuid:centre_id>/staff/<int:member_id>/", StaffMemberView.as_view()),
    path("api/centres/<uuid:centre_id>/", CentreView.as_view()),
]
if settings.PRODUCTION:
    urlpatterns.append(re_path(r"^(?:app(?:/[^.]*)?/?)?$", spa))
