from rest_framework import serializers


class DiseasePredictSerializer(serializers.Serializer):
    symptoms = serializers.ListField(
        child=serializers.CharField(trim_whitespace=True, max_length=150),
        allow_empty=False,
        help_text="List of symptoms experienced by the patient (e.g. ['headache', 'vomiting'])"
    )

    def validate_symptoms(self, value):
        cleaned = [s.strip() for s in value if s and s.strip()]
        if not cleaned:
            raise serializers.ValidationError("At least one valid symptom must be provided.")
        return cleaned


class DiseaseSearchQuerySerializer(serializers.Serializer):
    q = serializers.CharField(
        required=True,
        trim_whitespace=True,
        min_length=1,
        max_length=100,
        help_text="Search query for disease name"
    )
    lang = serializers.ChoiceField(
        choices=["en", "hi", "mr"],
        required=False,
        default="en",
    )


class DiseaseFollowUpsSerializer(serializers.Serializer):
    symptoms = serializers.ListField(
        child=serializers.CharField(trim_whitespace=True, max_length=150),
        allow_empty=False,
    )
    age = serializers.IntegerField(required=False, allow_null=True, min_value=1, max_value=120, default=None)
    sex = serializers.CharField(required=False, allow_blank=True, default="", max_length=32)
    duration_days = serializers.IntegerField(required=False, allow_null=True, min_value=0, max_value=3650, default=None)
    language = serializers.ChoiceField(choices=["en", "hi", "mr"], required=False, default="en")


class DiseaseTriageSerializer(serializers.Serializer):
    symptoms = serializers.ListField(
        child=serializers.CharField(trim_whitespace=True, max_length=150),
        allow_empty=False,
    )
    age = serializers.IntegerField(required=False, allow_null=True, min_value=1, max_value=120, default=None)
    sex = serializers.CharField(required=False, allow_blank=True, default="", max_length=32)
    duration_days = serializers.IntegerField(required=False, allow_null=True, min_value=0, max_value=3650, default=None)
    severity = serializers.ChoiceField(
        choices=["mild", "moderate", "severe"],
        required=False,
        default="moderate",
    )
    follow_up_answers = serializers.DictField(
        child=serializers.CharField(max_length=500, allow_blank=True),
        required=False,
        default=dict,
    )
    notes = serializers.CharField(required=False, allow_blank=True, default="", max_length=2000)
    language = serializers.ChoiceField(choices=["en", "hi", "mr"], required=False, default="en")

    def validate_symptoms(self, value):
        cleaned = [s.strip() for s in value if s and s.strip()]
        if not cleaned:
            raise serializers.ValidationError("At least one valid symptom must be provided.")
        return cleaned
