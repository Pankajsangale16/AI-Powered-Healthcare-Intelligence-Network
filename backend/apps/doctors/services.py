"""
AI-Powered & Explainable (XAI) Doctor Recommendation Service.
Reuses DiseaseService symptom vocabulary, SentenceTransformer semantic embeddings
(all-MiniLM-L6-v2), and TF-IDF cosine similarity.
Never invents fake doctor profiles, ratings, or reviews, and never assumes medical diagnoses.
"""

import csv
import io
import json
import logging
import math
import os
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from django.db.models import Prefetch
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from apps.core.services import ServiceRegistry
from .models import DoctorProfile, VerifiedReview
from .registry_client import geocode_location, haversine_km, map_taxonomy_to_specialization, sync_live_providers
from .report_parser import extract_clinical_observations, extract_text_from_uploaded_file
from .specializations import SPECIALIZATIONS, SPECIALIZATION_BY_NAME

logger = logging.getLogger(__name__)


class DoctorRecommenderService:
    def __init__(self):
        self._embedder = None
        self._embedder_attempted = False
        self._spec_texts: List[str] = []
        self._spec_embeddings: Optional[np.ndarray] = None
        self._tfidf: Optional[TfidfVectorizer] = None
        self._spec_tfidf_matrix = None
        self._build_specialization_index()

    def _get_disease_service(self):
        try:
            return ServiceRegistry.get_disease_service()
        except Exception as exc:
            logger.warning("DiseaseService unavailable: %s", exc)
            return None

    def _get_embedder(self):
        if self._embedder_attempted:
            return self._embedder
        self._embedder_attempted = True
        try:
            from sentence_transformers import SentenceTransformer
            try:
                self._embedder = SentenceTransformer(
                    "sentence-transformers/all-MiniLM-L6-v2",
                    local_files_only=True,
                )
            except Exception:
                self._embedder = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
            logger.info("DoctorRecommenderService loaded SentenceTransformer all-MiniLM-L6-v2")
        except Exception as exc:
            logger.warning("SentenceTransformer unavailable, using TF-IDF + clinical ontology fallback: %s", exc)
            self._embedder = None
        return self._embedder

    def _build_specialization_index(self):
        self._spec_texts = [
            " ".join([
                spec["name"],
                spec["description"],
                " ".join(spec["symptoms"]),
                " ".join(spec["report_terms"]),
                " ".join(spec["aliases"]),
            ])
            for spec in SPECIALIZATIONS
        ]
        self._tfidf = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
        self._spec_tfidf_matrix = self._tfidf.fit_transform(self._spec_texts)

    def _ensure_spec_embeddings(self):
        if self._spec_embeddings is not None:
            return self._spec_embeddings
        embedder = self._get_embedder()
        if embedder is not None:
            try:
                self._spec_embeddings = embedder.encode(self._spec_texts, normalize_embeddings=True)
            except Exception as exc:
                logger.warning("Failed to encode specialization embeddings: %s", exc)
                self._spec_embeddings = None
        return self._spec_embeddings

    def get_specialization_catalog(self) -> List[Dict[str, Any]]:
        return [
            {
                "name": spec["name"],
                "description": spec["description"],
                "common_symptoms": spec["symptoms"][:8],
                "common_report_markers": spec["report_terms"][:8],
            }
            for spec in SPECIALIZATIONS
        ]

    def normalize_symptoms(self, raw_symptoms: List[str]) -> Tuple[List[str], List[str]]:
        """
        Normalize symptoms using DiseaseService's 132-symptom vocabulary when possible,
        preserving unrecognized free-text symptoms so no patient input is dropped.
        """
        disease_svc = self._get_disease_service()
        normalized: List[str] = []
        unmapped_terms: List[str] = []

        for raw in raw_symptoms:
            cleaned = " ".join(str(raw or "").strip().lower().replace("_", " ").split())
            if not cleaned:
                continue
            matched = disease_svc.correct_spelling(cleaned) if disease_svc else None
            if matched:
                if matched not in normalized:
                    normalized.append(matched)
            else:
                if cleaned not in unmapped_terms:
                    unmapped_terms.append(cleaned)
        return normalized, unmapped_terms

    def analyze_report(self, file_obj=None, report_text: str = "") -> Dict[str, Any]:
        """Extract non-diagnostic clinical observations from an uploaded file or text."""
        extraction = {
            "filename": "",
            "file_type": "text" if report_text else "none",
            "extraction_method": "manual_text" if report_text else "none",
            "text": (report_text or "").strip(),
            "warnings": [],
        }
        if file_obj is not None:
            extraction = extract_text_from_uploaded_file(file_obj)
            if report_text and report_text.strip():
                extraction["text"] = f"{extraction.get('text', '')}\n{report_text.strip()}".strip()

        disease_svc = self._get_disease_service()
        known_symptoms = list(disease_svc.symptoms_list_processed.keys()) if disease_svc else []
        observations = extract_clinical_observations(extraction.get("text", ""), known_symptoms=known_symptoms)

        spec_analysis = self.identify_specializations(
            symptoms=observations["detected_symptoms"],
            symptom_notes="",
            report_text=extraction.get("text", ""),
        )

        return {
            "filename": extraction["filename"],
            "file_type": extraction["file_type"],
            "extraction_method": extraction["extraction_method"],
            "warnings": extraction["warnings"],
            "observations": observations,
            "suggested_specializations": spec_analysis["recommended_specializations"],
            "clinical_disclaimer": (
                "Extracted observations are for clinical decision-support and specialist triage only. "
                "They do not constitute a medical diagnosis."
            ),
        }

    def identify_specializations(
        self,
        symptoms: Optional[List[str]] = None,
        symptom_notes: str = "",
        report_text: str = "",
        preferred_specialization: str = "",
    ) -> Dict[str, Any]:
        """
        Identify the most relevant medical specializations using:
        1. DiseaseService symptom normalization & ontology matching
        2. Report clinical marker matching
        3. Semantic embedding cosine similarity (all-MiniLM-L6-v2)
        4. TF-IDF n-gram cosine similarity
        """
        raw_symptoms = list(symptoms or [])
        normalized_symptoms, free_symptoms = self.normalize_symptoms(raw_symptoms)

        combined_query_parts = [
            " ".join(normalized_symptoms),
            " ".join(free_symptoms),
            (symptom_notes or "").strip(),
            (report_text or "").strip()[:2500],
        ]
        query_text = " ".join(p for p in combined_query_parts if p).strip()

        if not query_text and not preferred_specialization:
            return {
                "normalized_symptoms": [],
                "additional_terms": [],
                "has_clinical_context": False,
                "recommended_specializations": [
                    {
                        "specialization": "General Medicine",
                        "confidence": 100.0,
                        "matched_symptoms": [],
                        "matched_report_terms": [],
                        "semantic_similarity": 0.0,
                        "reason": "Default primary-care starting point when no symptoms or report details were supplied.",
                    }
                ],
            }

        if not query_text and preferred_specialization:
            norm_pref = map_taxonomy_to_specialization(preferred_specialization)
            return {
                "normalized_symptoms": [],
                "additional_terms": [],
                "has_clinical_context": False,
                "recommended_specializations": [
                    {
                        "specialization": norm_pref,
                        "confidence": 100.0,
                        "matched_symptoms": [],
                        "matched_report_terms": [],
                        "semantic_similarity": 1.0,
                        "reason": f"Matched directly to your selected specialization preference ({norm_pref}).",
                    }
                ],
            }

        query_lower = query_text.lower()
        all_patient_symptoms = set(normalized_symptoms) | set(free_symptoms)

        # TF-IDF similarity
        tfidf_scores = np.zeros(len(SPECIALIZATIONS))
        if self._tfidf is not None and self._spec_tfidf_matrix is not None:
            q_vec = self._tfidf.transform([query_text])
            tfidf_scores = cosine_similarity(q_vec, self._spec_tfidf_matrix).flatten()

        # Semantic embedding similarity
        sem_scores = np.zeros(len(SPECIALIZATIONS))
        spec_embs = self._ensure_spec_embeddings()
        embedder = self._get_embedder()
        if spec_embs is not None and embedder is not None:
            try:
                q_emb = embedder.encode([query_text], normalize_embeddings=True)
                sem_scores = np.dot(spec_embs, q_emb[0])
            except Exception as exc:
                logger.warning("Query embedding failed: %s", exc)

        # Optional Groq LLM specialty extraction boost only when no standardized symptoms matched
        llm_specialty = (
            None
            if normalized_symptoms or preferred_specialization
            else self._extract_specialty_via_groq(query_text)
        )

        ranked_specs: List[Dict[str, Any]] = []
        for idx, spec in enumerate(SPECIALIZATIONS):
            spec_symptoms = set(spec["symptoms"])
            matched_syms = sorted(
                s for s in all_patient_symptoms
                if s in spec_symptoms or any(s in sp or sp in s for sp in spec_symptoms if len(s) >= 4)
            )
            matched_report = [
                term for term in spec["report_terms"]
                if term in query_lower
            ][:6]

            ontology_score = min(1.0, len(matched_syms) * 0.28 + len(matched_report) * 0.22)
            sem_val = float(max(0.0, sem_scores[idx]))
            tfidf_val = float(max(0.0, tfidf_scores[idx]))

            if spec_embs is not None:
                combined = 0.48 * ontology_score + 0.34 * min(1.0, sem_val * 1.4) + 0.18 * min(1.0, tfidf_val * 2.0)
            else:
                combined = 0.60 * ontology_score + 0.40 * min(1.0, tfidf_val * 2.2)

            llm_boosted = bool(llm_specialty and spec["name"].lower() == llm_specialty.lower())
            if llm_boosted:
                combined = min(1.0, combined + 0.22)

            if preferred_specialization and spec["name"].lower() == map_taxonomy_to_specialization(preferred_specialization).lower():
                combined = min(1.0, combined + 0.18)

            reason_parts = []
            if matched_syms:
                reason_parts.append(f"symptom alignment ({', '.join(matched_syms[:4])})")
            if matched_report:
                reason_parts.append(f"report indicators ({', '.join(matched_report[:4])})")
            if llm_boosted:
                reason_parts.append("clinical LLM specialty triage")
            if sem_val > 0.22 or tfidf_val > 0.08:
                reason_parts.append("semantic clinical profile similarity")
            if not reason_parts:
                reason_parts.append("broad primary/general evaluation relevance")

            ranked_specs.append({
                "specialization": spec["name"],
                "raw_score": combined,
                "matched_symptoms": matched_syms,
                "matched_report_terms": matched_report,
                "semantic_similarity": round(sem_val, 3),
                "reason": f"Suggested based on {' and '.join(reason_parts)}.",
            })

        ranked_specs.sort(key=lambda x: x["raw_score"], reverse=True)
        top_raw = ranked_specs[0]["raw_score"] if ranked_specs else 1.0
        denom = top_raw if top_raw > 0 else 1.0

        results: List[Dict[str, Any]] = []
        for item in ranked_specs[:4]:
            conf = round(min(98.0, max(15.0, (item["raw_score"] / denom) * 92.0)), 1)
            if item["raw_score"] <= 0.02 and item["specialization"] != "General Medicine":
                continue
            results.append({
                "specialization": item["specialization"],
                "confidence": conf,
                "matched_symptoms": item["matched_symptoms"],
                "matched_report_terms": item["matched_report_terms"],
                "semantic_similarity": item["semantic_similarity"],
                "reason": item["reason"],
            })

        if not results:
            results.append({
                "specialization": "General Medicine",
                "confidence": 75.0,
                "matched_symptoms": normalized_symptoms[:4],
                "matched_report_terms": [],
                "semantic_similarity": 0.0,
                "reason": "Recommended for initial comprehensive clinical evaluation of the described symptoms.",
            })

        return {
            "normalized_symptoms": normalized_symptoms,
            "additional_terms": free_symptoms,
            "has_clinical_context": True,
            "recommended_specializations": results,
        }

    def _extract_specialty_via_groq(self, query_text: str) -> Optional[str]:
        """
        Optional fast Groq LLM helper to map free-text symptoms/report terms to a
        canonical medical specialization (without diagnosing). Falls back cleanly if unavailable.
        """
        api_key = (os.environ.get("GROQ_API_KEY") or "").strip()
        if not api_key or len(query_text.strip()) < 3:
            return None
        try:
            from groq import Groq
            client = Groq(api_key=api_key, timeout=4.5)
            valid_names = ", ".join(s["name"] for s in SPECIALIZATIONS)
            completion = client.chat.completions.create(
                model="openai/gpt-oss-20b",
                temperature=0.0,
                max_tokens=40,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "Return ONLY the single best matching medical specialization name from this exact list "
                            f"(no diagnosis, no explanation): {valid_names}."
                        ),
                    },
                    {"role": "user", "content": query_text[:600]},
                ],
            )
            raw_choice = (completion.choices[0].message.content or "").strip()
            mapped = map_taxonomy_to_specialization(raw_choice)
            if mapped.lower() in SPECIALIZATION_BY_NAME:
                return SPECIALIZATION_BY_NAME[mapped.lower()]["name"]
        except Exception as exc:
            logger.debug("Groq specialty extraction skipped/failed: %s", exc)
        return None

    def _compute_doctor_profile_similarity(self, query_text: str, doctors: List[DoctorProfile]) -> List[float]:
        """Compute semantic + TF-IDF similarity between patient clinical query and doctor profiles."""
        if not query_text.strip() or not doctors:
            return [0.5 for _ in doctors]

        doc_texts = [
            " ".join([
                d.specialization or "",
                " ".join(d.sub_specialties or []),
                d.bio or "",
                d.clinic_name or "",
            ]).strip()
            for d in doctors
        ]

        # TF-IDF similarity
        tfidf_sims = np.zeros(len(doctors))
        try:
            vec = TfidfVectorizer(stop_words="english")
            mat = vec.fit_transform([query_text] + doc_texts)
            tfidf_sims = cosine_similarity(mat[0:1], mat[1:]).flatten()
        except Exception:
            pass

        # Semantic embedding similarity
        sem_sims = np.zeros(len(doctors))
        embedder = self._get_embedder()
        if embedder is not None:
            try:
                embs = embedder.encode([query_text] + doc_texts, normalize_embeddings=True)
                sem_sims = np.dot(embs[1:], embs[0])
            except Exception:
                pass

        scores: List[float] = []
        for i in range(len(doctors)):
            sem = float(max(0.0, sem_sims[i]))
            tf = float(max(0.0, tfidf_sims[i]))
            combined = min(1.0, 0.7 * min(1.0, sem * 1.45) + 0.3 * min(1.0, tf * 2.2)) if embedder else min(1.0, tf * 2.2)
            scores.append(combined)
        return scores

    def _evaluate_doctor_xai(
        self,
        doctor: DoctorProfile,
        profile_sim: float,
        spec_analysis: Dict[str, Any],
        preferred_specialization: str,
        max_fee: Optional[float],
        patient_location: str,
        patient_coords: Optional[Tuple[float, float]],
        preferred_distance_km: float,
        query_text: str,
    ) -> Dict[str, Any]:
        """
        Compute transparent multi-factor XAI score & explanation for a single DoctorProfile.
        Handles missing fee, missing coordinates, and 0 verified reviews cleanly by
        re-normalizing weights over available signals rather than inventing fake data.
        """
        rec_specs = spec_analysis["recommended_specializations"]
        spec_conf_map = {item["specialization"].lower(): item for item in rec_specs}
        doc_spec_norm = map_taxonomy_to_specialization(doctor.specialization).lower()
        doc_spec_display = doctor.specialization or "General Medicine"

        # 1. Specialization & Clinical Fit (0..100)
        matched_spec_entry = spec_conf_map.get(doc_spec_norm)
        if not matched_spec_entry:
            # Partial check in sub_specialties
            for sub in (doctor.sub_specialties or []):
                sub_norm = map_taxonomy_to_specialization(str(sub)).lower()
                if sub_norm in spec_conf_map:
                    matched_spec_entry = spec_conf_map[sub_norm]
                    break

        spec_base = (matched_spec_entry["confidence"] / 100.0) if matched_spec_entry else 0.22
        if not matched_spec_entry and doc_spec_norm == "general medicine":
            spec_base = max(spec_base, 0.55)

        pref_norm = map_taxonomy_to_specialization(preferred_specialization).lower() if preferred_specialization else ""
        pref_matched = bool(pref_norm and (pref_norm == doc_spec_norm or pref_norm in doc_spec_display.lower()))
        if pref_matched:
            spec_base = max(spec_base, 0.88)

        spec_score = round(min(100.0, (0.72 * spec_base + 0.28 * profile_sim) * 100.0), 1)

        if matched_spec_entry:
            sy_txt = ", ".join(matched_spec_entry["matched_symptoms"][:3])
            rp_txt = ", ".join(matched_spec_entry["matched_report_terms"][:3])
            detail_bits = []
            if sy_txt:
                detail_bits.append(f"symptoms ({sy_txt})")
            if rp_txt:
                detail_bits.append(f"report indicators ({rp_txt})")
            spec_reason = (
                f"{doc_spec_display} aligns strongly with your "
                + (" and ".join(detail_bits) if detail_bits else "clinical profile")
                + f" ({matched_spec_entry['confidence']:.0f}% specialization relevance)."
            )
        elif pref_matched:
            spec_reason = f"Matches your preferred specialization ({preferred_specialization})."
        elif doc_spec_norm == "general medicine":
            spec_reason = "General Medicine provides comprehensive primary evaluation and specialist referral triage."
        else:
            spec_reason = f"Listed under {doc_spec_display}; lower direct overlap with the AI-prioritized specializations."

        # 2. Consultation Fee Fit (0..100, optional if unavailable)
        fee_val = float(doctor.consultation_fee) if doctor.consultation_fee is not None else None
        fee_available = fee_val is not None and max_fee is not None and max_fee > 0
        if fee_val is not None and max_fee is not None and max_fee > 0:
            if fee_val <= max_fee:
                # Favor comfortably within budget without zeroing out
                ratio = fee_val / max_fee
                fee_score = round(100.0 - ratio * 18.0, 1)
                fee_status = "within_budget"
                fee_reason = f"Consultation fee ({doctor.fee_currency} {fee_val:.0f}) is within your budget of {doctor.fee_currency} {max_fee:.0f}."
            elif fee_val <= max_fee * 1.35:
                over_ratio = (fee_val - max_fee) / (max_fee * 0.35)
                fee_score = round(78.0 - over_ratio * 38.0, 1)
                fee_status = "slightly_above_budget"
                fee_reason = f"Consultation fee ({doctor.fee_currency} {fee_val:.0f}) is slightly above your {doctor.fee_currency} {max_fee:.0f} budget."
            else:
                fee_score = 18.0
                fee_status = "above_budget"
                fee_reason = f"Consultation fee ({doctor.fee_currency} {fee_val:.0f}) exceeds your {doctor.fee_currency} {max_fee:.0f} budget."
        elif fee_val is not None:
            fee_score = 80.0
            fee_status = "listed_no_budget"
            fee_available = False
            fee_reason = f"Consultation fee is {doctor.fee_currency} {fee_val:.0f} (no maximum budget set)."
        else:
            fee_score = None
            fee_status = "not_listed"
            fee_reason = "Consultation fee is not published by this provider registry; confirm directly with the clinic."

        # 3. Geographical Location Fit (0..100, optional if no patient location)
        distance_km: Optional[float] = None
        location_available = False
        if patient_coords and doctor.latitude is not None and doctor.longitude is not None:
            location_available = True
            distance_km = haversine_km(patient_coords[0], patient_coords[1], doctor.latitude, doctor.longitude)
            if distance_km <= preferred_distance_km:
                loc_score = round(100.0 - (distance_km / max(preferred_distance_km, 1.0)) * 18.0, 1)
                loc_status = "within_distance"
                loc_reason = f"Located {distance_km:.1f} km away, within your {preferred_distance_km:.0f} km preferred radius."
            elif distance_km <= preferred_distance_km * 2.0:
                loc_score = round(75.0 - ((distance_km - preferred_distance_km) / max(preferred_distance_km, 1.0)) * 35.0, 1)
                loc_status = "moderate_distance"
                loc_reason = f"Located {distance_km:.1f} km away (beyond {preferred_distance_km:.0f} km preference, still regionally accessible)."
            else:
                loc_score = max(12.0, round(40.0 - min(28.0, (distance_km - preferred_distance_km * 2.0) / 10.0), 1))
                loc_status = "far"
                loc_reason = f"Located {distance_km:.1f} km away, outside your {preferred_distance_km:.0f} km preferred radius."
        elif patient_location:
            location_available = True
            ploc = patient_location.lower()
            doc_city = (doctor.city or "").lower()
            doc_state = (doctor.state or "").lower()
            doc_country = (doctor.country or "").lower()
            if doc_city and (doc_city in ploc or ploc in doc_city):
                loc_score = 90.0
                loc_status = "city_match"
                loc_reason = f"Practices in {doctor.city}, matching your requested location."
            elif doc_state and (doc_state in ploc or ploc in doc_state):
                loc_score = 68.0
                loc_status = "state_match"
                loc_reason = f"Located in {doctor.city or doctor.state}, within your state/region."
            elif doc_country and doc_country in ploc:
                loc_score = 45.0
                loc_status = "country_match"
                loc_reason = f"Located in {doctor.city or doctor.country}; exact distance could not be computed without coordinates."
            else:
                loc_score = 20.0
                loc_status = "location_mismatch"
                loc_reason = f"Listed in {doctor.city or doctor.country or 'another area'}, which does not directly match '{patient_location}'."
        else:
            loc_score = None
            loc_status = "not_specified"
            loc_reason = "No patient location preference provided."

        # 4. Verified Patient Reviews & Google Places Ratings
        # Popularity-weighted formula: Score = (Rating * 0.7) + (min(ReviewCount, 100) / 100 * 0.3)
        verified_reviews = [r for r in doctor.reviews.all() if r.verification_status == "verified"]
        local_count = len(verified_reviews)
        local_avg = (sum(r.rating for r in verified_reviews) / local_count) if local_count > 0 else None

        ext_rating = float(doctor.external_rating) if doctor.external_rating is not None else None
        ext_count = int(doctor.external_review_count or 0) if doctor.external_review_count is not None else 0

        if local_count > 0 and ext_rating is not None and ext_count > 0:
            total_reviews = local_count + ext_count
            effective_rating = round((local_avg * local_count + ext_rating * ext_count) / total_reviews, 2)
            rating_source_label = f"{local_count} clinic-verified & {ext_count} Google Places reviews"
        elif local_count > 0:
            total_reviews = local_count
            effective_rating = round(local_avg, 2)
            rating_source_label = f"{local_count} verified patient review{'s' if local_count != 1 else ''}"
        elif ext_rating is not None:
            total_reviews = ext_count
            effective_rating = round(ext_rating, 2)
            rating_source_label = (
                f"{ext_count} Google Places review{'s' if ext_count != 1 else ''}"
                if ext_count > 0
                else "Google Places rating"
            )
        else:
            total_reviews = 0
            effective_rating = None
            rating_source_label = ""

        if effective_rating is not None:
            # Exact user-specified weighted score (max = 5.0 * 0.7 + 1.0 * 0.3 = 3.8)
            popularity_weighted_score = round(
                (effective_rating * 0.7) + ((min(total_reviews, 100) / 100.0) * 0.3),
                3,
            )
            review_score = round(min(100.0, (popularity_weighted_score / 3.8) * 100.0), 1)
            highlights = [
                {
                    "reviewer_name": r.reviewer_name,
                    "rating": r.rating,
                    "review_text": r.review_text[:220],
                    "verification_reference": r.verification_reference,
                    "created_at": r.created_at.isoformat(),
                }
                for r in verified_reviews[:3]
            ]
            review_reason = (
                f"Rated {effective_rating:.1f}/5.0 across {rating_source_label} "
                f"(weighted score {popularity_weighted_score:.2f}/3.80)."
            )
        else:
            popularity_weighted_score = None
            review_score = None
            highlights = []
            review_reason = "No verified patient reviews or directory ratings recorded yet."

        # Dynamic Weight Re-normalization (never penalize missing registry attributes)
        raw_weights = {"specialization": 0.45}
        if fee_score is not None:
            raw_weights["fee"] = 0.20
        if loc_score is not None:
            raw_weights["location"] = 0.20
        if review_score is not None:
            raw_weights["reviews"] = 0.15

        weight_sum = sum(raw_weights.values())
        norm_weights = {k: round(v / weight_sum, 3) for k, v in raw_weights.items()}

        total_score = norm_weights["specialization"] * spec_score
        if "fee" in norm_weights and fee_score is not None:
            total_score += norm_weights["fee"] * fee_score
        if "location" in norm_weights and loc_score is not None:
            total_score += norm_weights["location"] * loc_score
        if "reviews" in norm_weights and review_score is not None:
            total_score += norm_weights["reviews"] * review_score

        missing_notes: List[str] = []
        if fee_score is None:
            missing_notes.append(fee_reason)
        if loc_score is None:
            missing_notes.append(loc_reason)
        if review_score is None:
            missing_notes.append(review_reason)

        summary_bits = [spec_reason]
        if fee_score is not None and fee_status == "within_budget":
            summary_bits.append("fits your consultation budget")
        if loc_score is not None and distance_km is not None and distance_km <= preferred_distance_km:
            summary_bits.append(f"is {distance_km:.1f} km away")
        if effective_rating is not None:
            summary_bits.append(f"holds {effective_rating:.1f}/5 ({rating_source_label})")

        return {
            "id": doctor.id,
            "name": doctor.name,
            "credential": doctor.credential,
            "specialization": doc_spec_display,
            "sub_specialties": doctor.sub_specialties or [],
            "clinic_name": doctor.clinic_name,
            "address": doctor.address,
            "city": doctor.city,
            "state": doctor.state,
            "country": doctor.country,
            "postal_code": doctor.postal_code,
            "phone": doctor.phone,
            "latitude": doctor.latitude,
            "longitude": doctor.longitude,
            "distance_km": distance_km,
            "consultation_fee": fee_val,
            "fee_currency": doctor.fee_currency,
            "years_experience": doctor.years_experience,
            "languages": doctor.languages or [],
            "bio": doctor.bio,
            "external_source": doctor.external_source,
            "npi_number": doctor.npi_number,
            "place_url": doctor.place_url,
            "is_verified_provider": doctor.is_verified_provider,
            "verified_rating": effective_rating,
            "verified_review_count": total_reviews,
            "local_verified_review_count": local_count,
            "external_rating": ext_rating,
            "external_review_count": doctor.external_review_count,
            "popularity_weighted_score": popularity_weighted_score,
            "verified_reviews_preview": highlights,
            "recommendation_score": round(total_score, 1),
            "score_breakdown": {
                "specialization_score": spec_score,
                "fee_score": fee_score,
                "location_score": loc_score,
                "review_score": review_score,
                "active_weights": norm_weights,
            },
            "xai_explanation": {
                "summary": f"{doctor.name} ({doc_spec_display}): " + "; ".join(summary_bits) + ".",
                "specialization_match": spec_reason,
                "fee_match": fee_reason,
                "fee_status": fee_status,
                "location_match": loc_reason,
                "location_status": loc_status,
                "review_evaluation": review_reason,
                "missing_data_notes": missing_notes,
            },
        }

    def recommend(
        self,
        symptoms: Optional[List[str]] = None,
        symptom_notes: str = "",
        report_text: str = "",
        report_file=None,
        preferred_specialization: str = "",
        max_fee: Optional[float] = None,
        location: str = "",
        latitude: Optional[float] = None,
        longitude: Optional[float] = None,
        preferred_distance_km: float = 25.0,
        min_verified_rating: Optional[float] = None,
        auto_sync_registry: bool = False,
        top_k: int = 10,
        language: str = "en",
    ) -> Dict[str, Any]:
        """Main AI + XAI doctor recommendation pipeline."""
        report_analysis = None
        combined_report_text = (report_text or "").strip()
        all_symptoms = list(symptoms or [])

        if report_file is not None:
            report_analysis = self.analyze_report(file_obj=report_file, report_text=combined_report_text)
            obs = report_analysis["observations"]
            if obs.get("text_preview") and not combined_report_text:
                combined_report_text = obs["text_preview"]
            for sym in obs.get("detected_symptoms", []):
                if sym not in all_symptoms:
                    all_symptoms.append(sym)
        elif combined_report_text:
            report_analysis = self.analyze_report(report_text=combined_report_text)
            for sym in report_analysis["observations"].get("detected_symptoms", []):
                if sym not in all_symptoms:
                    all_symptoms.append(sym)

        spec_analysis = self.identify_specializations(
            symptoms=all_symptoms,
            symptom_notes=symptom_notes,
            report_text=combined_report_text,
            preferred_specialization=preferred_specialization,
        )

        # Geocode location if provided without explicit coordinates
        geocoded = None
        patient_coords: Optional[Tuple[float, float]] = None
        if latitude is not None and longitude is not None:
            patient_coords = (float(latitude), float(longitude))
        elif location and location.strip():
            geocoded = geocode_location(location.strip())
            if geocoded:
                patient_coords = (geocoded["latitude"], geocoded["longitude"])

        sync_summary = None
        if auto_sync_registry and (location.strip() or patient_coords is not None):
            top_spec = (
                preferred_specialization.strip()
                or spec_analysis["recommended_specializations"][0]["specialization"]
            )
            sync_summary = sync_live_providers(
                location=location.strip(),
                specialization=top_spec,
                latitude=patient_coords[0] if patient_coords else None,
                longitude=patient_coords[1] if patient_coords else None,
                radius_km=preferred_distance_km,
                source="auto",
                limit=15,
            )

        doctors_qs = DoctorProfile.objects.prefetch_related(
            Prefetch(
                "reviews",
                queryset=VerifiedReview.objects.filter(verification_status="verified").order_by("-created_at"),
            )
        ).all()
        doctors = list(doctors_qs)

        query_text = " ".join(
            p for p in [
                " ".join(spec_analysis["normalized_symptoms"]),
                " ".join(spec_analysis["additional_terms"]),
                symptom_notes,
                combined_report_text[:1500],
                preferred_specialization,
            ]
            if p
        ).strip()

        profile_sims = self._compute_doctor_profile_similarity(query_text, doctors)

        scored_doctors: List[Dict[str, Any]] = []
        for idx, doc in enumerate(doctors):
            entry = self._evaluate_doctor_xai(
                doctor=doc,
                profile_sim=profile_sims[idx],
                spec_analysis=spec_analysis,
                preferred_specialization=preferred_specialization,
                max_fee=max_fee,
                patient_location=location.strip(),
                patient_coords=patient_coords,
                preferred_distance_km=preferred_distance_km,
                query_text=query_text,
            )
            if min_verified_rating is not None:
                if entry["verified_rating"] is None or entry["verified_rating"] < min_verified_rating:
                    continue
            scored_doctors.append(entry)

        scored_doctors.sort(key=lambda d: d["recommendation_score"], reverse=True)

        missing_inputs: List[str] = []
        if not all_symptoms and not symptom_notes.strip() and not combined_report_text:
            missing_inputs.append("No symptoms or medical report were provided; ranking relies on preferences.")
        if max_fee is None:
            missing_inputs.append("No consultation fee budget specified.")
        if not location.strip() and patient_coords is None:
            missing_inputs.append("No geographical location provided.")

        disclaimers = {
            "en": (
                "Recommendations support clinical navigation and decision-making only. "
                "They do not constitute a medical diagnosis or replace professional medical judgment."
            ),
            "hi": (
                "ये अनुशंसाएँ केवल सही डॉक्टर चुनने में सहायता के लिए हैं। "
                "यह चिकित्सा निदान नहीं है और डॉक्टर के परामर्श का स्थान नहीं लेतीं।"
            ),
            "mr": (
                "या शिफारसी केवळ योग्य डॉक्टर निवडण्यास मदत करण्यासाठी आहेत. "
                "हे वैद्यकीय निदान नाही आणि डॉक्टरांच्या सल्ल्याचा पर्याय नाही."
            ),
        }
        top_recommendations = scored_doctors[:top_k]
        spec_insights = spec_analysis["recommended_specializations"]
        if language in ("hi", "mr") and (top_recommendations or spec_insights):
            top_recommendations, spec_insights = self._localize_recommendations_xai(
                top_recommendations, spec_insights, language
            )

        return {
            "success": True,
            "language": language,
            "total_profiles_evaluated": len(doctors),
            "returned_count": len(top_recommendations),
            "patient_context": {
                "normalized_symptoms": spec_analysis["normalized_symptoms"],
                "additional_terms": spec_analysis["additional_terms"],
                "preferred_specialization": preferred_specialization or None,
                "max_fee": max_fee,
                "location": location.strip() or None,
                "geocoded_location": geocoded,
                "preferred_distance_km": preferred_distance_km,
                "missing_inputs": missing_inputs,
            },
            "specialization_insights": spec_insights,
            "report_analysis": report_analysis,
            "registry_sync": sync_summary,
            "recommendations": top_recommendations,
            "clinical_disclaimer": disclaimers.get(language, disclaimers["en"]),
        }

    def _localize_recommendations_xai(
        self,
        doctors_list: List[Dict[str, Any]],
        spec_insights: List[Dict[str, Any]],
        language: str,
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """Translate patient-facing XAI explanations into Hindi or Marathi while keeping names & metrics intact."""
        api_key = (os.environ.get("GROQ_API_KEY") or "").strip()
        if not api_key:
            return doctors_list, spec_insights
        lang_label = "Hindi (हिन्दी)" if language == "hi" else "Marathi (मराठी)"
        try:
            from groq import Groq
            client = Groq(api_key=api_key, timeout=10.0)
            payload_in = {
                "spec_reasons": [s.get("reason", "") for s in spec_insights],
                "doctor_xai": [
                    {
                        "summary": d["xai_explanation"]["summary"],
                        "specialization_match": d["xai_explanation"]["specialization_match"],
                        "fee_match": d["xai_explanation"]["fee_match"],
                        "location_match": d["xai_explanation"]["location_match"],
                        "review_evaluation": d["xai_explanation"]["review_evaluation"],
                    }
                    for d in doctors_list[:8]
                ],
            }
            for model_name in (os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b"), "openai/gpt-oss-20b", "qwen/qwen3.8-27b"):
                try:
                    resp = client.chat.completions.create(
                        model=model_name,
                        temperature=0.1,
                        max_tokens=2200,
                        response_format={"type": "json_object"},
                        messages=[
                            {
                                "role": "system",
                                "content": f"Translate all string values into natural, clear {lang_label}. Keep JSON structure and keys strictly identical.",
                            },
                            {"role": "user", "content": json.dumps(payload_in)},
                        ],
                    )
                    tr = json.loads(resp.choices[0].message.content or "{}")
                    tr_specs = tr.get("spec_reasons") or []
                    tr_docs = tr.get("doctor_xai") or []
                    new_specs = [
                        {**s, "reason": str(tr_specs[i]) if i < len(tr_specs) and tr_specs[i] else s["reason"]}
                        for i, s in enumerate(spec_insights)
                    ]
                    new_docs = []
                    for i, d in enumerate(doctors_list):
                        if i < len(tr_docs) and isinstance(tr_docs[i], dict):
                            x = tr_docs[i]
                            new_docs.append({
                                **d,
                                "xai_explanation": {
                                    **d["xai_explanation"],
                                    "summary": str(x.get("summary") or d["xai_explanation"]["summary"]),
                                    "specialization_match": str(x.get("specialization_match") or d["xai_explanation"]["specialization_match"]),
                                    "fee_match": str(x.get("fee_match") or d["xai_explanation"]["fee_match"]),
                                    "location_match": str(x.get("location_match") or d["xai_explanation"]["location_match"]),
                                    "review_evaluation": str(x.get("review_evaluation") or d["xai_explanation"]["review_evaluation"]),
                                },
                            })
                        else:
                            new_docs.append(d)
                    return new_docs, new_specs
                except Exception as exc:
                    if "429" in str(exc) or "rate_limit" in str(exc).lower():
                        continue
                    raise
        except Exception as exc:
            logger.warning("Failed to localize doctor XAI to %s: %s", language, exc)
        return doctors_list, spec_insights

    def import_doctors_from_file(self, file_obj) -> Dict[str, Any]:
        """
        Import real verified doctor profiles (and optional verified reviews) from CSV or JSON.
        Never fabricates missing ratings or reviews.
        """
        filename = getattr(file_obj, "name", "doctors.json") or "doctors.json"
        ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "json"
        raw_bytes = file_obj.read()
        decoded = raw_bytes.decode("utf-8-sig", errors="replace").strip()

        rows: List[Dict[str, Any]] = []
        if ext == "json":
            data = json.loads(decoded)
            if isinstance(data, dict) and "doctors" in data:
                rows = data["doctors"]
            elif isinstance(data, list):
                rows = data
            else:
                raise ValueError("JSON must be a list of doctor objects or {'doctors': [...]}.")
        elif ext == "csv":
            reader = csv.DictReader(io.StringIO(decoded))
            rows = [dict(r) for r in reader]
        else:
            raise ValueError("Unsupported file format. Please upload a .csv or .json file.")

        imported_doctors = 0
        imported_reviews = 0
        errors: List[str] = []

        for idx, row in enumerate(rows, start=1):
            name = str(row.get("name", "")).strip()
            spec = str(row.get("specialization", "")).strip()
            if not name or not spec:
                errors.append(f"Row {idx}: skipped because 'name' and 'specialization' are required.")
                continue

            fee_val = None
            raw_fee = row.get("consultation_fee")
            if raw_fee is not None and str(raw_fee).strip() != "":
                try:
                    fee_val = Decimal(str(raw_fee).strip())
                except (InvalidOperation, ValueError):
                    fee_val = None

            lat_val = None
            lon_val = None
            try:
                if row.get("latitude") not in (None, ""):
                    lat_val = float(row["latitude"])
                if row.get("longitude") not in (None, ""):
                    lon_val = float(row["longitude"])
            except (TypeError, ValueError):
                lat_val, lon_val = None, None

            years_exp = None
            if row.get("years_experience") not in (None, ""):
                try:
                    years_exp = int(row["years_experience"])
                except (TypeError, ValueError):
                    years_exp = None

            sub_specs = row.get("sub_specialties") or []
            if isinstance(sub_specs, str):
                sub_specs = [s.strip() for s in sub_specs.split("|") if s.strip()]

            langs = row.get("languages") or []
            if isinstance(langs, str):
                langs = [l.strip() for l in langs.split("|") if l.strip()]

            ext_id = str(row.get("external_id") or row.get("npi_number") or "").strip()
            defaults = {
                "npi_number": str(row.get("npi_number", "")).strip(),
                "credential": str(row.get("credential", "")).strip(),
                "specialization": map_taxonomy_to_specialization(spec),
                "sub_specialties": sub_specs,
                "taxonomy_code": str(row.get("taxonomy_code", "")).strip(),
                "clinic_name": str(row.get("clinic_name", "")).strip(),
                "address": str(row.get("address", "")).strip(),
                "city": str(row.get("city", "")).strip(),
                "state": str(row.get("state", "")).strip(),
                "country": str(row.get("country", "")).strip(),
                "postal_code": str(row.get("postal_code", "")).strip(),
                "latitude": lat_val,
                "longitude": lon_val,
                "phone": str(row.get("phone", "")).strip(),
                "consultation_fee": fee_val,
                "fee_currency": str(row.get("fee_currency") or "USD").strip()[:8],
                "years_experience": years_exp,
                "languages": langs,
                "bio": str(row.get("bio", "")).strip(),
                "is_verified_provider": True,
            }

            if ext_id:
                doc, _ = DoctorProfile.objects.update_or_create(
                    external_source="imported_dataset",
                    external_id=ext_id,
                    defaults={**defaults, "name": name},
                )
            else:
                doc, _ = DoctorProfile.objects.update_or_create(
                    name=name,
                    specialization=defaults["specialization"],
                    city=defaults["city"],
                    defaults={**defaults, "external_source": "imported_dataset", "external_id": ""},
                )
            imported_doctors += 1

            # Optional verified reviews attached in JSON import
            raw_reviews = row.get("verified_reviews") or []
            if isinstance(raw_reviews, list):
                for rev in raw_reviews:
                    if not isinstance(rev, dict):
                        continue
                    r_text = str(rev.get("review_text", "")).strip()
                    r_name = str(rev.get("reviewer_name", "")).strip()
                    try:
                        r_rating = int(rev.get("rating", 0))
                    except (TypeError, ValueError):
                        r_rating = 0
                    ref = str(rev.get("verification_reference", "")).strip()
                    if r_text and r_name and 1 <= r_rating <= 5 and ref:
                        VerifiedReview.objects.create(
                            doctor=doc,
                            reviewer_name=r_name,
                            rating=r_rating,
                            review_text=r_text,
                            visit_verified=True,
                            verification_reference=ref,
                            verification_status="verified",
                        )
                        imported_reviews += 1

        return {
            "imported_doctors": imported_doctors,
            "imported_reviews": imported_reviews,
            "errors": errors,
        }


_doctor_service_instance: Optional[DoctorRecommenderService] = None


def get_doctor_service() -> DoctorRecommenderService:
    global _doctor_service_instance
    if _doctor_service_instance is None:
        _doctor_service_instance = DoctorRecommenderService()
    return _doctor_service_instance
