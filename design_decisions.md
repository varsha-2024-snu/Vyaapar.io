# Design Decisions

## Stage 2A — Transaction Endpoints + Gemini Extraction (2026-03-26)

### Scope Check (against `context.md`)
- Added only backend components needed for Stage 2A transaction ingestion and AI-assisted extraction.
- Kept existing onboarding flow intact; no mock data introduced.
- Persisted all transaction data directly to PostgreSQL via SQLAlchemy ORM.

### Deterministic vs AI Separation Check
- Deterministic responsibilities:
  - API contract validation via Pydantic schemas.
  - Business profile existence checks before transaction creation.
  - DB persistence, source/type enforcement, and HTTP error handling.
- AI responsibilities:
  - Receipt image understanding and extraction of `amount`, `date`, `category`, `description` only.
- Boundary:
  - Gemini output is normalized and validated before persistence.
  - Backend controls immutable provenance fields (`source='image'`, `type='outflow'` for upload route).

### New Module
- `app/services/gemini_service.py`
  - Purpose: encapsulate Gemini SDK usage and structured receipt extraction.
  - Core function: `extract_receipt_data(image_bytes: bytes) -> dict`.
  - Error model: raises `GeminiExtractionError` for API/format failures.

### New Table / ORM Model
- `Transaction` (in `app/models.py`)
  - Columns:
    - `id` (UUID PK)
    - `business_id` (FK -> `business_profiles.id`)
    - `type` (`inflow` | `outflow`)
    - `amount` (Float)
    - `category` (String)
    - `date` (Date)
    - `description` (String)
    - `source` (`manual` | `image`)
  - Relationship:
    - `BusinessProfile.transactions` one-to-many with cascade delete-orphan.

### New Core Functions / Routes
- `GET /api/login/{business_name}`
  - Deterministic lookup of `BusinessProfile` by `business_name`.
- `POST /api/transactions/manual`
  - Deterministic transaction persistence with enforced `source='manual'`.
- `POST /api/transactions/upload`
  - Hybrid flow: deterministic upload + persistence pipeline with AI extraction.
  - Enforces normalization to transaction schema before DB write.

## Stage 2A Hotfix — Gemini SDK + Schema Drift (2026-03-26)

### Scope Check (against `context.md`)
- Limited fix to receipt upload reliability issues in existing Stage 2A backend.
- No frontend behavior or endpoint contracts changed.

### Deterministic vs AI Separation Check
- Deterministic responsibilities:
  - Startup-safe PostgreSQL schema backfill for missing `transactions` columns.
  - Existing row writes remain deterministic after schema correction.
- AI responsibilities:
  - Receipt extraction remains isolated to Gemini service only.
- Boundary:
  - AI output is still validated before persistence.

### Updated Module
- `app/services/gemini_service.py`
  - Migrated SDK usage from `google.generativeai` to `google.genai`.
  - Preserved existing API key variable in file as requested.

### New Core Function
- `ensure_stage2a_transaction_schema()` (in `app/database.py`)
  - Adds missing Stage 2A columns (`category`, `date`, `description`, `source`) when old `transactions` table schema is detected.
  - Called during app startup and can be executed manually for one-time repair.

## Stage 2A Hotfix — Legacy Constraints Compatibility (2026-03-26)

### Scope Check (against `context.md`)
- Targeted fix for transaction insert failures caused by pre-existing DB constraints.
- No endpoint contract changes and no frontend changes required.

### Deterministic vs AI Separation Check
- Deterministic responsibilities:
  - Ensure DB foreign key and status compatibility for all transaction inserts.
  - Explicitly set required legacy fields during inserts.
- AI responsibilities:
  - Unchanged; extraction output still only provides financial fields.

### Updated Artifacts
- `app/models.py`
  - Added legacy-compatible fields on `Transaction`: `occurred_on`, `status`.
  - Default `status` aligned to DB enum-compatible value `confirmed`.
