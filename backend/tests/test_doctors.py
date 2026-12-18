import io
import json
from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest
from PIL import Image, ImageDraw
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.doctors.models import DoctorProfile, VerifiedReview


@pytest.mark.django_db
class TestDoctorRecommendationModule:
    def test_specializations_catalog(self, api_client):
        resp = api_client.get('/api/v1/doctors/specializations/')
        assert resp.status_code == 200
        data = resp.json()
        assert data['count'] >= 15
        names = [s['name'] for s in data['results']]
        assert 'Cardiology' in names
        assert 'Dermatology' in names
        assert 'General Medicine' in names

    def test_analyze_text_and_json_report_non_diagnostic(self, api_client):
        txt_file = SimpleUploadedFile(
            'lab_summary.txt',
            b'Patient reports chest pain and palpitations. ECG: sinus tachycardia. Troponin: 0.01 ng/mL. LDL: 165 mg/dL.',
            content_type='text/plain',
        )
        resp = api_client.post('/api/v1/doctors/analyze-report/', {'file': txt_file}, format='multipart')
        assert resp.status_code == 200
        data = resp.json()
        assert data['observations']['has_text'] is True
        assert 'ECG / Cardiac Markers' in data['observations']['observed_panels']
        assert 'Lipid Profile / Cholesterol' in data['observations']['observed_panels']
        assert any(s['specialization'] == 'Cardiology' for s in data['suggested_specializations'])
        assert 'do not constitute a medical diagnosis' in data['clinical_disclaimer'].lower()

    def test_analyze_image_report_ocr_pipeline(self, api_client):
        img = Image.new('RGB', (480, 140), color='white')
        draw = ImageDraw.Draw(img)
        draw.text((20, 40), 'HbA1c: 8.2%   TSH: 6.1 mIU/L', fill='black')
        buf = io.BytesIO()
        img.save(buf, format='PNG')
        buf.seek(0)

        img_file = SimpleUploadedFile('report.png', buf.read(), content_type='image/png')
        resp = api_client.post('/api/v1/doctors/analyze-report/', {'file': img_file}, format='multipart')
        assert resp.status_code == 200
        data = resp.json()
        assert data['extraction_method'] == 'rapidocr_image'

    def test_recommend_handles_empty_db_and_missing_inputs(self, api_client):
        resp = api_client.post('/api/v1/doctors/recommend/', {}, format='json')
        assert resp.status_code == 200
        data = resp.json()
        assert data['success'] is True
        assert data['total_profiles_evaluated'] == 0
        assert data['recommendations'] == []
        assert len(data['specialization_insights']) >= 1
        assert len(data['patient_context']['missing_inputs']) == 3

    def test_xai_ranking_with_verified_reviews_fee_and_distance(self, api_client):
        # Create isolated test-DB records (rolled back automatically after test)
        cardio_near = DoctorProfile.objects.create(
            external_source='clinic_registration',
            name='Dr. Test Cardiologist Near',
            credential='MD',
            specialization='Cardiology',
            city='Testville',
            latitude=42.3601,
            longitude=-71.0589,
            consultation_fee=Decimal('90.00'),
            fee_currency='USD',
            bio='Interventional and preventive cardiology specialist.',
        )
        cardio_far_no_fee = DoctorProfile.objects.create(
            external_source='npi_registry',
            name='Dr. Test Cardiologist Far',
            credential='MD',
            specialization='Cardiology',
            city='Othercity',
            latitude=42.9000,
            longitude=-71.5000,
            consultation_fee=None,
            bio='General cardiology clinic.',
        )
        derm_near = DoctorProfile.objects.create(
            external_source='clinic_registration',
            name='Dr. Test Dermatologist',
            credential='MD',
            specialization='Dermatology',
            city='Testville',
            latitude=42.3605,
            longitude=-71.0595,
            consultation_fee=Decimal('60.00'),
            fee_currency='USD',
            bio='Skin rash and dermatology clinic.',
        )

        # Only verified reviews should count
        VerifiedReview.objects.create(
            doctor=cardio_near,
            reviewer_name='Patient A',
            rating=5,
            review_text='Thorough cardiac evaluation and clear explanation.',
            visit_verified=True,
            verification_reference='VISIT-1001',
            verification_status='verified',
        )
        VerifiedReview.objects.create(
            doctor=cardio_far_no_fee,
            reviewer_name='Unverified User',
            rating=1,
            review_text='Pending unverified review should not lower score.',
            visit_verified=False,
            verification_reference='',
            verification_status='pending',
        )

        resp = api_client.post(
            '/api/v1/doctors/recommend/',
            {
                'symptoms': ['chest_pain', 'palpitations'],
                'report_text': 'ECG shows sinus tachycardia; LDL cholesterol elevated.',
                'max_fee': 120,
                'latitude': 42.3601,
                'longitude': -71.0589,
                'preferred_distance_km': 20,
            },
            format='json',
        )
        assert resp.status_code == 200
        data = resp.json()
        recs = data['recommendations']
        assert len(recs) == 3

        # Near, within-budget, verified-reviewed cardiologist must rank #1
        assert recs[0]['id'] == cardio_near.id
        assert recs[1]['id'] == cardio_far_no_fee.id
        assert recs[2]['id'] == derm_near.id

        top = recs[0]
        assert top['verified_review_count'] == 1
        assert top['verified_rating'] == 5.0
        assert top['xai_explanation']['fee_status'] == 'within_budget'
        assert top['xai_explanation']['location_status'] == 'within_distance'
        assert 'Cardiology' in top['xai_explanation']['specialization_match']

        # Far cardiologist has missing fee & 0 verified reviews -> re-weighted transparently
        second = recs[1]
        assert second['verified_review_count'] == 0
        assert second['verified_rating'] is None
        assert second['score_breakdown']['fee_score'] is None
        assert second['score_breakdown']['review_score'] is None
        assert abs(sum(second['score_breakdown']['active_weights'].values()) - 1.0) < 0.02

    def test_csv_import_and_template_and_review_submission(self, api_client):
        tpl = api_client.get('/api/v1/doctors/import-template/')
        assert tpl.status_code == 200
        assert b'name,credential,specialization' in tpl.content

        csv_payload = (
            "name,credential,specialization,city,consultation_fee,fee_currency,bio\n"
            "Dr. Import Test,MD,Neurology,Pune,500,INR,Migraine and headache clinic\n"
        ).encode('utf-8')
        csv_file = SimpleUploadedFile('doctors.csv', csv_payload, content_type='text/csv')
        imp = api_client.post('/api/v1/doctors/import/', {'file': csv_file}, format='multipart')
        assert imp.status_code == 200
        assert imp.json()['imported_doctors'] == 1

        doc = DoctorProfile.objects.get(name='Dr. Import Test')
        # Submit unverified review -> pending
        r_pending = api_client.post(
            f'/api/v1/doctors/{doc.id}/reviews/',
            {'reviewer_name': 'User1', 'rating': 4, 'review_text': 'Good visit.'},
            format='json',
        )
        assert r_pending.status_code == 201
        assert r_pending.json()['verification_status'] == 'pending'

        # Submit verified review -> verified
        r_verified = api_client.post(
            f'/api/v1/doctors/{doc.id}/reviews/',
            {
                'reviewer_name': 'User2',
                'rating': 5,
                'review_text': 'Detailed neurological exam.',
                'verification_reference': 'OPD-9921',
            },
            format='json',
        )
        assert r_verified.status_code == 201
        assert r_verified.json()['verification_status'] == 'verified'

    def test_registry_sync_handles_unreachable_without_fake_data(self, api_client):
        with patch('apps.doctors.registry_client.geocode_location', return_value=None), \
             patch('apps.doctors.registry_client.fetch_google_places_providers', return_value={'reachable': False, 'records': [], 'error': 'Key missing'}), \
             patch('apps.doctors.registry_client.fetch_npi_registry_providers', return_value={'reachable': False, 'records': [], 'error': 'Network unreachable'}):
            resp = api_client.post(
                '/api/v1/doctors/sync-registry/',
                {'location': 'Nowhereville', 'source': 'auto'},
                format='json',
            )
            assert resp.status_code == 200
            data = resp.json()
            assert data['total_fetched'] == 0
            assert data['total_upserted'] == 0
            assert DoctorProfile.objects.count() == 0

    def test_google_places_sync_weighted_ranking_and_min_rating_filter(self, api_client, monkeypatch):
        monkeypatch.setenv('GOOGLE_PLACES_API_KEY', 'test-google-key')
        mock_gp_response = MagicMock()
        mock_gp_response.status_code = 200
        mock_gp_response.json.return_value = {
            'places': [
                {
                    'id': 'gp_high_volume',
                    'displayName': {'text': 'Dr. Popular Heart Care'},
                    'formattedAddress': 'MG Road, Pune, Maharashtra, India',
                    'rating': 4.8,
                    'userRatingCount': 120,
                    'location': {'latitude': 18.5204, 'longitude': 73.8567},
                    'types': ['doctor', 'health'],
                },
                {
                    'id': 'gp_single_review',
                    'displayName': {'text': 'Dr. Single Review Clinic'},
                    'formattedAddress': 'FC Road, Pune, Maharashtra, India',
                    'rating': 5.0,
                    'userRatingCount': 1,
                    'location': {'latitude': 18.5204, 'longitude': 73.8567},
                    'types': ['doctor'],
                },
                {
                    'id': 'gp_low_rating',
                    'displayName': {'text': 'Dr. Low Rated Clinic'},
                    'formattedAddress': 'Camp, Pune, Maharashtra, India',
                    'rating': 3.2,
                    'userRatingCount': 40,
                    'location': {'latitude': 18.5204, 'longitude': 73.8567},
                    'types': ['doctor'],
                },
            ]
        }

        with patch('apps.doctors.registry_client.geocode_location', return_value={
            'latitude': 18.5204, 'longitude': 73.8567, 'city': 'Pune',
            'state': 'Maharashtra', 'country': 'India', 'country_code': 'IN',
            'display_name': 'Pune, Maharashtra, India', 'provider': 'open_meteo_geocoding',
        }), patch('apps.doctors.registry_client.requests.post', return_value=mock_gp_response) as mock_post:
            sync_resp = api_client.post(
                '/api/v1/doctors/sync-registry/',
                {'location': 'Pune, Maharashtra', 'specialization': 'Cardiology', 'source': 'google_places'},
                format='json',
            )
            assert sync_resp.status_code == 200
            assert sync_resp.json()['total_upserted'] == 3

            # Verify exact Google Places API (New) endpoint and low-cost FieldMask header
            called_url = mock_post.call_args.args[0]
            called_headers = mock_post.call_args.kwargs['headers']
            assert called_url == 'https://places.googleapis.com/v1/places:searchText'
            assert 'places.displayName' in called_headers['X-Goog-FieldMask']
            assert 'places.rating' in called_headers['X-Goog-FieldMask']
            assert 'places.userRatingCount' in called_headers['X-Goog-FieldMask']

        # Now query recommend with min_verified_rating=4.0 -> filters out 3.2★ clinic
        # And 4.8★ with 120 reviews (score 3.66) must outrank 5.0★ with 1 review (score 3.503)
        rec_resp = api_client.post(
            '/api/v1/doctors/recommend/',
            {
                'symptoms': ['chest_pain'],
                'location': 'Pune, Maharashtra',
                'latitude': 18.5204,
                'longitude': 73.8567,
                'min_verified_rating': 4.0,
            },
            format='json',
        )
        assert rec_resp.status_code == 200
        recs = rec_resp.json()['recommendations']
        assert len(recs) == 2
        assert recs[0]['name'] == 'Dr. Popular Heart Care'
        assert recs[1]['name'] == 'Dr. Single Review Clinic'
        assert recs[0]['popularity_weighted_score'] > recs[1]['popularity_weighted_score']
