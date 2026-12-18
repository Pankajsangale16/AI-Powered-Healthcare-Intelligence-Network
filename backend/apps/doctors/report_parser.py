"""
Medical report text extraction & clinical observation parser.
Supports TXT, CSV, JSON, PDF (via pypdf), and medical report images (via RapidOCR).
Strictly extracts observed findings/terms for specialist matching—never assumes diagnoses.
"""

import csv
import io
import json
import logging
import re
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

_ocr_engine = None


def _get_ocr_engine():
    global _ocr_engine
    if _ocr_engine is None:
        from rapidocr_onnxruntime import RapidOCR
        _ocr_engine = RapidOCR()
    return _ocr_engine


# Common clinical biomarker / lab / diagnostic phrases (non-diagnostic extraction)
CLINICAL_OBSERVATION_PATTERNS: List[Tuple[str, str]] = [
    ("HbA1c", r"\bhba1c\b|\ba1c\b"),
    ("Fasting Glucose / Blood Sugar", r"\bfasting\s+(?:blood\s+)?(?:glucose|sugar)\b|\bblood\s+sugar\b|\bglucose\b"),
    ("TSH / Thyroid Panel", r"\btsh\b|\bfree\s*t[34]\b|\bthyroid\b"),
    ("Lipid Profile / Cholesterol", r"\bcholesterol\b|\bldl\b|\bhdl\b|\btriglycerides\b|\blipid\b"),
    ("ECG / Cardiac Markers", r"\becg\b|\bekg\b|\bechocardiogram\b|\btroponin\b|\bbnp\b|\bejection\s+fraction\b"),
    ("Blood Pressure Reading", r"\bblood\s+pressure\b|\bbp\s*[:=]?\s*\d{2,3}\s*/\s*\d{2,3}\b"),
    ("CBC / Hemoglobin", r"\bcbc\b|\bhemoglobin\b|\bhb\b|\bplatelets?\b|\bwbc\b|\brbc\b|\bferritin\b"),
    ("Liver Function (LFT)", r"\blft\b|\bliver\s+function\b|\bbilirubin\b|\bsgot\b|\bsgpt\b|\balt\b|\bast\b"),
    ("Kidney Function (KFT/RFT)", r"\bkft\b|\brft\b|\bcreatinine\b|\begfr\b|\bbun\b|\burea\b|\buric\s+acid\b"),
    ("Urinalysis", r"\burinalysis\b|\burine\s+(?:routine|culture)\b|\bproteinuria\b"),
    ("Inflammatory Markers (CRP/ESR)", r"\bcrp\b|\bc-reactive\s+protein\b|\besr\b|\brheumatoid\s+factor\b|\bana\b"),
    ("Imaging (X-Ray / MRI / CT / Ultrasound)", r"\bx-?ray\b|\bmri\b|\bct\s+scan\b|\bultrasound\b|\bsonography\b"),
    ("Pulmonary / Oxygenation", r"\bspirometry\b|\bspo2\b|\boxygen\s+saturation\b|\bfev1\b"),
    ("Hormone / Reproductive Panel", r"\bfsh\b|\blh\b|\bpap\s+smear\b|\bprogesterone\b|\bestradiol\b|\bhcg\b"),
]

LAB_VALUE_LINE_RE = re.compile(
    r"([A-Za-z][A-Za-z0-9\s/().-]{2,40})\s*[:=\-]\s*(\d+(?:\.\d+)?(?:\s*/\s*\d+(?:\.\d+)?)?\s*(?:mg/dL|mmol/L|g/dL|U/L|IU/L|mIU/L|%|mmHg|cells/uL|K/uL|M/uL|ng/mL|pg/mL)?)",
    re.IGNORECASE,
)


def _flatten_json(obj: Any, prefix: str = "") -> List[str]:
    lines: List[str] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            key_path = f"{prefix}.{k}" if prefix else str(k)
            lines.extend(_flatten_json(v, key_path))
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            lines.extend(_flatten_json(item, f"{prefix}[{idx}]"))
    else:
        lines.append(f"{prefix}: {obj}")
    return lines


