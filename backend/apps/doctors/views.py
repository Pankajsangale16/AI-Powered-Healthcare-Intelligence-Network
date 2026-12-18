import csv
import io
import os
from django.db.models import Prefetch, Q
from django.http import HttpResponse
from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .models import DoctorProfile, VerifiedReview
from .registry_client import sync_live_providers
from .serializers import (
    DoctorProfileSerializer,
    RecommendRequestSerializer,
    SyncRegistrySerializer,
    VerifiedReviewCreateSerializer,
    VerifiedReviewSerializer,
    parse_symptoms_field,
)
from .services import get_doctor_service


class SpecializationCatalogView(APIView):
    """Returns curated clinical specializations for UI selection and triage context."""

    def get(self, request):
        service = get_doctor_service()
        catalog = service.get_specialization_catalog()
        gp_key = (os.environ.get("GOOGLE_PLACES_API_KEY") or os.environ.get("GOOGLE_MAPS_API_KEY") or "").strip()
        google_places_configured = bool(gp_key and gp_key != "your_google_places_api_key_here")
        return Response(
            {
                "count": len(catalog),
                "google_places_configured": google_places_configured,
                "results": catalog,
            },
            status=status.HTTP_200_OK,
        )


class DoctorProfileListCreateView(APIView):
    """List/search real stored doctor profiles or register a real provider profile."""

    def get(self, request):
        q = (request.query_params.get("q") or "").strip()
        spec = (request.query_params.get("specialization") or "").strip()
        city = (request.query_params.get("city") or "").strip()
        try:
            page = max(int(request.query_params.get("page", 1)), 1)
            page_size = min(max(int(request.query_params.get("page_size", 20)), 1), 100)
        except ValueError:
            page, page_size = 1, 20

        qs = DoctorProfile.objects.prefetch_related(
            Prefetch("reviews", queryset=VerifiedReview.objects.filter(verification_status="verified"))
        ).all()

        if q:
            qs = qs.filter(
                Q(name__icontains=q)
                | Q(specialization__icontains=q)
                | Q(clinic_name__icontains=q)
                | Q(city__icontains=q)
            )
        if spec:
            qs = qs.filter(specialization__icontains=spec)
        if city:
            qs = qs.filter(city__icontains=city)

        total = qs.count()
        start = (page - 1) * page_size
        items = qs[start : start + page_size]
        serializer = DoctorProfileSerializer(items, many=True)
        return Response(
            {
                "count": total,
                "page": page,
                "page_size": page_size,
                "results": serializer.data,
            },
            status=status.HTTP_200_OK,
        )

    def post(self, request):
        serializer = DoctorProfileSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        doctor = serializer.save(external_source=request.data.get("external_source", "clinic_registration"))
        return Response(DoctorProfileSerializer(doctor).data, status=status.HTTP_201_CREATED)


