"""
Hybrid Clinical Triage & Disease Assessment Service.
Combines:
1. RandomForest.pkl baseline ML scoring (DiseaseService)
2. Groq LLM structured JSON clinical validation & triage stratification
3. Deterministic sparse-input & red-flag clinical guardrails
"""

import json
import logging
import os
import re
from typing import Any, Dict, List, Optional
from thefuzz import process as fuzz_process

from apps.core.services import ServiceRegistry, normalize_disease_name
from apps.doctors.registry_client import map_taxonomy_to_specialization

logger = logging.getLogger(__name__)

LANGUAGE_LABELS: Dict[str, str] = {
    "en": "English",
    "hi": "Hindi (हिन्दी)",
    "mr": "Marathi (मराठी)",
}

TRIAGE_LABELS_I18N: Dict[str, Dict[str, str]] = {
    "en": {
        "low": "Low Risk — Home Care",
        "moderate": "Moderate — Consult Doctor Within 24h",
        "high": "High Risk — Urgent Care",
    },
    "hi": {
        "low": "कम जोखिम — घरेलू देखभाल",
        "moderate": "मध्यम जोखिम — 24 घंटे में डॉक्टर से मिलें",
        "high": "उच्च जोखिम — तुरंत चिकित्सा सहायता लें",
    },
    "mr": {
        "low": "कमी धोका — घरगुती काळजी",
        "moderate": "मध्यम धोका — २४ तासांत डॉक्टरांचा सल्ला घ्या",
        "high": "जास्त धोका — तातडीची वैद्यकीय मदत घ्या",
    },
}

DISEASE_TO_SPECIALIST: Dict[str, str] = {
    "fungal infection": "Dermatology",
    "allergy": "General Medicine",
    "gerd": "Gastroenterology",
    "chronic cholestasis": "Gastroenterology",
    "drug reaction": "Dermatology",
    "peptic ulcer disease": "Gastroenterology",
    "aids": "General Medicine",
    "diabetes": "Endocrinology",
    "gastroenteritis": "Gastroenterology",
    "bronchial asthma": "Pulmonology",
    "hypertension": "Cardiology",
    "migraine": "Neurology",
    "cervical spondylosis": "Orthopedics",
    "paralysis (brain hemorrhage)": "Neurology",
    "jaundice": "Gastroenterology",
    "malaria": "General Medicine",
    "chicken pox": "General Medicine",
    "dengue": "General Medicine",
    "typhoid": "General Medicine",
    "hepatitis a": "Gastroenterology",
    "hepatitis b": "Gastroenterology",
    "hepatitis c": "Gastroenterology",
    "hepatitis d": "Gastroenterology",
    "hepatitis e": "Gastroenterology",
    "alcoholic hepatitis": "Gastroenterology",
    "tuberculosis": "Pulmonology",
    "common cold": "General Medicine",
    "pneumonia": "Pulmonology",
    "dimorphic hemmorhoids(piles)": "Gastroenterology",
    "heart attack": "Cardiology",
    "varicose veins": "Cardiology",
    "hypothyroidism": "Endocrinology",
    "hyperthyroidism": "Endocrinology",
    "hypoglycemia": "Endocrinology",
    "osteoarthristis": "Orthopedics",
    "arthritis": "Rheumatology",
    "(vertigo) paroymsal positional vertigo": "ENT / Otolaryngology",
    "acne": "Dermatology",
    "urinary tract infection": "Urology",
    "psoriasis": "Dermatology",
    "impetigo": "Dermatology",
}

# Symptoms that indicate potential high-urgency red flags
HIGH_RISK_SYMPTOMS = {
    "chest pain",
    "breathlessness",
    "weakness of one body side",
    "slurred speech",
    "altered sensorium",
    "coma",
    "stomach bleeding",
    "blood in sputum",
    "acute liver failure",
}