- `app/main.py`
  - Manual/upload transaction creation now sets `occurred_on=normalized.date` and `status='confirmed'`.
- `app/database.py`
  - Schema sync now verifies and repairs `transactions_business_id_fkey` to reference `business_profiles(id)`.

## Stage 2B — AA Consent + Dashboard Visualization (2026-03-26)

### Scope Check (against `context.md`)
- Added synthetic AA ingestion only at onboarding when explicit user consent phrase is provided.
- Kept decisioning-ready data in PostgreSQL with no mock endpoint bypass.
- Updated dashboard layout to prioritize transaction entry (top) and AA insights (bottom).

### Deterministic vs AI Separation Check
- Deterministic responsibilities:
  - Consent phrase evaluation (`i consent`) in onboarding route.
  - Synthetic AA payload generation from fixed format.
  - Persistent storage of AA data and merging AA loans into existing loans.
  - Frontend rendering of AA sections (accounts, statements, loans, consent summary).
- AI responsibilities:
  - Unchanged from Stage 2A; only receipt extraction route uses Gemini.

### New Module
- `app/services/aa_synthetic_service.py`
  - Defines AA payload format and generates deterministic synthetic data.

### Updated Models / Schemas
- `BusinessProfile` now stores:
  - `aa_consent_granted` (bool)
  - `aa_data` (JSONB)
- Onboarding request accepts `aa_consent_text`.
- Login response includes AA fields for direct dashboard rendering.

### Frontend UX Decision
- App auth shell now supports:
  - Login existing business
  - Register new business
  - Auto-open dashboard post registration/login
- Dashboard split ratio implemented as top ~25% transaction panel and bottom ~75% AA data panel.

## Stage 2B Addendum — Cash Balance + Payment Schedules (2026-03-26)

### Scope Check (against `context.md`)
- Extended existing transaction and onboarding flows only.
- No mock bypass; all updates persist through PostgreSQL-backed APIs.

### Deterministic vs AI Separation Check
- Deterministic responsibilities:
  - Receipt upload accepts explicit transaction direction (`inflow` / `outflow`).
  - Every persisted transaction mutates `business_profiles.current_cash_available` in DB.
  - Loan schedule metadata (`payment_timeline_days`, `last_payment_date`) is captured and used to compute next due dates.
  - Dashboard renders live cash balance and upcoming payments based on stored data.
- AI responsibilities:
  - Still limited to receipt field extraction only; no AI role in balance mutation or due-date logic.

### Updated Contracts
- `LoanEntry` now supports schedule fields:
  - `payment_timeline_days`
  - `last_payment_date`
- `LoginResponse` now includes:
  - `current_cash_available`
  - `existing_loans`

### Backend Behavior
- `/api/transactions/manual` and `/api/transactions/upload` now update DB cash balance:
  - outflow => subtract amount
  - inflow => add amount
- `/api/transactions/upload` now accepts `transaction_type` form field.

### Frontend Behavior
- Onboarding loan rows now ask timeline and last payment date.
- Dashboard displays:
  - total cash balance (live from backend profile refresh)
  - upcoming payment due list computed from loan schedules
  - receipt type selector in upload tab (inflow/outflow)

## Stage 2B Addendum — Extended AA History + REBIT-Style Payload (2026-03-26)

### Scope Check (against `context.md`)
- Limited to AA consent data generation path only (onboarding with consent phrase).
- No new endpoints, no DB schema changes, and no changes to deterministic planning logic.
- Kept existing dashboard contracts (`FI`, `loanAccounts`) while enriching payload for downstream underwriting realism.

### Deterministic vs AI Separation Check
- Deterministic responsibilities:
  - Generate synthetic AA payload using seeded randomness from `business_name`.
  - Produce stable, realistic account statements, consent metadata, and summaries.
  - Expand consented data history from 12 months to 24 months.
- AI responsibilities:
  - Unchanged; Gemini remains limited to receipt extraction in transaction upload flow.

