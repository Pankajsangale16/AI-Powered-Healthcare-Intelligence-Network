from django.contrib import admin
from .models import DoctorProfile, VerifiedReview


@admin.register(DoctorProfile)
class DoctorProfileAdmin(admin.ModelAdmin):
    list_display = ('name', 'specialization', 'city', 'country', 'consultation_fee', 'external_source', 'is_verified_provider')
    list_filter = ('specialization', 'external_source', 'is_verified_provider', 'country')
    search_fields = ('name', 'specialization', 'city', 'npi_number', 'clinic_name')


@admin.register(VerifiedReview)
class VerifiedReviewAdmin(admin.ModelAdmin):
    list_display = ('doctor', 'reviewer_name', 'rating', 'verification_status', 'visit_verified', 'created_at')
    list_filter = ('verification_status', 'visit_verified', 'rating')
    search_fields = ('doctor__name', 'reviewer_name', 'review_text', 'verification_reference')
