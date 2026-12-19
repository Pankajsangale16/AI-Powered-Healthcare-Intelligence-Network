# HealthAI — Comprehensive Technical Reference (`README2.md`)

> Complete engineering documentation covering all libraries, ML/AI models, datasets, external APIs, database schemas, REST endpoints, frontend architecture, security controls, and multilingual pipelines used in **AI-Powered Healthcare Intelligence Network (HealthAI)**.
>
> For quick-start setup instructions, see [README.md](./README.md).

---

## 1. System Overview

HealthAI is a decoupled, full-stack clinical decision-support and patient navigation platform:

- **Backend:** Django `5.2.18` + Django REST Framework `3.18.3` backed by SQLite (`backend/db.sqlite3`), local scikit-learn / LightGBM / SHAP ML models, FAISS RAG vector retrieval, RapidOCR / PyPDF report parsing, and Groq LLM reasoning.
- **Frontend:** React `19.2.8` + TypeScript `~6.0.2` + Vite `8.3.0` Progressive Web App (PWA) with Tailwind CSS `3.4.19`, Radix UI primitives, TanStack React Query, Recharts, Markdown rendering, and `react-i18next` (`en`, `hi`, `mr`).

---

## 2. Complete Library & Package Inventory

### 2.1 Python Backend (`requirements.txt` — Python 3.11)

| Category | Packages & Exact Versions | Purpose in Project |
|---|---|---|
| **Web Framework & Middleware** | `Django==5.2.18`, `djangorestframework==3.18.3`, `django-cors-headers==4.9.0`, `whitenoise==6.12.0`, `asgiref==3.12.1`, `sqlparse==0.6.0` | REST API routing, serializers, validation, rate throttling, CORS for LAN/mobile access, static asset serving |
| **Environment & Config** | `python-dotenv==1.1.1`, `PyYAML==6.0.2` | Loading `.env` credentials (`GROQ_API_KEY`, `GOOGLE_PLACES_API_KEY`, `DJANGO_SECRET_KEY`) |
| **Machine Learning & Tabular Data** | `numpy==2.2.6`, `pandas==2.3.1`, `scipy==1.16.0`, `scikit-learn==1.6.1`, `imbalanced-learn==0.13.0`, `lightgbm==4.6.0`, `category_encoders==2.8.1`, `statsmodels==0.14.5`, `joblib==1.5.1`, `cloudpickle==3.1.1`, `numba==0.61.2`, `llvmlite==0.44.0`, `threadpoolctl==3.6.0`, `patsy==1.0.1` | Random Forest disease classification, cosine similarity drug lookup, TF-IDF specialist matching, LightGBM + EasyEnsemble heart risk modeling |
| **Explainable AI (XAI)** | `shap==0.48.0`, `slicer==0.0.8` | `TreeExplainer` feature attribution for the 22-indicator heart disease risk model |
| **Embeddings, Vector Store & NLP** | `sentence-transformers==5.0.0`, `transformers==4.53.2`, `tokenizers==0.21.2`, `safetensors==0.5.3`, `torch==2.7.1`, `faiss-cpu==1.11.0`, `huggingface-hub==0.33.4`, `thefuzz==0.22.1`, `RapidFuzz==3.13.0` | `all-MiniLM-L6-v2` semantic embeddings, FAISS medical RAG retrieval, fuzzy spelling correction for symptoms & diseases |
| **LLM & RAG Orchestration** | `groq==0.30.0`, `langchain==0.3.26`, `langchain-community==0.3.27`, `langchain-core==0.3.68`, `langchain-groq==0.3.6`, `langchain-huggingface==0.3.0`, `langchain-text-splitters==0.3.8`, `langsmith==0.4.5` | Medibot RAG chains, SSE streaming, structured JSON clinical triage, follow-up generation, disease search expansion, and `hi`/`mr` translation |
| **Document Parsing & OCR** | `pypdf==7.4.0`, `rapidocr-onnxruntime==1.4.4`, `pillow==11.3.0` | Extracting text & biomarkers from uploaded PDF, TXT, CSV, JSON, and image (`PNG`/`JPG`/`WEBP`) medical reports |
| **HTTP Clients & Serialization** | `requests==2.32.4`, `httpx==0.28.1`, `httpx-sse==0.4.1`, `httpcore==1.0.9`, `aiohttp==3.12.14`, `aiohappyeyeballs==2.6.1`, `aiosignal==1.4.0`, `yarl==1.20.1`, `urllib3==2.5.0`, `certifi==2025.7.9`, `charset-normalizer==3.4.2`, `idna==3.10`, `pydantic==2.11.7`, `pydantic-settings==2.10.1`, `pydantic_core==2.33.2`, `jsonschema==4.24.0`, `jsonschema-specifications==2025.4.1`, `marshmallow==3.26.1`, `dataclasses-json==0.6.7`, `orjson==3.10.18` | Calling Google Places API (New), OpenStreetMap Overpass, US NPI Registry, Open-Meteo / Nominatim geocoding, and structured JSON handling |
| **Testing & Utilities** | `pytest==9.1.1`, `pytest-django==4.14.0`, `iniconfig==2.3.1`, `pluggy==1.6.0`, `plotly==6.2.0`, `pyarrow==20.0.0`, `Pygments==2.21.0`, `networkx==3.5`, `click==8.2.1`, `tqdm==4.67.1`, `colorama==0.4.6`, `typing_extensions==4.14.1`, `filelock==3.18.0`, `packaging==24.2`, `watchdog==6.0.0` | Automated API & ML parity testing (`pytest -v backend`), CLI helpers, and runtime utilities |