### Updated Module
- `app/services/aa_synthetic_service.py`
  - `generate_synthetic_aa_data` now emits ~24 months (730 days) of transaction history.
  - Adds REBIT-style sections: `ConsentDetail` and `FIData`.
  - Preserves compatibility fields consumed by frontend (`FI`, `loanAccounts`, `analytics`).

### Data Contract Notes
- `consent.dataLifeDays` and metadata now align to 24-month history (`730`).
- Added explicit `meta.specProfile` marker (`REBIT-AA-like synthetic v1`) to make synthetic nature clear while preserving implementation realism.

## Stage 2B Addendum — CIBIL-like Score + Days-to-Zero UX (2026-03-26)

### Scope Check (against `context.md`)
- Limited to dashboard interpretation layer; no new backend endpoints and no AI-driven decision outputs.
- Replaced raw AA data display with deterministic financial indicators derived from stored consented AA history and live cash balance.

### Deterministic vs AI Separation Check
- Deterministic responsibilities:
  - Compute CIBIL-like score from fixed weighted factors (liquidity, cashflow ratio, stability, repayment behavior).
  - Compute Days-to-Zero from average daily inflow/outflow and current cash.
  - Recompute score/runway immediately on cash balance changes after inflow/outflow transaction saves.
- AI responsibilities:
  - Unchanged; Gemini remains strictly for receipt extraction.

### Updated Frontend Logic
- `frontend/src/components/Dashboard.jsx`
  - Added `calculateFinancialMetrics` deterministic computation.
  - Added user-facing score explanation panel toggled via info mark (`i`).
  - Added immediate local cash mutation after transaction success to keep metrics dynamic before backend refresh completes.
- `frontend/src/App.css`
  - Added minimal styles for score title row, info mark, score value, and explanation panel.

## Stage 2B Addendum — Most Recent Transactions Panel (2026-03-26)

### Scope Check (against `context.md`)
- Limited to dashboard UI behavior for transaction visibility.
- No backend API contract changes; uses existing manual/upload create responses.

### Deterministic vs AI Separation Check
- Deterministic responsibilities:
  - Every successful manual/upload transaction is appended to a recent list.
  - List is ordered newest-first and capped to latest 10 entries.
  - Recent list is persisted per business in local storage for continuity.
- AI responsibilities:
  - Unchanged; AI extraction only populates transaction fields for image uploads.

### Updated Frontend Logic
- `frontend/src/components/Dashboard.jsx`
  - Added `Most Recent Transactions` card on dashboard right side.
  - Added per-business local persistence key for recent transactions.
  - Added immediate list update after both manual and receipt-based saves.

## Stage 2B Addendum — View All + Obligation Risk Prioritization (2026-03-26)

### Scope Check (against `context.md`)
- Limited to deterministic dashboard logic over existing transaction and loan fields.
- No AI or backend decisioning endpoint introduced.

### Deterministic vs AI Separation Check
- Deterministic responsibilities:
  - Added `View All` toggle for recent transactions (newest-first, per-business persistence).
  - Added loan-obligation risk ranking using weighted factors:
    - due urgency,
    - interest rate,
    - late payment penalty,
    - estimated payable amount,
    - affordability relative to current cash.
  - Outputs ordered highest-risk-first with recommendation labels.
- AI responsibilities:
  - Unchanged; AI remains receipt extraction only.

### Updated Frontend Logic
- `frontend/src/components/Dashboard.jsx`
  - Added `calculateLoanRiskRanking` rule engine.
  - Replaced simple upcoming-loans list with `Obligation Risk Ranking` card.
  - Added `View All`/`View Recent` button for transaction list expansion.
- `frontend/src/App.css`
  - Added compact `btn-sm` utility for card-level actions.

### Explainability UX Add-on
- Added an `i` info icon on `Obligation Risk Ranking` card to display a user-friendly factor and weight breakdown of ranking logic.
- Updated info panel to show explicit mathematical formula and a dynamic worked example from the currently highest-risk loan.
- Refined both score/risk explainers into floating popovers (overlay) with readable formula blocks and spacing, avoiding layout shift when judges click `i`.

