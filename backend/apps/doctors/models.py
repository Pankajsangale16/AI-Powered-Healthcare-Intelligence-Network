from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator


class DoctorProfile(models.Model):
    """
    Verified / imported healthcare provider profile cached in the local database.
    No synthetic or fake doctor profiles are ever seeded; records come from
    public registries (US NPI, OpenStreetMap) or verified CSV/JSON/API ingestion.
    """

    SOURCE_CHOICES = [
        ('google_places', 'Google Places API'),
        ('npi_registry', 'US NPI Registry'),
        ('osm_overpass', 'OpenStreetMap Registry'),
        ('imported_dataset', 'Imported Verified Dataset'),
        ('clinic_registration', 'Clinic / Admin Registration'),
    ]

    external_source = models.CharField(max_length=32, choices=SOURCE_CHOICES, default='clinic_registration')
    external_id = models.CharField(max_length=128, blank=True, default='', db_index=True)
    npi_number = models.CharField(max_length=32, blank=True, default='', db_index=True)

    name = models.CharField(max_length=255)
    credential = models.CharField(max_length=64, blank=True, default='')
    specialization = models.CharField(max_length=128, db_index=True)
    sub_specialties = models.JSONField(default=list, blank=True)
    taxonomy_code = models.CharField(max_length=64, blank=True, default='')

    clinic_name = models.CharField(max_length=255, blank=True, default='')
    address = models.CharField(max_length=500, blank=True, default='')
    city = models.CharField(max_length=128, blank=True, default='', db_index=True)
    state = models.CharField(max_length=128, blank=True, default='')
    country = models.CharField(max_length=128, blank=True, default='')
    postal_code = models.CharField(max_length=32, blank=True, default='')

    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    phone = models.CharField(max_length=64, blank=True, default='')

    consultation_fee = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
        help_text='Nullable when external registries do not publish consultation fees.',
    )
    fee_currency = models.CharField(max_length=8, default='USD')
    years_experience = models.PositiveIntegerField(null=True, blank=True)
    languages = models.JSONField(default=list, blank=True)
    bio = models.TextField(blank=True, default='')

    external_rating = models.FloatField(
        null=True,
        blank=True,
        validators=[MinValueValidator(0.0), MaxValueValidator(5.0)],
        help_text='Real rating retrieved from an external directory such as Google Places.',
    )
    external_review_count = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text='Real user rating count retrieved from an external directory such as Google Places.',
    )
    place_url = models.URLField(max_length=500, blank=True, default='')

    is_verified_provider = models.BooleanField(default=True)
    last_synced_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']
        indexes = [
            models.Index(fields=['external_source', 'external_id']),
            models.Index(fields=['specialization', 'city']),
        ]

    def __str__(self):
        return f"{self.name} ({self.specialization})"


class VerifiedReview(models.Model):
    """
    Genuine patient review tied to a DoctorProfile.
    Only reviews with verification_status='verified' contribute to recommendation scoring.
    """

    STATUS_CHOICES = [
        ('verified', 'Verified Visit'),
        ('pending', 'Pending Verification'),
    ]

    doctor = models.ForeignKey(DoctorProfile, on_delete=models.CASCADE, related_name='reviews')
    reviewer_name = models.CharField(max_length=128)
    rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    review_text = models.TextField()
    visit_verified = models.BooleanField(default=False)
    verification_reference = models.CharField(max_length=128, blank=True, default='')
    verification_status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default='pending', db_index=True
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.doctor.name} - {self.rating}/5 ({self.verification_status})"
