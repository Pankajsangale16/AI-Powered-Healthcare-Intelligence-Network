import json
from rest_framework import serializers
from .models import DoctorProfile, VerifiedReview


class DoctorProfileSerializer(serializers.ModelSerializer):
    verified_rating = serializers.SerializerMethodField()
    verified_review_count = serializers.SerializerMethodField()

    class Meta:
        model = DoctorProfile
        fields = [
            "id",
            "external_source",
            "external_id",
            "npi_number",
            "name",
            "credential",
            "specialization",
            "sub_specialties",
            "taxonomy_code",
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
            "external_rating",
            "external_review_count",
            "place_url",
            "is_verified_provider",
            "verified_rating",
            "verified_review_count",
            "last_synced_at",
            "created_at",
        ]
        read_only_fields = ["id", "last_synced_at", "created_at"]

    def get_verified_rating(self, obj):
        verified = [r.rating for r in obj.reviews.all() if r.verification_status == "verified"]
        if verified:
            return round(sum(verified) / len(verified), 2)
        return obj.external_rating

    def get_verified_review_count(self, obj):
        local_count = sum(1 for r in obj.reviews.all() if r.verification_status == "verified")
        if local_count > 0:
            return local_count + int(obj.external_review_count or 0)
        return int(obj.external_review_count or 0)


class VerifiedReviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = VerifiedReview
        fields = [
            "id",
            "doctor",
            "reviewer_name",
            "rating",
            "review_text",
            "visit_verified",
            "verification_reference",
            "verification_status",
            "created_at",
        ]
        read_only_fields = ["id", "doctor", "visit_verified", "verification_status", "created_at"]


class VerifiedReviewCreateSerializer(serializers.Serializer):
    reviewer_name = serializers.CharField(max_length=128, trim_whitespace=True)
    rating = serializers.IntegerField(min_value=1, max_value=5)
    review_text = serializers.CharField(max_length=2000, trim_whitespace=True)
    verification_reference = serializers.CharField(
        max_length=128,
        required=False,
        allow_blank=True,
        default="",
        help_text="Appointment or clinic visit reference ID for review verification.",
    )


class SyncRegistrySerializer(serializers.Serializer):
    location = serializers.CharField(required=False, allow_blank=True, default="", max_length=200)
    specialization = serializers.CharField(required=False, allow_blank=True, default="", max_length=128)
    latitude = serializers.FloatField(required=False, allow_null=True, default=None)
    longitude = serializers.FloatField(required=False, allow_null=True, default=None)
    radius_km = serializers.FloatField(required=False, min_value=1.0, max_value=50.0, default=20.0)
    source = serializers.ChoiceField(choices=["auto", "google_places", "npi", "osm", "both", "all"], default="auto")
    limit = serializers.IntegerField(required=False, min_value=1, max_value=40, default=15)

    def validate(self, attrs):
        if not attrs.get("location") and (attrs.get("latitude") is None or attrs.get("longitude") is None):
            raise serializers.ValidationError("Provide either 'location' or both 'latitude' and 'longitude'.")
        return attrs


def parse_symptoms_field(raw_value) -> list[str]:
    if raw_value is None:
        return []
    if isinstance(raw_value, list):
        items = []
        for entry in raw_value:
            if isinstance(entry, str) and entry.strip().startswith("["):
                try:
                    parsed = json.loads(entry)
                    if isinstance(parsed, list):
                        items.extend(str(p).strip() for p in parsed if str(p).strip())
                        continue
                except Exception:
                    pass
            if str(entry).strip():
                items.extend(s.strip() for s in str(entry).split(",") if s.strip())
        return items
    if isinstance(raw_value, str):
        s = raw_value.strip()
        if not s:
            return []
        if s.startswith("["):
            try:
                parsed = json.loads(s)
                if isinstance(parsed, list):
                    return [str(p).strip() for p in parsed if str(p).strip()]
            except Exception:
                pass
        return [part.strip() for part in s.split(",") if part.strip()]
    return []


class RecommendRequestSerializer(serializers.Serializer):
    symptoms = serializers.JSONField(required=False, default=list)
    symptom_notes = serializers.CharField(required=False, allow_blank=True, default="", max_length=3000)
    report_text = serializers.CharField(required=False, allow_blank=True, default="", max_length=15000)
    preferred_specialization = serializers.CharField(required=False, allow_blank=True, default="", max_length=128)
    max_fee = serializers.FloatField(required=False, allow_null=True, min_value=0.0, default=None)
    location = serializers.CharField(required=False, allow_blank=True, default="", max_length=200)
    latitude = serializers.FloatField(required=False, allow_null=True, default=None)
    longitude = serializers.FloatField(required=False, allow_null=True, default=None)
    preferred_distance_km = serializers.FloatField(required=False, min_value=1.0, max_value=500.0, default=25.0)
    min_verified_rating = serializers.FloatField(required=False, allow_null=True, min_value=1.0, max_value=5.0, default=None)
    auto_sync_registry = serializers.BooleanField(required=False, default=False)
    top_k = serializers.IntegerField(required=False, min_value=1, max_value=50, default=10)
    language = serializers.ChoiceField(choices=["en", "hi", "mr"], required=False, default="en")
