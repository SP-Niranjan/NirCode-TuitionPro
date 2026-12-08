from django.urls import include, path

from reporting.views import PlatformDashboard
from workspace.admin import platform_admin
from workspace.views import AccountView, CentreView, CsrfView, LoginView, LogoutView, RefreshView

urlpatterns = [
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
    path("api/me/", AccountView.as_view()),
    path("api/centres/<uuid:centre_id>/", CentreView.as_view()),
]