FOLLOW_UP_TEMPLATES: Dict[str, List[Dict[str, Any]]] = {
    "fever": [
        {
            "id": "fever_duration",
            "question": "How long have you had this fever?",
            "options": ["Less than 24 hours", "1–3 days", "4+ days"],
        },
        {
            "id": "fever_associated",
            "question": "Which associated symptoms are also present?",
            "options": ["Chills & body aches", "Cough & sore throat", "Headache & fatigue", "None of these"],
        },
    ],
    "headache": [
        {
            "id": "headache_onset",
            "question": "How did the headache start and feel?",
            "options": ["Gradual throbbing / tension", "One-sided with light sensitivity", "Sudden severe 'worst ever'"],
        },
        {
            "id": "headache_associated",
            "question": "Any accompanying symptoms?",
            "options": ["Nausea or dizziness", "Sinus pressure / runny nose", "Stiff neck or high fever", "None"],
        },
    ],
    "cough": [
        {
            "id": "cough_type",
            "question": "What type of cough are you experiencing?",
            "options": ["Dry & irritating", "Productive with phlegm", "With shortness of breath or chest tightness"],
        },
        {
            "id": "cough_associated",
            "question": "Do you also have fever, congestion, or throat irritation?",
            "options": ["Mild fever & runny nose", "Sore throat only", "High fever (>3 days)"],
        },
    ],
    "chest pain": [
        {
            "id": "chest_nature",
            "question": "How would you describe the chest discomfort?",
            "options": ["Pressure/tightness with exertion", "Burning after meals (acidity)", "Sharp pain worsening with deep breath"],
        },
        {
            "id": "chest_redflags",
            "question": "Are you experiencing shortness of breath, sweating, or pain radiating to arm/jaw?",
            "options": ["No", "Mild shortness of breath", "Yes — sweating / radiating pain"],
        },
    ],
    "skin rash": [
        {
            "id": "rash_pattern",
            "question": "What does the rash look or feel like?",
            "options": ["Itchy red patches/bumps", "Dry scaly plaques", "Blisters or spreading warmth/fever"],
        },
    ],
    "back pain": [
        {
            "id": "back_radiation",
            "question": "Does the back pain travel down a leg or cause numbness/tingling?",
            "options": ["Localized ache only", "Pain radiating down leg", "With fever or bladder/bowel changes"],
        },
    ],
}

DEFAULT_FOLLOW_UPS: List[Dict[str, Any]] = [
    {
        "id": "onset_pattern",
        "question": "How quickly did your symptoms appear?",
        "options": ["Gradually over days", "Suddenly within hours", "Recurring / chronic"],
    },
    {
        "id": "associated_general",
        "question": "Are you experiencing any general systemic symptoms?",
        "options": ["Fever or chills", "Fatigue or body ache", "Nausea or dizziness", "None of the above"],
    },
]


