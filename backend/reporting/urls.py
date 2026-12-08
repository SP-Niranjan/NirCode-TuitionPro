from django.urls import path
from .views import Catalog, Dashboard, Reports

urlpatterns = [
    path("catalog/", Catalog.as_view()),
    path("dashboard/", Dashboard.as_view()),
    path("reports/<slug:kind>/", Reports.as_view()),
    path("reports/<slug:kind>/export/<str:extension>/", Reports.as_view()),
]
