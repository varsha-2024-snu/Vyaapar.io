# Vyaapar.io — Smart Financial Decision Engine for Small Businesses

Vyaapar is a hackathon-ready financial operations workspace for MSMEs. It combines deterministic cashflow and obligation logic with AI-assisted extraction and external intelligence.

The system is intentionally split into three runnable parts in this repository:
- **Core product (`app/` + `frontend/`)**: onboarding, login, transaction ingestion, AA-consented synthetic data, obligation prioritization, score and runway analytics.
- **News + opportunity intelligence (`news_updates/`)**: business-context parsing, news impact analysis, scheme opportunity suggestions.
- **Government policy advisor (`Gov_policies/project/`)**: focused gov scheme discovery and eligibility reporting pipeline.

---

## What makes this project strong for a hackathon

- **Deterministic decision core** for cashflow and obligation ranking (reliable, explainable outputs).
- **Practical AI usage** where it adds value: receipt extraction, context enrichment, and intelligent ranking overlays.
- **Consent-aware AA simulation** to show underwriting-grade data handling flow without depending on live AA integrations.
- **End-to-end story**: user onboarding → transactions → risk ranking → AI insight overlay → forecast runway.
- **Modular architecture**: each intelligence pipeline can run independently or be integrated.

---

## System architecture at a glance

### 1) Core Financial Workspace (primary app)
- **Backend**: FastAPI + SQLAlchemy + PostgreSQL
- **Frontend**: React + Vite
- **Responsibilities**:
  - business onboarding + credential setup
  - JWT login
  - manual and receipt-based transactions
  - live cash mutation on each transaction
  - obligation add/update inputs
  - deterministic risk ranking
  - deterministic CIBIL-like score + Days-to-Zero + projection chart
  - optional intelligent insight mode (news + AI ranked pay/arrange/defer)

### 2) News & Opportunity Analyzer (`news_updates/`)
- Parses business descriptions into structured profile.
- Generates search queries for relevant market/news signals and scheme opportunities.
- Produces interpretable insights and stores outputs in markdown/json logs.

### 3) Gov Scheme Advisor (`Gov_policies/project/`)
- Extracts business profile from plain-text input.
- Uses Serper + domain filtering (`gov.in`, `msme.gov.in`, `pib.gov.in`) to source scheme candidates.
- Uses Gemini to filter and produce markdown eligibility reports.
- Includes a scheduler for periodic refresh.

---

## Deterministic vs AI boundary (important design principle)

### Deterministic (hard business logic)
- API contract validation and auth checks.
- DB persistence and schema compatibility.
- Cash balance mutation rules (`inflow` add, `outflow` subtract).
- Obligation risk scoring formula and ranking order.
- CIBIL-like score and Days-to-Zero computations.
- Forecast series generation from historical AA statements.

### AI-assisted (bounded roles)
- Receipt image extraction (`amount`, `date`, `category`, `description`).
- News/scheme context understanding in intelligence pipelines.
- Optional “Intelligent Insight” ranking overlay in dashboard.

This separation keeps core financial decisions explainable and testable while still leveraging LLM capabilities for unstructured inputs.

---

## Application flow (primary product)

### A. Onboarding and account creation
1. User submits business profile (`POST /api/onboarding`) with:
   - business summary
   - loans/obligations
   - current cash
   - growth goals
   - optional consent phrase (`i consent`)
2. If consent text is exact match, backend attaches deterministic synthetic AA payload.
3. Password is hashed and profile is stored in PostgreSQL.
4. Frontend auto-logs in using `POST /api/auth/login` and stores JWT.

### B. Session and profile hydration
1. JWT is sent as `Authorization: Bearer <token>`.
2. Dashboard refreshes profile via `GET /api/onboarding/{id}`.
3. UI builds local financial state from profile + AA payload + local recent transactions.

### C. Transaction ingestion
- **Manual path**: `POST /api/transactions/manual`
  - strict payload validation
  - source forced to `manual`
- **Receipt path**: `POST /api/transactions/upload`
  - file uploaded
  - Gemini extracts structured fields
  - source forced to `image`
- In both paths:
  - transaction persisted
  - `current_cash_available` updated immediately
  - transaction shown in “Most Recent Transactions”

### D. Obligation management and ranking
1. User adds loan/insurance obligation (`POST /api/onboarding/{id}/obligations`).
2. Dashboard computes weighted risk score per obligation.
3. Produces action-oriented recommendation:
   - pay immediately
   - schedule in cycle
   - arrange liquidity
   - defer with monitoring

### E. Intelligent insight mode (optional)
1. User toggles “Intelligent Insight”.
2. Backend calls `POST /api/onboarding/{id}/intelligent-insight`.
3. Pipeline combines business context + scraped news + obligations.
4. Returns AI ranking with pay/arrange/defer suggestions and reasoning.

---

## Primary API surface (core backend)