class HybridDiseaseTriageService:
    def __init__(self):
        self._disease_search_cache: Dict[str, List[Dict[str, Any]]] = {}

    @staticmethod
    def _groq_json_chat(client, primary_model: str, messages: List[Dict[str, str]], temperature: float, max_tokens: int):
        models = [primary_model] + [m for m in ("openai/gpt-oss-20b", "qwen/qwen3.8-27b") if m != primary_model]
        last_exc = None
        for m in models:
            try:
                return client.chat.completions.create(
                    model=m,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    response_format={"type": "json_object"},
                    messages=messages,
                )
            except Exception as exc:
                last_exc = exc
                if "429" in str(exc) or "rate_limit" in str(exc).lower():
                    logger.warning("Groq triage model %s rate-limited, falling back: %s", m, exc)
                    continue
                raise
        raise last_exc

    def _lookup_recommended_drugs(
        self,
        condition_name: str,
        symptoms: Optional[List[str]] = None,
        medication_hints: Optional[List[str]] = None,
        limit: int = 5,
    ) -> List[Dict[str, Any]]:
        try:
            drug_svc = ServiceRegistry.get_drug_service()
            return drug_svc.recommend_for_condition(
                condition_name=condition_name,
                symptoms=symptoms,
                medication_hints=medication_hints,
                limit=limit,
            )
        except Exception as exc:
            logger.warning("Condition drug lookup unavailable: %s", exc)
            return []

    def search_all_diseases(self, query: str, language: str = "en") -> List[Dict[str, Any]]:
        """
        Universal disease search covering:
        1. Exact / prefix / substring matches in the verified 41-disease dataset (preserving parity)
        2. Fuzzy spelling correction against the verified dataset
        3. Any other medical condition via FAISS medical context + Groq structured clinical reference
        Supports English ('en'), Hindi ('hi'), and Marathi ('mr') patient-facing output.
        """
        q_clean = " ".join((query or "").strip().split())
        if len(q_clean) < 2:
            return []
        lang = language if language in LANGUAGE_LABELS else "en"
        q_lower = q_clean.lower()
        cache_key = f"{lang}:{q_lower}"

        disease_svc = ServiceRegistry.get_disease_service()
        local_matches = disease_svc.search(q_clean)

        # Fuzzy fallback for slight misspellings of the 41 verified dataset diseases
        if not local_matches and len(q_clean) >= 4:
            fuzzy_hits = fuzz_process.extract(q_clean, disease_svc.disease_names, limit=3)
            for name, score in fuzzy_hits:
                if score >= 82:
                    local_matches.append(disease_svc.get_information(name))

        enriched_local: List[Dict[str, Any]] = []
        for item in local_matches:
            norm_name = normalize_disease_name(item.get("disease", ""))
            specialist = DISEASE_TO_SPECIALIST.get(norm_name, "General Medicine")
            enriched_local.append({
                **item,
                "source": "verified_dataset",
                "recommended_specialist": specialist,
                "common_symptoms": item.get("common_symptoms", []),
                "red_flags": item.get("red_flags", [
                    "High persistent fever, severe pain, or difficulty breathing",
                    "Sudden dizziness, confusion, or inability to keep fluids down",
                ]),
                "recommended_drugs": self._lookup_recommended_drugs(
                    condition_name=item.get("disease", ""),
                    medication_hints=item.get("medications", []),
                    limit=5,
                ),
            })

        if enriched_local and lang == "en":
            return enriched_local

        if cache_key in self._disease_search_cache:
            return self._disease_search_cache[cache_key]

        if enriched_local and lang != "en":
            translated = self._translate_disease_entries(enriched_local, lang)
            self._disease_search_cache[cache_key] = translated
            return translated

        api_key = (os.environ.get("GROQ_API_KEY") or "").strip()
        if not api_key:
            return []

        # Pull optional context if ChatbotService vectorstore is already initialized
        rag_context = ""
        try:
            if ServiceRegistry._chatbot_service and ServiceRegistry._chatbot_service.vectorstore:
                docs = ServiceRegistry._chatbot_service.vectorstore.similarity_search(q_clean, k=3)
                rag_context = "\n".join(d.page_content[:350] for d in docs)
        except Exception:
            pass

        target_lang_label = LANGUAGE_LABELS[lang]
        try:
            from groq import Groq
            client = Groq(api_key=api_key, timeout=12.0)
            model_name = os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b")

            prompt = f"""Provide an accurate, educational medical reference entry for the searched condition: "{q_clean}".
Target Language for patient-facing text values: {target_lang_label}
{f'Reference snippets:{chr(10)}{rag_context}' if rag_context else ''}

Rules:
1. If "{q_clean}" is NOT a real medical disease, symptom, syndrome, or health condition (e.g. random gibberish or unrelated non-medical word), return {{"is_valid_condition": false}}.
2. If it IS a real medical condition (or common abbreviation like PCOS, GERD, UTI, COPD, ADHD), return {{"is_valid_condition": true, ...}}.
3. Keep all JSON keys strictly in English. Write all descriptive string values ("disease", "description", "common_symptoms", "precautions", "medications", "diet", "workout", "red_flags") in natural, patient-friendly {target_lang_label}.
4. Under "workout", provide ONLY real physical activity, mobility, or rest-pacing advice (NEVER diet or food advice).
5. Under "recommended_specialist", ALWAYS keep the exact English specialty from: Cardiology, Dermatology, Gastroenterology, Neurology, Orthopedics, Pulmonology, Endocrinology, Nephrology, Urology, ENT / Otolaryngology, Ophthalmology, Psychiatry, Obstetrics & Gynecology, Rheumatology, Hematology, General Medicine.

Return exact JSON:
{{
  "is_valid_condition": true,
  "disease": "Canonical Condition Name in {target_lang_label}",
  "description": "2-3 sentence clear medical explanation in {target_lang_label}.",
  "common_symptoms": ["Symptom 1", "Symptom 2", "Symptom 3", "Symptom 4", "Symptom 5"],
  "precautions": ["Precaution 1", "Precaution 2", "Precaution 3", "Precaution 4"],
  "medications": ["Medication class / example 1 (with safety note)", "Option 2", "Option 3"],
  "diet": ["Dietary tip 1", "Dietary tip 2", "Dietary tip 3", "Dietary tip 4"],
  "workout": ["Physical activity / rest tip 1", "Tip 2", "Tip 3"],
  "red_flags": ["Urgent warning sign 1", "Warning sign 2", "Warning sign 3"],
  "recommended_specialist": "General Medicine"
}}"""

            completion = self._groq_json_chat(
                client=client,
                primary_model=model_name,
                temperature=0.1,
                max_tokens=2500,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are a concise, evidence-based clinical encyclopedia assistant. "
                            "Return valid JSON only. Never fabricate fake conditions for gibberish queries."
                        ),
                    },
                    {"role": "user", "content": prompt},
                ],
            )
            payload = json.loads(completion.choices[0].message.content or "{}")
            if not payload.get("is_valid_condition") or not payload.get("disease"):
                self._disease_search_cache[cache_key] = []
                return []

            specialist = map_taxonomy_to_specialization(
                str(payload.get("recommended_specialist") or "General Medicine")
            )
            ai_entry = {
                "disease": str(payload["disease"]),
                "source": "clinical_ai_reference",
                "description": str(payload.get("description") or ""),
                "common_symptoms": [str(x) for x in (payload.get("common_symptoms") or [])[:6]],
                "precautions": [str(x) for x in (payload.get("precautions") or [])[:6]],
                "medications": [str(x) for x in (payload.get("medications") or [])[:6]],
                "diet": [str(x) for x in (payload.get("diet") or [])[:6]],
                "workout": [str(x) for x in (payload.get("workout") or [])[:6]],
                "red_flags": [str(x) for x in (payload.get("red_flags") or [])[:5]],
                "recommended_specialist": specialist,
                "recommended_drugs": self._lookup_recommended_drugs(
                    condition_name=q_clean,
                    symptoms=[str(x) for x in (payload.get("common_symptoms") or [])[:6]],
                    medication_hints=[str(x) for x in (payload.get("medications") or [])[:6]],
                    limit=5,
                ),
            }
            self._disease_search_cache[cache_key] = [ai_entry]
            return [ai_entry]
        except Exception as exc:
            logger.warning("Universal AI disease search failed for '%s': %s", q_clean, exc)
            return []

    def _translate_disease_entries(self, entries: List[Dict[str, Any]], language: str) -> List[Dict[str, Any]]:
        api_key = (os.environ.get("GROQ_API_KEY") or "").strip()
        if not api_key or language not in LANGUAGE_LABELS or language == "en":
            return entries
        target_lang = LANGUAGE_LABELS[language]
        try:
            from groq import Groq
            client = Groq(api_key=api_key, timeout=10.0)
            model_name = os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b")
            compact = [
                {
                    "disease": e["disease"],
                    "description": e["description"],
                    "precautions": e.get("precautions", []),
                    "medications": e.get("medications", []),
                    "diet": e.get("diet", []),
                    "workout": e.get("workout", []),
                    "red_flags": e.get("red_flags", []),
                }
                for e in entries[:3]
            ]
            resp = self._groq_json_chat(
                client=client,
                primary_model=model_name,
                temperature=0.1,
                max_tokens=2000,
                messages=[
                    {
                        "role": "system",
                        "content": f"Translate all JSON string values into natural, patient-friendly {target_lang}. Keep JSON keys in English.",
                    },
                    {"role": "user", "content": json.dumps({"items": compact})},
                ],
            )
            translated_items = json.loads(resp.choices[0].message.content or "{}").get("items") or []
            merged: List[Dict[str, Any]] = []
            for idx, orig in enumerate(entries):
                if idx < len(translated_items) and isinstance(translated_items[idx], dict):
                    tr = translated_items[idx]
                    merged.append({
                        **orig,
                        "disease": str(tr.get("disease") or orig["disease"]),
                        "description": str(tr.get("description") or orig["description"]),
                        "precautions": [str(x) for x in (tr.get("precautions") or orig["precautions"])],
                        "medications": [str(x) for x in (tr.get("medications") or orig["medications"])],
                        "diet": [str(x) for x in (tr.get("diet") or orig["diet"])],
                        "workout": [str(x) for x in (tr.get("workout") or orig["workout"])],
                        "red_flags": [str(x) for x in (tr.get("red_flags") or orig.get("red_flags", []))],
                    })
                else:
                    merged.append(orig)
            return merged
        except Exception as exc:
            logger.warning("Failed to translate disease search results to %s: %s", language, exc)
            return entries

    def generate_follow_ups(
        self,
        symptoms: List[str],
        age: Optional[int] = None,
        sex: str = "",
        duration_days: Optional[int] = None,
        language: str = "en",
    ) -> List[Dict[str, Any]]:
        """Generate 2–3 targeted clinical follow-up questions for sparse inputs."""
        lang = language if language in LANGUAGE_LABELS else "en"
        target_lang_label = LANGUAGE_LABELS[lang]
        disease_svc = ServiceRegistry.get_disease_service()
        cleaned = []
        for s in symptoms:
            m = disease_svc.correct_spelling(s) or s.strip().lower().replace("_", " ")
            if m and m not in cleaned:
                cleaned.append(m)

        # Try Groq LLM for personalized clinical follow-ups first
        api_key = (os.environ.get("GROQ_API_KEY") or "").strip()
        if api_key and cleaned:
            try:
                from groq import Groq
                client = Groq(api_key=api_key, timeout=6.0)
                model_name = os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b")
                prompt = (
                    f"Patient symptoms: {', '.join(cleaned)}. "
                    f"Age: {age or 'unspecified'}, Sex: {sex or 'unspecified'}, Duration: {duration_days or 'unspecified'} days.\n"
                    f"Target Language: {target_lang_label}.\n"
                    "Generate 3 concise, high-value medical triage follow-up questions to refine possible causes "
                    f"and check red flags. Keep JSON keys in English ('questions', 'id', 'question', 'options'), "
                    f"and write 'question' and 'options' in natural {target_lang_label}. Return ONLY JSON: "
                    '{"questions": [{"id": "q1", "question": "...", "options": ["...", "...", "..."]}]}'
                )
                resp = self._groq_json_chat(
                    client=client,
                    primary_model=model_name,
                    temperature=0.2,
                    max_tokens=1500,
                    messages=[
                        {"role": "system", "content": "You are a careful clinical triage assistant. Return valid JSON only."},
                        {"role": "user", "content": prompt},
                    ],
                )
                parsed = json.loads(resp.choices[0].message.content or "{}")
                qs = parsed.get("questions") or []
                valid_qs = [
                    {
                        "id": str(q.get("id") or f"q{i+1}"),
                        "question": str(q.get("question", "")).strip(),
                        "options": [str(o) for o in (q.get("options") or [])[:4]],
                    }
                    for i, q in enumerate(qs[:3])
                    if q.get("question")
                ]
                if len(valid_qs) >= 2:
                    return valid_qs
            except Exception as exc:
                logger.warning("Groq follow-up generation fell back to templates: %s", exc)

        # Curated template fallback
        selected: List[Dict[str, Any]] = []
        for sym in cleaned:
            for key, qs in FOLLOW_UP_TEMPLATES.items():
                if key in sym or sym in key:
                    for q in qs:
                        if q["id"] not in {x["id"] for x in selected}:
                            selected.append(q)
        for q in DEFAULT_FOLLOW_UPS:
            if len(selected) >= 3:
                break
            if q["id"] not in {x["id"] for x in selected}:
                selected.append(q)
        return selected[:3]

    def _compute_baseline_triage(
        self,
        symptoms: List[str],
        age: Optional[int],
        duration_days: Optional[int],
        severity: str,
        follow_up_answers: Dict[str, str],
    ) -> Dict[str, Any]:
        sym_set = set(symptoms)
        ans_text = " ".join(str(v).lower() for v in follow_up_answers.values())

        has_red_flag = bool(sym_set & HIGH_RISK_SYMPTOMS) or any(
            k in ans_text
            for k in (
                "worst ever",
                "radiating",
                "sweating",
                "bladder",
                "bowel",
                "shortness of breath",
                "chest pain",
                "difficulty breathing",
            )
        )
        if has_red_flag or severity.lower() == "severe":
            return {
                "triage_level": "high",
                "triage_label": "High Risk — Urgent Care",
                "triage_reasoning": "Potential high-risk symptom profile or severe intensity warrants prompt clinical evaluation.",
            }

        if (
            severity.lower() == "moderate"
            or (duration_days is not None and duration_days >= 4)
            or (age is not None and (age >= 65 or age <= 5))
            or len(symptoms) >= 4
        ):
            return {
                "triage_level": "moderate",
                "triage_label": "Moderate — Consult Doctor Within 24h",
                "triage_reasoning": "Symptom duration, moderate severity, or patient age suggests scheduling a medical visit within 24 hours.",
            }

        return {
            "triage_level": "low",
            "triage_label": "Low Risk — Home Care",
            "triage_reasoning": "Mild, limited symptoms without urgent red flags; supportive care and monitoring are typically appropriate.",
        }

    def _infer_specialist_from_symptoms(self, symptoms: List[str]) -> str:
        joined = " ".join(symptoms).lower()
        if any(k in joined for k in ("chest pain", "palpitation", "fast heart")):
            return "Cardiology"
        if any(k in joined for k in ("skin rash", "itching", "pimple", "blister", "peeling")):
            return "Dermatology"
        if any(k in joined for k in ("stomach", "abdominal", "acidity", "vomiting", "diarrhoea", "jaundice", "yellow")):
            return "Gastroenterology"
        if any(k in joined for k in ("headache", "dizziness", "vertigo", "spinning", "slurred", "weakness")):
            return "Neurology"
        if any(k in joined for k in ("back pain", "neck pain", "joint pain", "knee", "hip")):
            return "Orthopedics"
        if any(k in joined for k in ("cough", "phlegm", "breathlessness", "sputum")):
            return "Pulmonology"
        if any(k in joined for k in ("burning micturition", "urine", "bladder")):
            return "Urology"
        if any(k in joined for k in ("blurred", "vision", "eyes")):
            return "Ophthalmology"
        if any(k in joined for k in ("throat", "sinus", "sneezing", "smell")):
            return "ENT / Otolaryngology"
        return "General Medicine"

    def _sanitize_rf_sparse_bias(
        self,
        rf_result: Dict[str, Any],
        cleaned_symptoms: List[str],
    ) -> Dict[str, Any]:
        """
        Guardrail against Kaggle RandomForest sparse-input overfitting:
        e.g., 1-2 common symptoms like fever/headache triggering AIDS or Paralysis.
        """
        sparse_extreme = {"aids", "paralysis (brain hemorrhage)", "dimorphic hemmorhoids(piles)"}
        scores = rf_result.get("confidence_scores") or []
        if len(cleaned_symptoms) <= 2:
            filtered = [s for s in scores if s["disease"].lower() not in sparse_extreme]
            if not filtered:
                filtered = [{"disease": "Acute Viral / General Febrile Illness", "confidence": 55.0}]
            return {
                "primary": filtered[0]["disease"],
                "scores": filtered,
            }
        return {
            "primary": rf_result.get("predicted_disease", "General Clinical Evaluation"),
            "scores": scores,
        }

    def predict_hybrid(
        self,
        symptoms: List[str],
        age: Optional[int] = None,
        sex: str = "",
        duration_days: Optional[int] = None,
        severity: str = "moderate",
        follow_up_answers: Optional[Dict[str, str]] = None,
        notes: str = "",
        language: str = "en",
    ) -> Dict[str, Any]:
        lang = language if language in LANGUAGE_LABELS else "en"
        target_lang_label = LANGUAGE_LABELS[lang]
        disease_svc = ServiceRegistry.get_disease_service()
        follow_up_answers = follow_up_answers or {}

        # Normalize symptoms cleanly, preserving free-text symptoms too
        cleaned_symptoms: List[str] = []
        rf_symptoms: List[str] = []
        for s in symptoms:
            raw_clean = " ".join(str(s or "").strip().lower().replace("_", " ").split())
            if not raw_clean:
                continue
            matched = disease_svc.correct_spelling(raw_clean)
            if matched:
                if matched not in rf_symptoms:
                    rf_symptoms.append(matched)
                if matched not in cleaned_symptoms:
                    cleaned_symptoms.append(matched)
            elif raw_clean not in cleaned_symptoms:
                cleaned_symptoms.append(raw_clean)

        if not cleaned_symptoms:
            return {
                "success": False,
                "error": "Please enter at least one symptom to run clinical triage.",
            }

        # 1. Baseline RandomForest scoring
        rf_raw = disease_svc.predict(rf_symptoms) if rf_symptoms else {"success": False, "confidence_scores": []}
        rf_sanitized = self._sanitize_rf_sparse_bias(rf_raw, cleaned_symptoms)
        rf_candidates = rf_raw.get("confidence_scores") or []

        # 2. Baseline deterministic triage & specialist fallback
        base_triage = self._compute_baseline_triage(
            cleaned_symptoms, age, duration_days, severity, follow_up_answers
        )
        fallback_specialist = self._infer_specialist_from_symptoms(cleaned_symptoms)
        fallback_details = disease_svc.get_information(rf_sanitized["primary"]) if rf_sanitized["scores"] else {}

        # 3. Groq LLM Clinical Validation & Structured JSON Output
        api_key = (os.environ.get("GROQ_API_KEY") or "").strip()
        llm_used = False
        llm_payload: Dict[str, Any] = {}

        if api_key:
            try:
                from groq import Groq
                client = Groq(api_key=api_key, timeout=12.0)
                model_name = os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b")

                follow_up_str = "; ".join(f"{k}: {v}" for k, v in follow_up_answers.items() if v) or "None"
                rf_str = ", ".join(f"{c['disease']} ({c['confidence']}%)" for c in rf_candidates[:4]) or "None"

                user_prompt = f"""Evaluate this patient presentation carefully and return ONLY valid JSON:
- Target Output Language: {target_lang_label}
- Symptoms: {', '.join(cleaned_symptoms)}
- Patient Age: {age or 'Not provided'}
- Sex: {sex or 'Not provided'}
- Duration: {f'{duration_days} days' if duration_days is not None else 'Not provided'}
- Severity: {severity}
- Follow-up answers: {follow_up_str}
- Extra notes: {notes or 'None'}
- Baseline ML (RandomForest) raw outputs: {rf_str}

Important clinical instructions:
1. Do NOT blindly trust sparse RandomForest artifacts (e.g., never output AIDS, Brain Hemorrhage, or Hemorrhoids from mild/isolated symptoms like fever or headache alone).
2. Output realistic common primary-care/specialist differentials sorted by clinical likelihood.
3. Keep all JSON keys strictly in English. Write all patient-facing text values ("primary_assessment", "description", "differentials[].disease", "differentials[].reasoning", "triage_reasoning", "red_flags", "precautions", "medications", "diet", "exercises", "specialist_reason") in natural, patient-friendly {target_lang_label}.
4. Under "exercises", provide ONLY real physical activity, mobility, or rest-pacing advice (NEVER diet or hydration advice).
5. Under "recommended_specialist", ALWAYS keep the exact English specialty name from: Cardiology, Dermatology, Gastroenterology, Neurology, Orthopedics, Pulmonology, Endocrinology, Nephrology, Urology, ENT / Otolaryngology, Ophthalmology, Psychiatry, Obstetrics & Gynecology, Rheumatology, Hematology, General Medicine.

Return exact JSON schema:
{{
  "primary_assessment": "Most likely clinical category/condition (educational)",
  "description": "2-3 sentence plain-language explanation",
  "differentials": [
    {{"disease": "Condition 1", "confidence": 55, "reasoning": "Why it fits"}},
    {{"disease": "Condition 2", "confidence": 25, "reasoning": "Why it fits"}},
    {{"disease": "Condition 3", "confidence": 12, "reasoning": "Why it fits"}}
  ],
  "triage_level": "low | moderate | high",
  "triage_label": "Low Risk — Home Care | Moderate — Consult Doctor Within 24h | High Risk — Urgent Care",
  "triage_reasoning": "1-2 sentence explanation factoring duration, severity, and red flags",
  "red_flags": ["Warning sign 1", "Warning sign 2", "Warning sign 3"],
  "precautions": ["Precaution 1", "Precaution 2", "Precaution 3", "Precaution 4"],
  "medications": ["OTC/clinical option 1 (safety note)", "Option 2", "Option 3"],
  "diet": ["Diet tip 1", "Diet tip 2", "Diet tip 3", "Diet tip 4"],
  "exercises": ["Physical activity/rest tip 1", "Tip 2", "Tip 3"],
  "recommended_specialist": "General Medicine",
  "specialist_reason": "Why this specialist should be consulted"
}}"""

                completion = self._groq_json_chat(
                    client=client,
                    primary_model=model_name,
                    temperature=0.2,
                    max_tokens=2500,
                    messages=[
                        {
                            "role": "system",
                            "content": (
                                "You are a cautious clinical decision-support & triage AI. "
                                "Always prioritize patient safety, filter improbable sparse-input overfitting, "
                                "and return valid JSON only."
                            ),
                        },
                        {"role": "user", "content": user_prompt},
                    ],
                )
                llm_payload = json.loads(completion.choices[0].message.content or "{}")
                if llm_payload.get("primary_assessment") and llm_payload.get("differentials"):
                    llm_used = True
            except Exception as exc:
                logger.warning("Groq hybrid clinical synthesis failed, using guarded fallback: %s", exc)

        # Merge LLM structured output with deterministic guardrails
        if llm_used:
            triage_level = str(llm_payload.get("triage_level", base_triage["triage_level"])).lower()
            if triage_level not in ("low", "moderate", "high"):
                triage_level = base_triage["triage_level"]
            # Safety rule: never downgrade a deterministic high-risk flag
            if base_triage["triage_level"] == "high":
                triage_level = "high"

            label_map = TRIAGE_LABELS_I18N.get(lang, TRIAGE_LABELS_I18N["en"])

            def _parse_confidence(raw_val: Any, default: float = 20.0) -> float:
                if isinstance(raw_val, (int, float)):
                    return round(min(100.0, max(0.0, float(raw_val))), 1)
                text = str(raw_val or "").strip().lower().rstrip("%")
                word_map = {
                    "ten": 10.0, "twenty": 20.0, "thirty": 30.0, "forty": 40.0,
                    "fifty": 50.0, "sixty": 60.0, "seventy": 70.0, "eighty": 80.0,
                    "ninety": 90.0, "high": 75.0, "moderate": 50.0, "low": 20.0,
                }
                if text in word_map:
                    return word_map[text]
                m = re.search(r"\d+(?:\.\d+)?", text)
                if m:
                    return round(min(100.0, max(0.0, float(m.group(0)))), 1)
                return default

            diffs = [
                {
                    "disease": str(d.get("disease", "Clinical Evaluation")),
                    "confidence": _parse_confidence(d.get("confidence", 20.0)),
                    "reasoning": str(d.get("reasoning", "")),
                }
                for d in (llm_payload.get("differentials") or [])[:5]
                if isinstance(d, dict) and d.get("disease")
            ]
            if not diffs:
                diffs = [{"disease": rf_sanitized["primary"], "confidence": 50.0, "reasoning": ""}]
            predicted_disease = str(llm_payload.get("primary_assessment") or diffs[0]["disease"])
            rec_specialist = map_taxonomy_to_specialization(
                str(llm_payload.get("recommended_specialist") or fallback_specialist)
            )

            precautions_list = [str(x) for x in (llm_payload.get("precautions") or []) if str(x).strip()][:6]
            medications_list = [str(x) for x in (llm_payload.get("medications") or []) if str(x).strip()][:6]
            diet_list = [str(x) for x in (llm_payload.get("diet") or []) if str(x).strip()][:6]
            raw_exercises = [str(x) for x in (llm_payload.get("exercises") or []) if str(x).strip()][:6]
            diet_noise = ("eat ", "consume ", "avoid sugary", "yogurt", "garlic", "turmeric", "stay hydrated")
            exercises_list = [e for e in raw_exercises if not any(tok in e.lower() for tok in diet_noise)]

            if not precautions_list:
                precautions_list = fallback_details.get("precautions") or [
                    "Monitor temperature and symptom progression",
                    "Rest and avoid strenuous activity until evaluated",
                ]
            if not medications_list:
                medications_list = fallback_details.get("medications") or [
                    "Consult a doctor or pharmacist before taking any OTC medication"
                ]
            if not diet_list:
                diet_list = fallback_details.get("diet") or [
                    "Maintain steady hydration with water or electrolyte fluids",
                    "Choose light, balanced, easily digestible meals",
                ]
            if not exercises_list:
                exercises_list = [
                    "Prioritize rest and adequate sleep while acute symptoms are active",
                    "Avoid intense exercise until acute symptoms subside",
                    "Resume light walking and gentle stretching gradually as energy returns",
                ]

            return {
                "success": True,
                "mode": "hybrid",
                "matched_symptoms": cleaned_symptoms,
                "predicted_disease": predicted_disease,
                "disease": predicted_disease,
                "description": str(llm_payload.get("description") or ""),
                "confidence_scores": diffs,
                "triage": {
                    "level": triage_level,
                    "label": label_map[triage_level],
                    "reasoning": str(llm_payload.get("triage_reasoning") or base_triage["triage_reasoning"]),
                    "red_flags": [str(x) for x in (llm_payload.get("red_flags") or [])[:5]],
                },
                "precautions": precautions_list,
                "medications": medications_list,
                "recommended_drugs": self._lookup_recommended_drugs(
                    condition_name=predicted_disease,
                    symptoms=cleaned_symptoms,
                    medication_hints=medications_list,
                    limit=5,
                ),
                "diet": diet_list,
                "workout": exercises_list,
                "recommended_specialist": rec_specialist,
                "specialist_reason": str(
                    llm_payload.get("specialist_reason")
                    or f"{rec_specialist} is best suited to evaluate these symptoms."
                ),
                "follow_up_recommended": len(cleaned_symptoms) < 3 and not follow_up_answers,
                "pipeline_sources": {
                    "groq_llm": True,
                    "random_forest_baseline": bool(rf_candidates),
                },
                "clinical_disclaimer": (
                    "This hybrid triage assessment is for educational decision-support only and does not "
                    "replace evaluation by a licensed physician."
                ),
            }

        # Fallback if Groq unavailable
        primary_name = rf_sanitized["primary"] if rf_sanitized["scores"] else "General Clinical Evaluation"
        diffs_fb = [
            {
                "disease": s["disease"],
                "confidence": s["confidence"],
                "reasoning": "Matched from clinical symptom profile (sparse extreme predictions filtered).",
            }
            for s in rf_sanitized["scores"][:4]
        ]
        return {
            "success": True,
            "mode": "hybrid_fallback",
            "matched_symptoms": cleaned_symptoms,
            "predicted_disease": primary_name,
            "disease": primary_name,
            "description": fallback_details.get(
                "description",
                "Educational symptom triage assessment. Consult a healthcare professional for confirmation.",
            ),
            "confidence_scores": diffs_fb,
            "triage": {
                "level": base_triage["triage_level"],
                "label": base_triage["triage_label"],
                "reasoning": base_triage["triage_reasoning"],
                "red_flags": [
                    "Difficulty breathing, chest pain, or confusion",
                    "Persistent high fever (>102°F / 38.9°C) or worsening symptoms",
                    "Inability to keep fluids down or severe weakness",
                ],
            },
            "precautions": fallback_details.get("precautions") or [
                "Monitor temperature and symptom progression",
                "Rest and avoid strenuous activity until evaluated",
                "Seek prompt medical care if red-flag symptoms develop",
            ],
            "medications": fallback_details.get("medications") or [
                "Consult a pharmacist or physician before taking OTC fever/pain relievers"
            ],
            "recommended_drugs": self._lookup_recommended_drugs(
                condition_name=primary_name,
                symptoms=cleaned_symptoms,
                medication_hints=fallback_details.get("medications") or [],
                limit=5,
            ),
            "diet": fallback_details.get("diet") or [
                "Stay hydrated with water, clear broths, or oral rehydration fluids",
                "Eat light, easily digestible meals",
            ],
            "workout": fallback_details.get("workout") or [
                "Prioritize rest during acute symptoms",
                "Resume gentle walking only once symptoms improve",
            ],
            "recommended_specialist": fallback_specialist,
            "specialist_reason": f"{fallback_specialist} is recommended based on your symptom profile.",
            "follow_up_recommended": len(cleaned_symptoms) < 3 and not follow_up_answers,
            "pipeline_sources": {
                "groq_llm": False,
                "random_forest_baseline": bool(rf_candidates),
            },
            "clinical_disclaimer": (
                "This triage assessment is for educational decision-support only and does not "
                "replace evaluation by a licensed physician."
            ),
        }


_triage_service: Optional[HybridDiseaseTriageService] = None


def get_hybrid_triage_service() -> HybridDiseaseTriageService:
    global _triage_service
    if _triage_service is None:
        _triage_service = HybridDiseaseTriageService()
    return _triage_service
