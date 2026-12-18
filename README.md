# AI-Powered Healthcare Intelligence Network (HealthAI)

Full-stack clinical decision-support and patient navigation platform built with **Django 5 + Django REST Framework** on the backend and **React 19 + Vite + TypeScript + Tailwind CSS (PWA)** on the frontend.

---

## Architecture Overview

```text
├── backend/                       # Django 5 + Django REST Framework API
│   ├── apps/
│   │   ├── core/                  # Singleton ML/RAG loaders & exception handlers
│   │   ├── disease/               # Hybrid clinical triage, follow-ups, universal search & drugs lookup
│   │   ├── doctors/               # AI Doctor Recommender, report extraction, Places/OSM/NPI sync & XAI
│   │   ├── drugs/                 # 9,720-drug catalog search & NLP similarity recommendations
│   │   ├── heart/                 # 22-indicator BRFSS cardiovascular risk & SHAP attribution
│   │   └── chatbot/               # Medibot AI RAG assistant (FAISS + Groq LLM + SSE streaming)
│   ├── config/                    # Django settings, URLs, ASGI/WSGI
│   ├── tests/                     # Pytest suite (34 automated tests)
│   └── manage.py
├── frontend/                      # React 19 + TypeScript + Vite PWA
│   ├── src/
│   │   ├── components/            # Navbar, BottomNav, LanguageSwitcher, Stepper, TagInput, UI kit
│   │   ├── context/               # Theme provider (Light/Dark)
│   │   ├── i18n/                  # react-i18next setup + en / hi / mr locale dictionaries
│   │   ├── lib/                   # API client, language persistence & SSE chat streaming
│   │   └── pages/                 # Home, DiseasePrediction, DoctorRecommendation, DrugRecommendation, HeartRiskAssessment, Medibot
│   ├── .env.example
│   └── package.json
├── data/                          # Clinical datasets (symptoms, descriptions, 9,720 medicines, diets/workouts)
├── models/                        # Pre-trained ML models (.pkl / .joblib)
├── vectorstore/                   # FAISS vector store for Medibot RAG
├── .env.example                   # Root environment template
└── requirements.txt               # Python backend dependencies
```

---

## Key Modules & API Endpoints

| Module | Endpoints | Capabilities |
|---|---|---|
| **Health** | `GET /api/v1/health/` | API liveness check and Groq configuration status |
| **Disease Prediction & Triage** | `POST /api/v1/disease/triage/`<br>`POST /api/v1/disease/follow-ups/`<br>`POST /api/v1/disease/predict/`<br>`GET /api/v1/disease/symptoms/`<br>`GET /api/v1/disease/search/?q=&lang=` | Hybrid Groq Clinical LLM + RandomForest baseline, multi-select follow-up questions for `< 3` symptoms, urgency stratification, precautions, diets, exercises, recommended catalog drugs, universal disease encyclopedia, and direct specialist handoff |
| **AI Doctor Recommendation** | `POST /api/v1/doctors/recommend/`<br>`POST /api/v1/doctors/analyze-report/`<br>`POST /api/v1/doctors/sync-registry/`<br>`GET /api/v1/doctors/specializations/`<br>`GET /api/v1/doctors/profiles/`<br>`POST /api/v1/doctors/import/`<br>`GET /api/v1/doctors/import-template/`<br>`GET,POST /api/v1/doctors/<doctor_id>/reviews/` | Matches symptoms, uploaded medical reports (PDF/TXT/CSV/JSON/image), consultation fee budget, distance, and verified ratings with Google Places API (New) primary lookup, OpenStreetMap Overpass / US NPPES NPI fallbacks, profile comparison, and Explainable AI (XAI) scorecards |
| **Drug Recommendation** | `GET /api/v1/drugs/?q=&page=`<br>`POST /api/v1/drugs/recommend/` | Search across 9,720 medications and discover similar compositions via cosine similarity |
| **Heart Risk Assessment** | `GET /api/v1/heart/options/`<br>`POST /api/v1/heart/assess/` | Evaluates 22 CDC BRFSS lifestyle/clinical factors with SHAP feature-importance explanations |
| **Medibot AI Assistant** | `POST /api/v1/chat/` | Structured Markdown responses grounded in FAISS medical literature + Groq LLM (supports SSE streaming) |
| **Multilingual Support** | Navbar switcher (`en`, `hi`, `mr`) | Instant **English**, **Hindi (`हिन्दी`)**, and **Marathi (`मराठी`)** UI labels via `react-i18next` and dynamic clinical outputs via Groq |

---

## Prerequisites

Make sure the following are installed on your machine:

- **Python 3.11** (or 3.10+) added to `PATH` (`python --version`)
- **Node.js 18+** (or 20+) and **npm** (`node -v`, `npm -v`)
- **Git** (`git --version`)
- **API Keys:**
  - **Groq API Key** (`GROQ_API_KEY`) — required for Medibot AI, Hybrid Disease Triage LLM reasoning, universal disease search beyond the local CSV, and dynamic Hindi/Marathi clinical translations.
  - **Google Places API (New) Key** (`GOOGLE_PLACES_API_KEY`) — recommended for live local doctor lookup, star ratings, and coordinates (falls back to OpenStreetMap Overpass / US NPI Registry when omitted).