### Readability Redesign Add-on
- Refactored dashboard data cards for demo readability: larger container width, 12-column card layout, increased spacing, and stronger typographic hierarchy.
- Reworked risk and transaction entries from dense inline lines into structured item blocks (header/meta/action) with badges.
- Converted Days-to-Zero detail lines into metric tiles for fast scanning during judging.

## Stage 2B Addendum — Obligation Entry + Liquidity Guidance (2026-03-26)

### Scope Check (against `context.md`)
- Added deterministic obligation management in dashboard and backend profile updates.
- Extended existing loan object shape to support insurance-type obligations and payment terms.

### Deterministic vs AI Separation Check
- Deterministic responsibilities:
  - Add loan/insurance obligations from dashboard into `existing_loans`.
  - Rank obligations with actionable payment split guidance when cash is insufficient.
  - Recalculate Days-to-Zero using base outflow plus obligation daily load.
- AI responsibilities:
  - None; no AI involved in obligation planning logic.

### Updated Backend
- `app/schemas.py`
  - `LoanEntry` now supports: `obligation_type`, `late_payment_penalty_rate`, `emi_amount`.
  - Added `ObligationAppendRequest`.
- `app/main.py`
  - Added authenticated `POST /api/onboarding/{id}/obligations` to append obligation entries.

### Updated Frontend
- `frontend/src/components/Dashboard.jsx`
  - Added `Add Loan/Insurance` tab and submission flow.
  - Risk rule now outputs `suggestedPayNow`, `arrangeAmount`, and `deferAmount` with recommendation details.
  - Days-to-Zero now uses `adjustedDailyOutflow = avgDailyOutflow + obligationDailyLoad`.
- `frontend/src/App.css`
  - Added obligation form grid styling and reduced excessive whitespace for denser dashboard scanability.

### UX Refinement Add-on
- Insurance obligation form now uses insurance-specific fields (policy name, premium amount/cycle, last premium paid date, grace penalty) and maps deterministically into obligation model for ranking.
- `i` popovers now close on click-outside using anchor refs + global mousedown handler.
- Card stretch issue fixed by disabling grid item stretch (`align-items: start`) so shorter cards no longer grow to longest card height.

## Frontend Hotfix — Cash Persistence on Refresh (2026-03-26)

### Scope Check (against `context.md`)
- Limited to frontend state synchronization and profile refresh behavior.
- No backend contract changes required.

### Deterministic vs AI Separation Check
- Deterministic responsibilities:
  - Keep `current_cash_available` consistent across Dashboard local state, App state, and localStorage.
  - Avoid stale cached profile responses from overwriting newly updated cash values.

### Updated Frontend
- `frontend/src/App.jsx`
  - Passes `onProfileUpdate` callback into Dashboard to keep parent state in sync.
- `frontend/src/components/Dashboard.jsx`
  - Calls `onProfileUpdate` whenever local profile changes.
  - Fetches onboarding profile with cache-busting query and `cache: 'no-store'`.

## UI Addendum — Semantic Color Coding (2026-03-26)

### Scope Check (against `context.md`)
- Applied color-coding to existing UX states only; no business logic changes.

### Deterministic vs AI Separation Check
- Deterministic responsibilities:
  - Map risk, recommendation, score band, runway state, and transaction direction to fixed semantic color classes.

### Updated Frontend
- `frontend/src/components/Dashboard.jsx`
  - Added class mapping helpers for risk/urgency/type/status states.
- `frontend/src/App.css`
  - Added semantic class styles (`text-success`, `text-warning`, `text-danger`, risk/type pills, card accents, cash-health card states).

## Stage 2B Addendum — Inflow-Aware Payment Split + D2Z Projection (2026-03-26)

