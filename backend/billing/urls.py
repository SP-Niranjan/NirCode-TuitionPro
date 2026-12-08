from django.urls import path

from .views import (
    AdjustBillView, BillingRunsView, BillingSetupView, FeeRulesView, FeeRuleView, PaymentView,
    PendingView, ReversePaymentView, StudentLedgerView, StudentLookupView,
)

urlpatterns = [
    path("setup/", BillingSetupView.as_view()),
    path("rules/", FeeRulesView.as_view()),
    path("rules/<int:rule_id>/", FeeRuleView.as_view()),
    path("runs/", BillingRunsView.as_view()),
    path("pending/", PendingView.as_view()),
    path("pending/export/<str:extension>/", PendingView.as_view()),
    path("students/", StudentLookupView.as_view()),
    path("students/<uuid:student_id>/", StudentLedgerView.as_view()),
    path("students/<uuid:student_id>/bills/<int:bill_id>/adjust/", AdjustBillView.as_view()),
    path("students/<uuid:student_id>/payments/", PaymentView.as_view()),
    path("students/<uuid:student_id>/payments/<int:payment_id>/reverse/", ReversePaymentView.as_view()),
]