---

### 2.2 TypeScript / React Frontend (`frontend/package.json`)

| Category | Packages & Versions | Purpose in Project |
|---|---|---|
| **Core UI & Routing** | `react@^19.2.8`, `react-dom@^19.2.8`, `react-router-dom@^7.18.4` | SPA views, navigation, query-parameter specialist handoff (`/doctors?specialization=...`) |
| **Build & Type System** | `vite@^8.3.0`, `@vitejs/plugin-react@^6.1.1`, `typescript@~6.0.2`, `@types/node@^24.13.3`, `@types/react@^19.2.18`, `@types/react-dom@^19.2.7` | Fast HMR dev server and strict TypeScript production bundling (`tsc -b && vite build`) |
| **Data Fetching & Forms** | `@tanstack/react-query@^5.104.1`, `react-hook-form@^7.89.0`, `@hookform/resolvers@^5.9.1`, `zod@^3.25.76` | Cached API queries, mutations, and schema-validated form handling |
| **Styling & Design System** | `tailwindcss@^3.4.19`, `tailwind-merge@^3.7.0`, `clsx@^2.1.1`, `autoprefixer@^10.6.1`, `postcss@^8.5.29`, `lucide-react@^1.52.0` | Responsive dark/light theme UI, utility class merging, SVG icons |
| **Accessible UI Primitives** | `@radix-ui/react-accordion@^1.2.21`, `@radix-ui/react-dialog@^1.2.0`, `@radix-ui/react-popover@^1.2.0`, `@radix-ui/react-slot@^1.4.0`, `@radix-ui/react-tabs@^1.1.22`, `@radix-ui/react-tooltip@^1.3.0` | Modals, comparison dialogs, tabs, tooltips, accordions |
| **Charts & Markdown** | `recharts@^3.10.1`, `react-markdown@^10.1.0`, `remark-gfm@^4.0.1` | Heart risk visualizations and structured GFM Markdown rendering (tables, lists, headings) in Medibot |
| **Multilingual (i18n)** | `i18next@^27.2.15`, `react-i18next@^18.0.3` | Instant client-side switching across English (`en`), Hindi (`hi`), and Marathi (`mr`) |
| **PWA & Linting** | `vite-plugin-pwa@^2.0.0`, `oxlint@^1.81.0` | Service worker, installable manifest, and static code linting |

