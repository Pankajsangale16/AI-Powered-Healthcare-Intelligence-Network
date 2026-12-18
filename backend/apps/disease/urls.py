from django.urls import path
from .views import (
    DiseaseFollowUpsView,
    DiseasePredictView,
    DiseaseSearchView,
    DiseaseSymptomsListView,
    DiseaseTriageView,
)

urlpatterns = [
    path('predict/', DiseasePredictView.as_view(), name='disease-predict'),
    path('triage/', DiseaseTriageView.as_view(), name='disease-triage'),
    path('follow-ups/', DiseaseFollowUpsView.as_view(), name='disease-follow-ups'),
    path('symptoms/', DiseaseSymptomsListView.as_view(), name='disease-symptoms'),
    path('search/', DiseaseSearchView.as_view(), name='disease-search'),
]
