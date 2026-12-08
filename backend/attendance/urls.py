from django.urls import path
from .views import CorrectionHistory, CorrectView, ReportsView, SessionView, SetupView, TodayView

urlpatterns = [
    path("setup/", SetupView.as_view()),
    path("today/", TodayView.as_view()),
    path("sessions/", SessionView.as_view()),
    path("reports/", ReportsView.as_view()),
    path("reports/export/<str:extension>/", ReportsView.as_view()),
    path("students/<uuid:student_id>/", ReportsView.as_view()),
    path("students/<uuid:student_id>/export/<str:extension>/", ReportsView.as_view()),
    path("records/<int:record_id>/correct/", CorrectView.as_view()),
    path("records/<int:record_id>/corrections/", CorrectionHistory.as_view()),
]