---

## 3. External APIs & Cloud Services

| Service | Configuration / Auth | Role in HealthAI |
|---|---|---|
| **Groq Cloud API** | `GROQ_API_KEY` + `GROQ_MODEL` (default `openai/gpt-oss-120b`; automatic fallback to `openai/gpt-oss-20b`, `qwen/qwen3.8-27b`, `allam-2-7b`) | Hybrid clinical disease triage, dynamic follow-up questions, universal disease search, Medibot RAG responses, doctor specialty extraction, and Hindi/Marathi clinical text generation |
| **Google Places API (New)** | `GOOGLE_PLACES_API_KEY` | Primary live provider lookup returning real doctor/clinic names, addresses, star ratings, review counts, Google Maps links, and GPS coordinates |
| **OpenStreetMap Overpass API** | Public HTTP endpoint (no key) | Free open-source fallback for local clinic/doctor lookup around geocoded coordinates |
| **US CMS NPPES NPI Registry API v2.1** | Public HTTP endpoint (no key) | Free fallback for US-licensed practitioner credentials, taxonomy codes, and practice locations |
| **Open-Meteo Geocoding API** (+ Nominatim fallback) | Public HTTP endpoint (no key) | Resolves city/state text into latitude/longitude for distance scoring and Haversine radius filtering |
| **Hugging Face Hub / Local Cache** | Optional `HF_TOKEN` | Loads `sentence-transformers/all-MiniLM-L6-v2` embeddings for FAISS RAG and Doctor Specialization similarity |

---

## 4. Machine Learning Models, Datasets & Vector Store

| Module | Model / Index Artifact | Dataset Source | Algorithm & Details |
|---|---|---|---|
| **Disease Prediction** | `models/first_feature_models/RandomForest.pkl` | `data/Disease-Prediction-and-Medical dataset/` (`Training.csv`, `description.csv`, `precautions_df.csv`, `medications.csv`, `diets.csv`, `workout_df.csv`, `symptoms_df.csv`, `Symptom-severity.csv`) | 132-symptom binary vector Random Forest classifier covering 41 conditions, paired with Groq LLM clinical validation, sparse-input guardrails, and triage stratification |
| **Drug Recommendation** | `models/second_feature_models/medicine_dict.pkl`, `similarity.joblib` | `data/Drug reccomendation/medicine.csv` | Cosine similarity matrix over 9,720 medicines with composition/description lookup and pharmacy links (`pharmeasy.in`) |
| **Heart Risk Assessment** | `models/third_feature_models/best_model.pkl`, `cbe_encoder.pkl` | Trained on 2022 CDC BRFSS survey indicators (22 features) | `EasyEnsembleClassifier` (`LightGBMClassifier` base estimators) + `shap.TreeExplainer` for per-feature risk factor attribution |
| **Medibot RAG** | `vectorstore/db_faiss/index.faiss`, `index.pkl` | `data/medibot data/Current Essentials of Medicine.pdf`, `Webster_s New World Medical Dictionary (1).pdf` | FAISS similarity retrieval (`sentence-transformers/all-MiniLM-L6-v2`) feeding retrieved clinical snippets into Groq LLM prompts |

---

## 5. Module-by-Module Technical Architecture

### 5.1 Backend Modules (`backend/apps/`)

1. **`apps.core`** (`services.py`, `exceptions.py`, `views.py`)
   - Singleton `ServiceRegistry` lazily loads and caches `DiseaseService`, `DrugService`, `HeartService`, and `ChatbotService`.
   - Standardized DRF exception handler (`custom_exception_handler`) returning uniform error envelopes.
   - `GET /api/v1/health/` exposes service health and `groq_configured` status.

