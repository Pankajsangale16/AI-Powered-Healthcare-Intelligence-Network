from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.throttling import ScopedRateThrottle

from apps.core.services import ServiceRegistry
from .serializers import (
    DiseaseFollowUpsSerializer,
    DiseasePredictSerializer,
    DiseaseSearchQuerySerializer,
    DiseaseTriageSerializer,
)
from .triage_service import get_hybrid_triage_service


class DiseaseSymptomsListView(APIView):
    """Returns valid symptoms list for search and autocomplete."""

    def get(self, request):
        service = ServiceRegistry.get_disease_service()
        symptoms = service.get_symptoms()
        return Response({"count": len(symptoms), "results": symptoms})


class DiseasePredictView(APIView):
    """Predicts disease based on symptom list, returning precautions, diet, workout, meds."""
    throttle_scope = 'predict'
    throttle_classes = [ScopedRateThrottle]

    def post(self, request):
        serializer = DiseasePredictSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        symptoms = serializer.validated_data["symptoms"]
        service = ServiceRegistry.get_disease_service()
        result = service.predict(symptoms)

        if not result.get("success"):
            return Response(
                {
                    "code": "invalid_symptoms",
                    "message": result.get("error", "Unable to match symptoms."),
                    "fields": {"symptoms": [result.get("error")]}
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        return Response(result, status=status.HTTP_200_OK)


class DiseaseSearchView(APIView):
    """Searches both the verified disease database and universal AI clinical reference for all diseases."""

    def get(self, request):
        serializer = DiseaseSearchQuerySerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)

        query = serializer.validated_data["q"]
        language = serializer.validated_data.get("lang", "en")
        svc = get_hybrid_triage_service()
        matches = svc.search_all_diseases(query, language=language)

        return Response({
            "query": query,
            "language": language,
            "count": len(matches),
            "results": matches
        })


class DiseaseFollowUpsView(APIView):
    """Generates 2-3 dynamic clinical follow-up questions for sparse symptoms."""
    throttle_scope = 'predict'
    throttle_classes = [ScopedRateThrottle]

    def post(self, request):
        serializer = DiseaseFollowUpsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        v = serializer.validated_data

        svc = get_hybrid_triage_service()
        questions = svc.generate_follow_ups(
            symptoms=v["symptoms"],
            age=v.get("age"),
            sex=v.get("sex", ""),
            duration_days=v.get("duration_days"),
            language=v.get("language", "en"),
        )
        return Response({"questions": questions}, status=status.HTTP_200_OK)


class DiseaseTriageView(APIView):
    """
    Hybrid Clinical Triage & Disease Assessment endpoint.
    Combines RandomForest baseline and Groq LLM structured synthesis.
    """
    throttle_scope = 'predict'
    throttle_classes = [ScopedRateThrottle]

    def post(self, request):
        serializer = DiseaseTriageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        v = serializer.validated_data

        svc = get_hybrid_triage_service()
        result = svc.predict_hybrid(
            symptoms=v["symptoms"],
            age=v.get("age"),
            sex=v.get("sex", ""),
            duration_days=v.get("duration_days"),
            severity=v.get("severity", "moderate"),
            follow_up_answers=v.get("follow_up_answers") or {},
            notes=v.get("notes", ""),
            language=v.get("language", "en"),
        )
        if not result.get("success"):
            return Response(
                {
                    "code": "invalid_symptoms",
                    "message": result.get("error", "Unable to assess symptoms."),
                    "fields": {"symptoms": [result.get("error")]},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(result, status=status.HTTP_200_OK)
