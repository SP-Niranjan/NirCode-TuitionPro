from django.urls import path

from .views import (
    CatalogItemView, CatalogView, StudentArchiveView, StudentDetailView, StudentExportView,
    StudentListView, StudentPhotoView, StudentSearchView,
)

urlpatterns = [
    path("catalog/", CatalogView.as_view()),
    path("catalog/<str:item_type>/", CatalogItemView.as_view()),
    path("catalog/<str:item_type>/<int:item_id>/", CatalogItemView.as_view()),
    path("students/", StudentListView.as_view()),
    path("students/search/", StudentSearchView.as_view()),
    path("students/export/<str:extension>/", StudentExportView.as_view()),
    path("students/<uuid:student_id>/", StudentDetailView.as_view()),
    path("students/<uuid:student_id>/archive/", StudentArchiveView.as_view()),
    path("students/<uuid:student_id>/photo/", StudentPhotoView.as_view()),
]
