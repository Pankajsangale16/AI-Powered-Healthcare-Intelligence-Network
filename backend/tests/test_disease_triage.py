import json
from unittest.mock import MagicMock, patch
import pytest

from apps.core.services import ServiceRegistry


@pytest.mark.django_db
class TestDiseaseHybridTriage:
    def test_workout_mapping_excludes_diet_items(self):
        svc = ServiceRegistry.get_disease_service()
        info = svc.get_information("Fungal infection")
        assert len(info["workout"]) > 0
        for item in info["workout"]:
            low = item.lower()
            assert "sugary foods" not in low
            assert "yogurt" not in low
            assert "stay hydrated" not in low

    def test_follow_ups_endpoint_for_sparse_symptom(self, api_client):
        resp = api_client.post(
            "/api/v1/disease/follow-ups/",
            {"symptoms": ["high_fever"], "age": 28, "duration_days": 1},
            format="json",
        )
        assert resp.status_code == 200
        qs = resp.json()["questions"]
        assert 2 <= len(qs) <= 3
        assert all("question" in q and "options" in q for q in qs)

    def test_single_mild_fever_avoids_extreme_sparse_diagnoses(self, api_client):
        resp = api_client.post(
            "/api/v1/disease/triage/",
            {
                "symptoms": ["high_fever"],
                "age": 26,
                "sex": "male",
                "duration_days": 1,
                "severity": "mild",
                "follow_up_answers": {"q1": "1-3 days", "q2": "Mild sore throat"},
            },
            format="json",
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert "aids" not in data["predicted_disease"].lower()
        assert all("aids" not in c["disease"].lower() for c in data["confidence_scores"])
        assert data["triage"]["level"] in ("low", "moderate", "high")
        assert data["recommended_specialist"]
        assert len(data["workout"]) > 0
        assert data["pipeline_sources"]["groq_llm"] is True

    def test_high_risk_chest_pain_escalates_triage_and_maps_cardiology(self, api_client):
        resp = api_client.post(
            "/api/v1/disease/triage/",
            {
                "symptoms": ["chest_pain", "breathlessness", "sweating"],
                "age": 58,
                "sex": "male",
                "duration_days": 1,
                "severity": "severe",
            },
            format="json",
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["triage"]["level"] == "high"
        assert "Urgent Care" in data["triage"]["label"]
        assert data["recommended_specialist"] == "Cardiology"

    def test_universal_disease_search_fuzzy_and_beyond_csv(self, api_client):
        # 1. Fuzzy match for misspelling of a dataset disease
        fuzzy_resp = api_client.get("/api/v1/disease/search/?q=diabetis")
        assert fuzzy_resp.status_code == 200
        fuzzy_data = fuzzy_resp.json()
        assert fuzzy_data["count"] >= 1
        assert fuzzy_data["results"][0]["disease"].lower() == "diabetes"
        assert fuzzy_data["results"][0]["source"] == "verified_dataset"
        assert fuzzy_data["results"][0]["recommended_specialist"] == "Endocrinology"

        # 2. Condition outside the 41-row CSV (e.g., PCOS) resolved via AI clinical knowledge base
        ai_resp = api_client.get("/api/v1/disease/search/?q=PCOS")
        assert ai_resp.status_code == 200
        ai_data = ai_resp.json()
        assert ai_data["count"] >= 1
        entry = ai_data["results"][0]
        assert entry["source"] == "clinical_ai_reference"
        assert "polycystic" in entry["disease"].lower() or "pcos" in entry["disease"].lower()
        assert len(entry["precautions"]) > 0
        assert len(entry["workout"]) > 0
        assert entry["recommended_specialist"] in ("Obstetrics & Gynecology", "Endocrinology")

        # 3. Non-medical gibberish returns empty list cleanly
        gib_resp = api_client.get("/api/v1/disease/search/?q=zxqwert12345")
        assert gib_resp.status_code == 200
        assert gib_resp.json()["count"] == 0

    def test_condition_drug_recommendations_for_common_cold_and_triage(self, api_client):
        cold_search = api_client.get("/api/v1/disease/search/?q=Common%20Cold")
        assert cold_search.status_code == 200
        cold_item = cold_search.json()["results"][0]
        assert len(cold_item["recommended_drugs"]) >= 3
        for drug in cold_item["recommended_drugs"]:
            assert drug["name"]
            assert drug["reason_category"] in ("Allergies", "Fever", "Pyrexia", "Pain", "Viral")
            assert drug["buy_link"].startswith("https://pharmeasy.in/search/all?name=")

        triage_resp = api_client.post(
            "/api/v1/disease/triage/",
            {
                "symptoms": ["continuous_sneezing", "runny_nose", "throat_irritation", "mild_fever"],
                "age": 29,
                "duration_days": 2,
                "severity": "mild",
            },
            format="json",
        )
        assert triage_resp.status_code == 200
        triage_data = triage_resp.json()
        assert len(triage_data["recommended_drugs"]) >= 3

    def test_triage_handles_non_numeric_llm_confidence_without_500(self, api_client):
        mock_choice = MagicMock()
        mock_choice.message.content = json.dumps({
            "primary_assessment": "Acute Viral Pharyngitis",
            "description": "Common viral throat inflammation.",
            "differentials": [
                {"disease": "Acute Viral Pharyngitis", "confidence": "fifty", "reasoning": "Fits sore throat."},
                {"disease": "Common Cold", "confidence": "30%", "reasoning": "Mild nasal symptoms."},
            ],
            "triage_level": "low",
            "precautions": ["Rest voice and hydrate"],
            "medications": ["Lozenges"],
            "diet": ["Warm liquids"],
            "exercises": ["Rest until throat pain resolves"],
            "recommended_specialist": "ENT / Otolaryngology",
        })
        mock_resp = MagicMock()
        mock_resp.choices = [mock_choice]
        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = mock_resp

        with patch("groq.Groq", return_value=mock_client):
            resp = api_client.post(
                "/api/v1/disease/triage/",
                {"symptoms": ["throat_irritation", "mild_fever"], "severity": "mild"},
                format="json",
            )
        assert resp.status_code == 200
        diffs = resp.json()["confidence_scores"]
        assert diffs[0]["confidence"] == 50.0
        assert diffs[1]["confidence"] == 30.0

    def test_multilingual_triage_and_follow_ups_preserve_english_specialist(self, api_client):
        followup_choice = MagicMock()
        followup_choice.message.content = json.dumps({
            "questions": [
                {
                    "id": "q1",
                    "question": "तुम्हाला खोकला किती दिवसांपासून आहे?",
                    "options": ["१-३ दिवस", "४-७ दिवस", "१ आठवड्यापेक्षा जास्त", "माहित नाही"],
                },
                {
                    "id": "q2",
                    "question": "सोबत ताप किंवा श्वास घेण्यास त्रास आहे का?",
                    "options": ["होय", "नाही", "माहित नाही"],
                },
            ]
        })
        followup_resp = MagicMock()
        followup_resp.choices = [followup_choice]

        triage_choice = MagicMock()
        triage_choice.message.content = json.dumps({
            "primary_assessment": "सामान्य सर्दी (Common Cold)",
            "description": "वरच्या श्वसनमार्गाचा सौम्य विषाणूजन्य संसर्ग.",
            "differentials": [
                {"disease": "सामान्य सर्दी", "confidence": 82, "reasoning": "सौम्य ताप व घसा खवखवणे."}
            ],
            "triage_level": "low",
            "triage_reasoning": "गंभीर लक्षणे आढळलेली नाहीत.",
            "red_flags": ["श्वास घेण्यास त्रास होणे"],
            "precautions": ["भरपूर पाणी प्या आणि विश्रांती घ्या"],
            "medications": ["पॅरासिटामॉल (आवश्यकतेनुसार)"],
            "diet": ["कोमट सूप आणि हळदीचे दूध"],
            "exercises": ["सौम्य श्वसन व्यायाम आणि विश्रांती"],
            "recommended_specialist": "General Practice",
            "specialist_reason": "प्राथमिक तपासणीसाठी जनरल प्रॅक्टिशनर योग्य आहेत.",
        })
        triage_resp = MagicMock()
        triage_resp.choices = [triage_choice]

        mock_client = MagicMock()
        mock_client.chat.completions.create.side_effect = [followup_resp, triage_resp]

        with patch("groq.Groq", return_value=mock_client):
            fu = api_client.post(
                "/api/v1/disease/follow-ups/",
                {"symptoms": ["cough"], "language": "mr"},
                format="json",
            )
            assert fu.status_code == 200
            assert fu.json()["questions"][0]["id"] == "q1"

            tr = api_client.post(
                "/api/v1/disease/triage/",
                {"symptoms": ["cough", "mild_fever", "throat_irritation"], "language": "mr"},
                format="json",
            )
            assert tr.status_code == 200
            data = tr.json()
            assert data["recommended_specialist"] == "General Medicine"
            assert "सामान्य सर्दी" in data["predicted_disease"]
            assert len(data["precautions"]) >= 1

    def test_multilingual_disease_search_lang_param(self, api_client):
        search_choice = MagicMock()
        search_choice.message.content = json.dumps({
            "items": [
                {
                    "disease": "सामान्य जुकाम (Common Cold)",
                    "description": "ऊपरी श्वसन तंत्र का हल्का वायरल संक्रमण।",
                    "precautions": ["आराम करें और गुनगुना पानी पिएं"],
                    "medications": ["पैरासिटामोल"],
                    "diet": ["गर्म सूप और हर्बल चाय"],
                    "workout": ["हल्की सैर और आराम"],
                    "red_flags": ["तेज बुखार या सांस फूलना"],
                }
            ]
        })
        search_resp = MagicMock()
        search_resp.choices = [search_choice]
        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = search_resp

        with patch("groq.Groq", return_value=mock_client):
            resp = api_client.get("/api/v1/disease/search/?q=Common%20Cold&lang=hi")
        assert resp.status_code == 200
        body = resp.json()
        assert body["count"] >= 1
        entry = body["results"][0]
        assert entry["recommended_specialist"] == "General Medicine"
        assert "सामान्य जुकाम" in entry["disease"]
