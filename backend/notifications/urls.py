from django.urls import path

from .views import Candidates, Detail, Guardians, History, OpenWhatsApp, Prepare, ReportSent, Setup, Templates

urlpatterns = [
    path("setup/", Setup.as_view()),
    path("templates/", Templates.as_view()),
    path("templates/<int:template_id>/", Templates.as_view()),
    path("candidates/", Candidates.as_view()),
    path("guardians/<uuid:student_id>/<str:kind>/", Guardians.as_view()),
    path("prepare/", Prepare.as_view()),
    path("history/", History.as_view()),
    path("history/<int:notice_id>/", Detail.as_view()),
    path("history/<int:notice_id>/open/", OpenWhatsApp.as_view()),
    path("history/<int:notice_id>/sent/", ReportSent.as_view()),
]