### Scope Check (against `context.md`)
- Extended deterministic dashboard analytics with historical inflow dependency.
- Added visualization only in frontend; no backend contract changes.

### Deterministic vs AI Separation Check
- Deterministic responsibilities:
  - Payment split now uses historical inflow support before due date:
    - reserve target,
    - pay-now,
    - arrange,
    - defer.
  - Days-to-Zero continues using historical inflow/outflow and now includes obligation load explicitly.
  - Historical + forecast cash trend chart uses AA transaction history and projected daily net.

### Updated Frontend
- `frontend/src/components/Dashboard.jsx`
  - Added formula terms in risk info popover and worked split values.
  - Added editable range controls (`History Days`, `Forecast Days`).
  - Added SVG chart for historical and forecast trend with contiguous timeline scaling.
- `frontend/src/App.css`
  - Positioned Days-to-Zero card below score/transactions (`grid-column: 6 / span 7`).
  - Added styling for controls, legend, and projection chart.

### Refinement Update
- Replaced linear forecast with historical-pattern forecast using recent daily cash movement cycle blended with weekday averages.
- Adjusted card layout to reduce white-space: CIBIL + Recent Transactions stacked in right column and Days-to-Zero restored to full-width row.

### Final Layout Fix
- Reworked dashboard into a strict two-column structure:
  - left: obligation risk list,
  - right stacked rail: CIBIL, recent transactions, days-to-zero.
- This removes row-height coupling and eliminates dead whitespace when one card is much taller than others.

## Auth Hotfix — Bcrypt Backend Failure + Long Password Safety (2026-03-26)

### Scope Check (against `context.md`)
- Limited to auth hashing internals in backend security helper.
- No API contract changes for onboarding/login endpoints.

### Deterministic vs AI Separation Check
- Deterministic responsibilities:
  - Password hashing and verification implementation reliability.
  - Runtime-safe handling for long passwords and backend compatibility.
- AI responsibilities:
  - None; no AI interaction in auth path.

### Updated Module
- `app/security.py`
  - Migrated password hashing scheme from `bcrypt` to `pbkdf2_sha256`.
  - Added guarded verification (`try/except`) to avoid auth route crashes if legacy hashes are malformed/incompatible.

### Rationale
- Resolves passlib+bcrypt backend mismatch (`bcrypt.__about__` attribute issue) and avoids bcrypt's 72-byte input limit crash path.

## Auth/Onboarding Hotfix — JSONB Date Serialization (2026-03-26)

### Scope Check (against `context.md`)
- Limited to onboarding payload serialization before DB persistence.
- No API schema changes and no frontend contract changes.

### Deterministic vs AI Separation Check
- Deterministic responsibilities:
  - Ensure `existing_loans` JSON data is fully JSON-serializable before insert.
  - Avoid runtime DB commit failures from Python `date` objects.
- AI responsibilities:
  - None.

### Updated Module
- `app/main.py`
  - Updated onboarding payload conversion to `payload.model_dump(mode="json", ...)`.

### Rationale
- Prevents `TypeError: Object of type date is not JSON serializable` when loan schedule dates are present.

## Auth Hotfix — Stable JWT Secret Across Reloads (2026-03-26)

### Scope Check (against `context.md`)
- Limited to JWT signing key initialization in backend auth helper.
- No endpoint contract or frontend contract changes.

### Deterministic vs AI Separation Check
- Deterministic responsibilities:
  - Keep token verification stable across development server reloads.
  - Avoid unintended 401s caused by runtime secret rotation.
- AI responsibilities:
  - None.

### Updated Module
- `app/security.py`
  - Replaced per-process random fallback JWT secret with stable fallback value when `JWT_SECRET_KEY` env var is absent.

### Rationale
- FastAPI `--reload` restarts process state; random fallback secret invalidated previously issued tokens and caused recurring `401 Unauthorized` on authenticated routes like intelligent insight.

## Stage 2C — Intelligent Insight Toggle + Scraper-Driven AI Re-ranking (2026-03-26)

