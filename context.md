# Project Context: Smart Financial Decision Engine

## 1. Problem Statement & Challenge
* Small businesses often make financial decisions based solely on their current bank balance, lacking a clear view of upcoming obligations and trade-offs[cite: 4].
* This results in avoidable cash shortfalls, delayed payments, and reactive decision-making[cite: 4].
* The challenge is to build a semi-autonomous, deterministic system that identifies when obligations cannot be met with existing liquidity[cite: 4].
* The system must suggest the most appropriate next steps with clear, actionable reasoning[cite: 4].

## 2. Core Principles & System Constraints
* **Deterministic Logic:** The system must engage in a deterministic decision engine for financial planning[cite: 1, 4]. There should be no stochastic (AI-hallucinated) outputs in final decisions[cite: 1].
* **Separation of Concerns:** Strict separation between AI-assisted data extraction and the rule-based decision logic[cite: 1, 3, 4].
* **Actionable Outputs:** Decisions must be correct, actionable (e.g., rescheduling payments), and provide a clear chain-of-thought justification understandable by non-technical users[cite: 3, 4].

## 3. Tech Stack
* **Backend:** Python (FastAPI), PostgreSQL.
* **Frontend:** React (Out of scope for initial backend phases).

## 4. Key Features
* **Core:** Multi-modal data ingestion (PDF, images, mock API) normalized into structured data[cite: 3, 4].
* **Core:** Day-to-zero prediction and conflict detection (when obligations > liquidity)[cite: 3, 4].
* **Core:** Deterministic obligation prioritization based on penalty severity, flexibility, and strategic importance[cite: 1, 3, 4].
* **Extended:** Business context inference, financial safety scoring (CIBIL-like), inflation-aware advisory, and a scheme recommendation engine[cite: 3].

## 5. Architecture Flow
* **Input & Extraction:** Uploads (PDF/Images) or Mock APIs go through an LLM extraction layer ONLY for OCR, semantic parsing, and normalization into a standard schema[cite: 1].
* **Context & Storage:** Builds a business profile (sector, domain, revenue patterns) and stores all entities in a structured database[cite: 1].
* **State & Conflict Engine:** Generates a cash flow timeline, calculates "Day-to-zero", and detects liquidity conflicts[cite: 1].
* **Planning Engine (Deterministic):** Ranks priorities, allocates budgets, and outputs a payment schedule and deferral strategies[cite: 1].
* **AI Insight & Action Layer:** Adds non-deterministic advisory insights (news, schemes) and formats the final deterministic actions into explainable step-by-step reasoning[cite: 1].

## 6. Data Models
* **Core Entities:** BusinessContext, Transaction, Obligation, Receivable, FinancialState, ObligationScore, DecisionPlan[cite: 2].
* **External Entities:** InflationSignal, Scheme[cite: 2].