def extract_text_from_uploaded_file(file_obj) -> Dict[str, Any]:
    """
    Extracts plain text from an uploaded medical report file (.txt, .csv, .json, .pdf, or image).
    Returns dict with keys: filename, file_type, extraction_method, text, warnings.
    """
    filename = getattr(file_obj, "name", "report.txt") or "report.txt"
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "txt"
    raw_bytes = file_obj.read()
    warnings: List[str] = []

    if not raw_bytes:
        return {
            "filename": filename,
            "file_type": ext,
            "extraction_method": "empty",
            "text": "",
            "warnings": ["Uploaded report file is empty."],
        }

    # Limit safety size check (10 MB)
    if len(raw_bytes) > 10 * 1024 * 1024:
        return {
            "filename": filename,
            "file_type": ext,
            "extraction_method": "rejected",
            "text": "",
            "warnings": ["File exceeds 10 MB size limit."],
        }

    if ext in ("txt", "md", "log"):
        text = raw_bytes.decode("utf-8", errors="replace")
        return {
            "filename": filename,
            "file_type": ext,
            "extraction_method": "utf8_text",
            "text": text.strip(),
            "warnings": warnings,
        }

    if ext == "json":
        try:
            parsed = json.loads(raw_bytes.decode("utf-8", errors="replace"))
            lines = _flatten_json(parsed)
            return {
                "filename": filename,
                "file_type": "json",
                "extraction_method": "json_structured",
                "text": "\n".join(lines).strip(),
                "warnings": warnings,
            }
        except Exception as exc:
            warnings.append(f"JSON parsing fell back to raw text: {exc}")
            return {
                "filename": filename,
                "file_type": "json",
                "extraction_method": "utf8_fallback",
                "text": raw_bytes.decode("utf-8", errors="replace").strip(),
                "warnings": warnings,
            }

    if ext == "csv":
        decoded = raw_bytes.decode("utf-8", errors="replace")
        reader = csv.reader(io.StringIO(decoded))
        rows = list(reader)
        if rows:
            headers = rows[0]
            lines = []
            for row in rows[1:100]:
                pairs = [
                    f"{headers[i] if i < len(headers) else f'col_{i}'}: {val}"
                    for i, val in enumerate(row)
                    if str(val).strip()
                ]
                if pairs:
                    lines.append(" | ".join(pairs))
            text = "\n".join(lines) if lines else decoded
        else:
            text = decoded
        return {
            "filename": filename,
            "file_type": "csv",
            "extraction_method": "csv_structured",
            "text": text.strip(),
            "warnings": warnings,
        }

    if ext == "pdf":
        try:
            from pypdf import PdfReader
            reader = PdfReader(io.BytesIO(raw_bytes))
            page_texts: List[str] = []
            for page in reader.pages[:25]:
                extracted = page.extract_text() or ""
                if extracted.strip():
                    page_texts.append(extracted.strip())
            text = "\n\n".join(page_texts).strip()
            if not text:
                warnings.append(
                    "No selectable text found inside PDF (it may be a scanned image PDF). "
                    "Upload a page image (.png/.jpg) or paste key report notes for OCR."
                )
            return {
                "filename": filename,
                "file_type": "pdf",
                "extraction_method": "pypdf_text",
                "text": text,
                "warnings": warnings,
            }
        except Exception as exc:
            logger.exception("PDF extraction failed: %s", exc)
            return {
                "filename": filename,
                "file_type": "pdf",
                "extraction_method": "pypdf_error",
                "text": "",
                "warnings": [f"Could not read PDF file: {exc}"],
            }

    if ext in ("png", "jpg", "jpeg", "webp", "bmp", "tiff", "tif"):
        try:
            import numpy as np
            from PIL import Image

            img = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
            img_np = np.array(img)
            ocr = _get_ocr_engine()
            result, _ = ocr(img_np)
            lines = [item[1] for item in (result or []) if len(item) >= 2 and str(item[1]).strip()]
            text = "\n".join(lines).strip()
            if not text:
                warnings.append("OCR could not detect legible text in this image. Please try a clearer image or enter notes manually.")
            return {
                "filename": filename,
                "file_type": ext,
                "extraction_method": "rapidocr_image",
                "text": text,
                "warnings": warnings,
            }
        except Exception as exc:
            logger.exception("Image OCR failed: %s", exc)
            return {
                "filename": filename,
                "file_type": ext,
                "extraction_method": "ocr_error",
                "text": "",
                "warnings": [f"Image OCR failed: {exc}"],
            }

    return {
        "filename": filename,
        "file_type": ext,
        "extraction_method": "unsupported",
        "text": "",
        "warnings": [
            f"Unsupported report format '.{ext}'. Supported formats: PDF, TXT, CSV, JSON, PNG, JPG, JPEG, WEBP."
        ],
    }


def extract_clinical_observations(
    report_text: str,
    known_symptoms: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Extracts non-diagnostic clinical observations from report text:
    - matched symptoms from DiseaseService vocabulary
    - recognized lab/imaging panels & measurements
    - numeric key-value lab lines
    Never makes or assumes a medical diagnosis.
    """
    if not report_text or not report_text.strip():
        return {
            "has_text": False,
            "char_count": 0,
            "text_preview": "",
            "detected_symptoms": [],
            "observed_panels": [],
            "extracted_measurements": [],
        }

    normalized_lower = re.sub(r"\s+", " ", report_text.lower())

    detected_symptoms: List[str] = []
    for sym in (known_symptoms or []):
        sym_clean = sym.strip().lower()
        if len(sym_clean) >= 4 and re.search(rf"\b{re.escape(sym_clean)}\b", normalized_lower):
            detected_symptoms.append(sym_clean)

    observed_panels: List[str] = []
    for label, pattern in CLINICAL_OBSERVATION_PATTERNS:
        if re.search(pattern, normalized_lower, re.IGNORECASE):
            observed_panels.append(label)

    measurements: List[str] = []
    for line in report_text.splitlines():
        line_clean = line.strip()
        if not line_clean or len(line_clean) > 120:
            continue
        match = LAB_VALUE_LINE_RE.search(line_clean)
        if match:
            measurements.append(f"{match.group(1).strip()}: {match.group(2).strip()}")
        if len(measurements) >= 12:
            break

    preview = report_text.strip()
    if len(preview) > 600:
        preview = preview[:600].rstrip() + "..."

    return {
        "has_text": True,
        "char_count": len(report_text),
        "text_preview": preview,
        "detected_symptoms": detected_symptoms[:15],
        "observed_panels": observed_panels,
        "extracted_measurements": measurements,
    }