### Scope Check (against `context.md`)
- Integrated existing `news_updates` scraper pipeline into main app decision view without changing scraper internals.
- Added one authenticated backend endpoint and focused dashboard UX updates for optional AI overlay.
- Preserved existing deterministic obligation ranking path as default/fallback.

### Deterministic vs AI Separation Check
- Deterministic responsibilities:
  - Auth/profile ownership validation for intelligent insight endpoint.
  - Endpoint enable/disable behavior and fallback response structure.
  - Existing deterministic obligation ranking remains available when toggle is OFF.
- AI responsibilities:
  - Extract important insights from scraped news signals.
  - Re-rank obligations and suggest pay/arrange/defer amounts with reasoning.
- Boundary:
  - AI mode is explicit and user-controlled via `Intelligent Insight` toggle.
  - If AI output is unavailable, service fallback ranking still returns actionable structured output.

### Updated Backend
- `app/services/gemini_service.py`
  - Exposed shared constants `GEMINI_API_KEY` and `GEMINI_MODEL_NAME` for reuse across app AI features.
- `app/services/intelligent_insight_service.py`
  - New integration service to:
    - extract business keywords,
    - run scraper coordinator pipeline,
    - call Gemini for important-insight extraction and obligation re-ranking,
    - return structured `ai_ranking` + `overall_reasoning` with deterministic fallback.
- `app/schemas.py`
  - Added `IntelligentInsightRequest(enabled: bool = True)`.
- `app/main.py`
  - Added authenticated `POST /api/onboarding/{id}/intelligent-insight` endpoint.

### Updated Frontend
- `frontend/src/components/Dashboard.jsx`
  - Added red/green cylindrical `Intelligent Insight` toggle in obligation risk card.
  - Calls intelligent insight endpoint when enabled.
  - Displays AI ranking, pay/arrange/defer splits, important insights, and overall reasoning.
  - Keeps deterministic ranking UI when toggle is disabled.
- `frontend/src/App.css`
  - Added minimal cylindrical toggle state styles (`on` green, `off` red).

### Resilience Update
- `app/services/intelligent_insight_service.py`
  - If scraper fails specifically due to missing location identification, service retries scraper with explicit global-location context.
  - This enables worldwide/macroeconomic news retrieval without modifying scraper internals.

## Frontend Overhaul — Fintech-Style UX/UI Refresh (2026-03-26)

### Scope Check (against `context.md`)
- Limited to `frontend/` visual and interaction layer only.
- No backend endpoint contracts, schema contracts, or data payload shapes were changed.
- Preserved existing app flow: Login → Onboarding → Dashboard.

### Deterministic vs AI Separation Check
- Deterministic responsibilities:
  - Component layout hierarchy, spacing, typography, responsive breakpoints, form grouping, and status-state styling.
  - Existing transaction, obligation, and score rendering logic remains deterministic and unchanged.
- AI responsibilities:
  - Unchanged; AI remains only where already integrated (receipt extraction and optional intelligent insight ranking).

### Updated Frontend Modules
- `frontend/src/App.css`
  - Replaced legacy styling with cohesive design tokens and fintech-style visual system.
  - Improved card hierarchy, button treatments, popover readability, and dashboard section clarity.
  - Added stronger mobile responsiveness for auth, onboarding, dashboard action rails, and grid cards.
- `frontend/src/index.css`
  - Refined global typography rendering and base background/theme setup.
- `frontend/src/components/Login.jsx`
  - Updated product copy and auth framing for cleaner first-screen UX.
- `frontend/src/components/OnboardingForm.jsx`
  - Restructured onboarding fields into responsive grouped sections while preserving API payload behavior.
- `frontend/src/components/Dashboard.jsx`
  - Updated top-level dashboard copy and button labeling for clearer user intent without altering business logic.

### Validation
- Frontend production build succeeds via `npm run build` in `frontend/`.