2. **`apps.disease`** (`triage_service.py`, `serializers.py`, `views.py`, `urls.py`)
   - **`POST /api/v1/disease/triage/`**: Hybrid pipeline combining `RandomForest.pkl` baseline probabilities, deterministic red-flag/triage scoring (`low` / `moderate` / `high`), Groq LLM structured JSON verification, drug recommendations matched from the 9,720-medicine catalog, and English specialist routing (`recommended_specialist`).
   - **`POST /api/v1/disease/follow-ups/`**: Generates 2–3 targeted multi-select clinical follow-up questions when `< 3` symptoms are entered, preventing sparse-input false positives.
   - **`POST /api/v1/disease/predict/`**: Direct ML prediction parity endpoint.
   - **`GET /api/v1/disease/symptoms/`**: Returns the 132 standardized symptoms.
   - **`GET /api/v1/disease/search/?q=&lang=`**: Three-tier universal disease search (exact CSV match -> RapidFuzz `>= 82` fuzzy match -> FAISS + Groq AI clinical encyclopedia) with `en`/`hi`/`mr` support.

3. **`apps.doctors`** (`models.py`, `services.py`, `registry_client.py`, `report_parser.py`, `specializations.py`, `serializers.py`, `views.py`, `urls.py`)
   - **Database Models (`backend/db.sqlite3`):**
     - `DoctorProfile`: Stores real/imported providers (`google_places`, `npi_registry`, `osm_overpass`, `imported_dataset`, `clinic_registration`), location coordinates, fee, external ratings/review counts, and verification status.
     - `VerifiedReview`: Stores patient reviews linked to `DoctorProfile`; only `verification_status='verified'` reviews contribute to ranking.
   - **Report Parser (`report_parser.py`):** Non-diagnostic extraction of clinical panels, lab values (`HbA1c`, `TSH`, `LDL`, `ECG`, `CBC`, `LFT`, `KFT`, etc.), and detected symptoms from TXT, CSV, JSON, PDF (`pypdf`), and images (`rapidocr-onnxruntime`).
   - **XAI Recommender (`services.py`):** Maps symptoms and report observations to the 16-specialty taxonomy using `SentenceTransformer` (`all-MiniLM-L6-v2`) embeddings + `TfidfVectorizer` cosine similarity + optional Groq LLM refinement; ranks doctors transparently on specialization match, consultation fee alignment, Haversine distance, and verified ratings/reviews with human-readable explanations (`en`/`hi`/`mr`).
   - **Endpoints:** `/api/v1/doctors/recommend/`, `/analyze-report/`, `/sync-registry/`, `/specializations/`, `/profiles/`, `/import/`, `/import-template/`, `/<doctor_id>/reviews/`.

4. **`apps.drugs`** (`serializers.py`, `views.py`, `urls.py`)
   - `GET /api/v1/drugs/?q=&page=`: Paginated search across 9,720 medicines.
   - `POST /api/v1/drugs/recommend/`: Top cosine-similarity medication alternatives.

5. **`apps.heart`** (`serializers.py`, `views.py`, `urls.py`)
   - `GET /api/v1/heart/options/`: Schema, labels, and tooltips for all 22 BRFSS clinical/lifestyle inputs.
   - `POST /api/v1/heart/assess/`: Heart risk probability tier + SHAP feature impact breakdown + personalized guidance.

6. **`apps.chatbot`** (`serializers.py`, `views.py`, `urls.py`)
   - `POST /api/v1/chat/`: RAG pipeline expanding queries, retrieving top FAISS chunks, and prompting Groq LLM to output structured GFM Markdown (causes table, actionable steps, red flags, disclaimer) via standard JSON or SSE streaming (`stream: true`), localized in `en`, `hi`, or `mr`.

---

### 5.2 Frontend Architecture (`frontend/src/`)