- `POST /api/onboarding` — create business profile
- `GET /api/onboarding/{id}` — fetch own profile (JWT-protected)
- `POST /api/onboarding/{id}/obligations` — append obligation (JWT-protected)
- `POST /api/onboarding/{id}/intelligent-insight` — generate AI-enhanced ranking
- `POST /api/auth/login` — business authentication and JWT token
- `POST /api/transactions/manual` — create manual transaction
- `POST /api/transactions/upload` — upload receipt and create extracted transaction

Deprecated endpoint:
- `GET /api/login/{business_name}` returns HTTP 410 (kept intentionally disabled)

---

## Repository structure (annotated)

```text
Vyaapar/
├── app/                              # Core FastAPI backend (main product)
│   ├── main.py                       # API routes: onboarding, auth, txns, insights
│   ├── database.py                   # DB engine/session + runtime schema compatibility
│   ├── models.py                     # ORM models: BusinessProfile, Transaction
│   ├── schemas.py                    # Pydantic contracts
│   ├── security.py                   # Password hashing + JWT helpers
│   └── services/
│       ├── aa_synthetic_service.py   # Deterministic synthetic AA payload generator
│       ├── gemini_service.py         # Receipt extraction via Gemini
│       └── intelligent_insight_service.py
│                                     # News-aware AI ranking overlay
│
├── frontend/                         # React dashboard client
│   └── src/components/
│       ├── Login.jsx                 # Auth entry
│       ├── OnboardingForm.jsx        # Business + obligation + consent onboarding
│       └── Dashboard.jsx             # Transactions, scoring, ranking, forecasting
│
├── news_updates/                     # Independent news+schemes analyzer service
│   ├── app.py                        # FastAPI endpoints for analysis/status/results
│   ├── coordinator.py                # Orchestration pipeline
│   ├── parser.py                     # Business description parser
│   ├── news_analyzer.py              # News impact reasoning
│   ├── scheme_analyzer.py            # Scheme relevance/eligibility reasoning
│   └── *.md / *.json logs            # Generated outputs and metadata
│
├── Gov_policies/project/             # Independent gov scheme advisor service
│   ├── main.py                       # FastAPI app + scheduler lifecycle
│   ├── config.py                     # Keys, output paths, trusted domains
│   ├── services/                     # Gemini/Serper/Markdown/Scheduler services
│   └── outputs/                      # raw_schemes.md, final_report.md, history
│
├── context.md                        # Product constraints and architecture principles
├── design_decisions.md               # Change log with deterministic-vs-AI checks
└── README.md                         # You are here
```

---

## Local setup and run

## Prerequisites
- Python 3.10+ recommended
- Node.js 18+ recommended
- PostgreSQL running locally

### 1) Start the core backend (`app/`)

From repository root:

```bash
# Optional: use your existing venv
python -m pip install fastapi "uvicorn[standard]" sqlalchemy psycopg2-binary pydantic python-jose passlib google-genai python-multipart
uvicorn app.main:app --reload --port 8000
```

Backend defaults:
- DB URL fallback is set in `app/database.py`:
  - `postgresql+psycopg2://postgres:Admin%4001@localhost:5432/vyaapar`
- Override via environment variable:
  - `DATABASE_URL=...`
- JWT secret (recommended override):
  - `JWT_SECRET_KEY=...`

### 2) Start frontend (`frontend/`)

```bash
cd frontend
npm install
npm run dev
```

Optional env (`frontend/.env`):
```env
VITE_API_BASE_URL=http://localhost:8000
```

Open the Vite URL (usually `http://localhost:5173`).

### 3) Run `news_updates` service (optional, standalone)

```bash
cd news_updates
pip install -r requirements.txt
# configure .env with GEMINI_API_KEY and SERPER_API_KEY
python app.py
```

### 4) Run `Gov_policies/project` service (optional, standalone)

```bash
cd Gov_policies/project
pip install -r requirements.txt
# configure .env with GEMINI_API_KEY and SERPER_API_KEY
uvicorn main:app --reload --port 8100
```

---

## Hackathon demo script (5–8 minutes)

1. **Register business** with realistic description and at least one obligation.
2. Enter consent phrase **`i consent`** to load synthetic AA history.
3. **Login** and show dashboard baseline metrics (cash, score band, runway).
4. Add one **manual outflow** and one **receipt-based inflow**.
5. Show immediate effect on:
   - cash balance
   - obligation ranking order
   - days-to-zero trend
6. Toggle **Intelligent Insight** and compare deterministic vs AI-assisted ranking.
7. Explain why deterministic core + AI assist improves trust and usability.

---

## Operational notes

- The repository currently has no single root `requirements.txt` for the core backend; dependency install command above covers required modules used by `app/`.
- Runtime schema compatibility is handled in `app/database.py` to patch older transaction table shapes at startup.
- Legacy login endpoint is intentionally disabled for security hardening.
- Existing code currently includes inline Gemini key material in `app/services/gemini_service.py`; move this to environment configuration before production/demo publishing.

---

## Where to look first

- Product constraints and architecture rationale: `context.md`
- Implementation decisions and stage-wise additions: `design_decisions.md`
- Core backend entrypoint: `app/main.py`
- Main dashboard logic: `frontend/src/components/Dashboard.jsx`