---

## Running the Project from Start

### Step 1: Clone the Repository & Configure Environment Variables

1. Clone the repository and enter the project folder:
   ```bash
   git clone https://github.com/Pankajsangale16/AI-Powered-Healthcare-Intelligence-Network.git
   cd AI-Powered-Healthcare-Intelligence-Network
   ```

2. Copy `.env.example` to `.env` in the project root:
   - **Windows PowerShell:**
     ```powershell
     Copy-Item .env.example .env
     ```
   - **Windows CMD:**
     ```cmd
     copy .env.example .env
     ```
   - **Linux / macOS:**
     ```bash
     cp .env.example .env
     ```

3. Open `.env` and fill in your keys:
   ```env
   DJANGO_SECRET_KEY=replace-with-a-random-secret-key
   DJANGO_DEBUG=True
   DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,0.0.0.0,*

   GROQ_API_KEY=gsk_your_groq_api_key_here
   GROQ_MODEL=openai/gpt-oss-120b

   GOOGLE_PLACES_API_KEY=your_google_places_api_key_here
   HF_TOKEN=your_optional_huggingface_token
   VITE_API_URL=http://localhost:8000/api/v1
   ```

4. *(Optional)* Copy `frontend/.env.example` to `frontend/.env` if you need a custom backend URL (default is `http://localhost:8000/api/v1`):
   ```powershell
   Copy-Item frontend\.env.example frontend\.env
   ```

---

### Step 2: Set Up & Start the Backend (Django + ML/RAG)

Open **Terminal 1** in the project root (`AI-Powered-Healthcare-Intelligence-Network`):

#### Windows PowerShell
```powershell
# 1. Create a virtual environment
python -m venv venv

# 2. Allow activation in this PowerShell session & activate venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\venv\Scripts\Activate.ps1

# 3. Upgrade pip and install dependencies
python -m pip install --upgrade pip
pip install -r requirements.txt

# 4. Run database migrations (creates backend/db.sqlite3)
python backend\manage.py migrate

# 5. Start the Django API server
python backend\manage.py runserver 0.0.0.0:8000
```

#### Windows Command Prompt (CMD)
```cmd
python -m venv venv
venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
python backend\manage.py migrate
python backend\manage.py runserver 0.0.0.0:8000
```

#### Linux / macOS
```bash
python3 -m venv venv
source venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
python backend/manage.py migrate
python backend/manage.py runserver 0.0.0.0:8000
```

Once started, verify the backend health endpoint in your browser or curl:
- `http://localhost:8000/api/v1/health/`

---

### Step 3: Set Up & Start the Frontend (React + Vite)

Keep **Terminal 1** running, open **Terminal 2**, and run:

```bash
cd frontend

# 1. Install npm packages (first time only)
npm install

# 2. Start the Vite dev server on port 5173
npm run dev -- --host 0.0.0.0 --port 5173
```

Open the application in your browser:
- **App URL:** `http://localhost:5173/`

---

## Verification, Testing & Production Build

### Run Backend Automated Tests
From the project root with your virtual environment activated:
```powershell
pytest -v backend
```

### Run Frontend Typecheck, Build & Lint
From `frontend/` (or with `--prefix frontend` from root):
```bash
npm --prefix frontend run build
npm --prefix frontend run lint
```

---

## Testing on Mobile (Android Chrome over LAN / USB)

### Option A: Same Wi-Fi Network
1. Find your PC's local IP address (`ipconfig` on Windows, `ifconfig` or `ip addr` on Linux/macOS).
2. Set `VITE_API_URL=http://<YOUR_LOCAL_IP>:8000/api/v1` in `frontend/.env`.
3. Restart the Vite dev server (`npm run dev -- --host 0.0.0.0 --port 5173`).
4. Open `http://<YOUR_LOCAL_IP>:5173/` in Chrome on your phone.

### Option B: USB Debugging (`adb reverse`)
```bash
adb reverse tcp:5173 tcp:5173
adb reverse tcp:8000 tcp:8000
```
Then open `http://localhost:5173/` on the connected Android device.

---

## Troubleshooting

- **PowerShell blocks `Activate.ps1`:** Run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` before `.\venv\Scripts\Activate.ps1`, or invoke Python directly as `.\venv\Scripts\python.exe`.
- **Groq / Doctor Places features fall back to baseline:** Check that `.env` exists in the **project root** (not inside `backend/`) with valid `GROQ_API_KEY` and `GOOGLE_PLACES_API_KEY`, then restart the Django server.
- **Port 8000 or 5173 already in use:** Stop the previous server process or run Django/Vite on another port (and match `VITE_API_URL` accordingly).

---

## Medical & Legal Disclaimer

This platform is provided strictly for educational and clinical decision-support navigation. It does not perform medical diagnosis or replace evaluation by a licensed healthcare professional.