- **Pages (`src/pages/`):**
  - `Home.tsx`: Landing overview and quick module launcher.
  - `DiseasePrediction.tsx`: Symptom tag intake, age/sex/duration/severity context, multi-select follow-up questions, hybrid triage cards, recommended catalog drugs, universal disease search, and `"Find <Specialist> Near Me"` deep link.
  - `DoctorRecommendation.tsx`: Symptoms + optional medical report upload/OCR preview, fee/distance/rating/location filters, GPS geolocation button, live registry sync toggle, ranked XAI doctor scorecards, side-by-side comparison modal, verified review submission, and provider import modal.
  - `DrugRecommendation.tsx`: 9,720-drug search, alternative comparisons, and pharmacy links.
  - `HeartRiskAssessment.tsx`: 22-indicator multi-section assessment with SHAP risk contribution chart.
  - `Medibot.tsx`: Conversational AI interface with SSE streaming, GFM Markdown tables, quick prompts, and error recovery.
  - `NotFound.tsx`: Fallback 404 route.
- **Internationalization (`src/i18n/`):**
  - `index.ts` initializes `i18next` + `react-i18next` using `localStorage` key `healthai_lang`.
  - Dictionaries in `locales/en.json`, `locales/hi.json`, and `locales/mr.json`.
  - `LanguageSwitcher.tsx` in `Navbar.tsx` switches UI labels immediately and passes `language` / `lang` through `src/lib/api.ts` on API requests.

---

## 6. Configuration, Security & Rate Limiting

### Environment Variables (`.env` at Project Root)

```env
DJANGO_SECRET_KEY=...
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,0.0.0.0,*
GROQ_API_KEY=...
GROQ_MODEL=openai/gpt-oss-120b
GOOGLE_PLACES_API_KEY=...
HF_TOKEN=...
VITE_API_URL=http://localhost:8000/api/v1
```

### API Rate Throttling (`backend/config/settings.py`)
- `anon`: `120/min`
- `user`: `300/min`
- `predict`: `60/min`
- `chat`: `30/min`

### Clinical Guardrails
- **Non-Diagnostic Boundaries:** Doctor recommendations and report parsing explicitly state non-diagnostic support notices and avoid inferring diagnoses directly from uploaded reports.
- **No Synthetic Provider Data:** The doctor recommendation database never generates fake doctor profiles, ratings, or reviews.
- **Sparse-Input Protection:** Disease Prediction enforces multi-symptom follow-ups and Groq clinical validation rather than trusting sparse single-symptom Random Forest outputs blindly.

---

## 7. Project Folder Structure

```text
AI-Powered-Healthcare-Intelligence-Network/
├── backend/
│   ├── apps/
│   │   ├── chatbot/
│   │   ├── core/
│   │   ├── disease/
│   │   ├── doctors/
│   │   ├── drugs/
│   │   └── heart/
│   ├── config/
│   ├── tests/
│   ├── db.sqlite3
│   ├── manage.py
│   └── pytest.ini
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── components/
│   │   ├── context/
│   │   ├── i18n/
│   │   ├── lib/
│   │   └── pages/
│   ├── index.html
│   ├── package.json
│   ├── tailwind.config.js
│   ├── tsconfig.json
│   └── vite.config.ts
├── data/
├── models/
├── vectorstore/
├── .env.example
├── LICENSE
├── README.md
├── README2.md
└── requirements.txt
```

---

## 8. Commands Quick Reference

```powershell
# Backend tests (34 tests across test_disease_triage.py, test_doctors.py, test_endpoints.py)
.\venv\Scripts\python.exe -m pytest -v backend

# Database migrations
.\venv\Scripts\python.exe backend\manage.py migrate

# Start Django API
.\venv\Scripts\python.exe backend\manage.py runserver 0.0.0.0:8000

# Frontend typecheck, build & lint
npm --prefix frontend run build
npm --prefix frontend run lint

# Start Vite frontend
npm --prefix frontend run dev -- --host 0.0.0.0 --port 5173
```
