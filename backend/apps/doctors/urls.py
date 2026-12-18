from django.urls import path
from .views import (
    AnalyzeReportView,
    DoctorImportTemplateView,
    DoctorImportView,
    DoctorProfileListCreateView,
    DoctorRecommendView,
    DoctorReviewsView,
    SpecializationCatalogView,
    SyncRegistryView,
)

urlpatterns = [
    path('specializations/', SpecializationCatalogView.as_view(), name='doctor-specializations'),
    path('profiles/', DoctorProfileListCreateView.as_view(), name='doctor-profiles'),
    path('import/', DoctorImportView.as_view(), name='doctor-import'),
    path('import-template/', DoctorImportTemplateView.as_view(), name='doctor-import-template'),
    path('sync-registry/', SyncRegistryView.as_view(), name='doctor-sync-registry'),
    path('analyze-report/', AnalyzeReportView.as_view(), name='doctor-analyze-report'),
    path('recommend/', DoctorRecommendView.as_view(), name='doctor-recommend'),
    path('<int:doctor_id>/reviews/', DoctorReviewsView.as_view(), name='doctor-reviews'),
]