class DoctorImportView(APIView):
    """Import real verified doctor profiles and reviews from a CSV or JSON file."""
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        file_obj = request.FILES.get("file")
        if not file_obj:
            return Response(
                {
                    "code": "missing_file",
                    "message": "Please upload a .csv or .json file in the 'file' field.",
                    "fields": {"file": ["This field is required."]},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        service = get_doctor_service()
        try:
            result = service.import_doctors_from_file(file_obj)
        except ValueError as exc:
            return Response(
                {
                    "code": "invalid_import_file",
                    "message": str(exc),
                    "fields": {"file": [str(exc)]},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(result, status=status.HTTP_200_OK)


class DoctorImportTemplateView(APIView):
    """Returns an empty CSV schema template (headers only, zero fake records)."""

    def get(self, request):
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            "name",
            "credential",
            "specialization",
            "sub_specialties",
            "clinic_name",
            "address",
            "city",
            "state",
            "country",
            "postal_code",
            "latitude",
            "longitude",
            "phone",
            "consultation_fee",
            "fee_currency",
            "years_experience",
            "languages",
            "bio",
            "npi_number",
            "external_id",
        ])
        response = HttpResponse(output.getvalue(), content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="doctor_import_schema_template.csv"'
        return response


class SyncRegistryView(APIView):
    """Fetch and cache real healthcare provider profiles from US NPI Registry / OSM Overpass."""
    throttle_scope = "predict"
    throttle_classes = [ScopedRateThrottle]

    def post(self, request):
        serializer = SyncRegistrySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        v = serializer.validated_data

        result = sync_live_providers(
            location=v.get("location", ""),
            specialization=v.get("specialization", ""),
            latitude=v.get("latitude"),
            longitude=v.get("longitude"),
            radius_km=v.get("radius_km", 20.0),
            source=v.get("source", "auto"),
            limit=v.get("limit", 15),
        )
        return Response(result, status=status.HTTP_200_OK)


class AnalyzeReportView(APIView):
    """Extract non-diagnostic clinical observations & suggested specializations from an uploaded report."""
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    throttle_scope = "predict"
    throttle_classes = [ScopedRateThrottle]

    def post(self, request):
        file_obj = request.FILES.get("file") or request.FILES.get("report_file")
        report_text = str(request.data.get("report_text") or "").strip()

        if not file_obj and not report_text:
            return Response(
                {
                    "code": "missing_report",
                    "message": "Provide a medical report file (.pdf, .txt, .csv, .json, .png, .jpg) or report_text.",
                    "fields": {"file": ["Provide a report file or report_text."]},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        service = get_doctor_service()
        result = service.analyze_report(file_obj=file_obj, report_text=report_text)
        return Response(result, status=status.HTTP_200_OK)


class DoctorReviewsView(APIView):
    """List verified reviews for a doctor or submit a new patient review."""

    def get(self, request, doctor_id: int):
        try:
            doctor = DoctorProfile.objects.get(pk=doctor_id)
        except DoctorProfile.DoesNotExist:
            return Response(
                {"code": "not_found", "message": "Doctor profile not found.", "fields": {}},
                status=status.HTTP_404_NOT_FOUND,
            )

        include_pending = request.query_params.get("include_pending", "false").lower() == "true"
        qs = doctor.reviews.all()
        if not include_pending:
            qs = qs.filter(verification_status="verified")

        verified_list = [r for r in doctor.reviews.all() if r.verification_status == "verified"]
        avg_rating = round(sum(r.rating for r in verified_list) / len(verified_list), 2) if verified_list else None

        return Response(
            {
                "doctor_id": doctor.id,
                "doctor_name": doctor.name,
                "verified_rating": avg_rating,
                "verified_review_count": len(verified_list),
                "results": VerifiedReviewSerializer(qs, many=True).data,
            },
            status=status.HTTP_200_OK,
        )

    def post(self, request, doctor_id: int):
        try:
            doctor = DoctorProfile.objects.get(pk=doctor_id)
        except DoctorProfile.DoesNotExist:
            return Response(
                {"code": "not_found", "message": "Doctor profile not found.", "fields": {}},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = VerifiedReviewCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        v = serializer.validated_data

        ref = (v.get("verification_reference") or "").strip()
        is_verified = len(ref) >= 4
        review = VerifiedReview.objects.create(
            doctor=doctor,
            reviewer_name=v["reviewer_name"],
            rating=v["rating"],
            review_text=v["review_text"],
            visit_verified=is_verified,
            verification_reference=ref,
            verification_status="verified" if is_verified else "pending",
        )
        return Response(VerifiedReviewSerializer(review).data, status=status.HTTP_201_CREATED)


class DoctorRecommendView(APIView):
    """
    Main AI + XAI Doctor Recommendation endpoint.
    Supports both JSON payloads and multipart/form-data with uploaded medical reports.
    """
    parser_classes = [JSONParser, MultiPartParser, FormParser]
    throttle_scope = "predict"
    throttle_classes = [ScopedRateThrottle]

    def post(self, request):
        # Handle multipart QueryDict cleanly for list/optional scalar fields
        raw_data = request.data.copy() if hasattr(request.data, "copy") else dict(request.data)
        if hasattr(request.data, "getlist") and "symptoms" in request.data:
            sym_list = request.data.getlist("symptoms")
            raw_symptoms = parse_symptoms_field(sym_list)
        else:
            raw_symptoms = parse_symptoms_field(raw_data.get("symptoms"))

        for nullable_num in ("max_fee", "latitude", "longitude", "min_verified_rating"):
            if raw_data.get(nullable_num) == "":
                raw_data[nullable_num] = None

        serializer = RecommendRequestSerializer(data=raw_data)
        serializer.is_valid(raise_exception=True)
        v = serializer.validated_data

        report_file = request.FILES.get("report_file") or request.FILES.get("file")

        service = get_doctor_service()
        result = service.recommend(
            symptoms=raw_symptoms,
            symptom_notes=v.get("symptom_notes", ""),
            report_text=v.get("report_text", ""),
            report_file=report_file,
            preferred_specialization=v.get("preferred_specialization", ""),
            max_fee=v.get("max_fee"),
            location=v.get("location", ""),
            latitude=v.get("latitude"),
            longitude=v.get("longitude"),
            preferred_distance_km=v.get("preferred_distance_km", 25.0),
            min_verified_rating=v.get("min_verified_rating"),
            auto_sync_registry=v.get("auto_sync_registry", False),
            top_k=v.get("top_k", 10),
            language=v.get("language", "en"),
        )
        return Response(result, status=status.HTTP_200_OK)
