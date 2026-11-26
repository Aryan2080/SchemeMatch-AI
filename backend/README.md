# SchemeMatch — Beneficiary Clustering & Government Scheme Matching
### AI-Powered Government Financial-Assistance Discovery Platform for Marginalized Entrepreneurs

[![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-009688.svg?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.13-blue.svg?logo=python&logoColor=white)](https://www.python.org/)
[![React](https://img.shields.io/badge/React-18.2-61DAFB.svg?logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.2-3178C6.svg?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Tailwind CSS](https://img.shields.io/badge/TailwindCSS-3.4-38B2AC.svg?logo=tailwind-css&logoColor=white)](https://tailwindcss.com/)
[![License](https://img.shields.io/badge/License-Academic%20MVP-green.svg)]()

---

## 1. Project Overview & Division of Responsibilities

Many small business owners, artisans, and marginalized entrepreneurs in India remain unaware of the government subsidies, credit lines, and grants available to them. 
**SchemeMatch** solves this by unifying two connected technical streams:

```
┌────────────────────────────────────────────────────────────────────────┐
│                        SCHEMEMATCH PLATFORM                            │
├───────────────────────────────────┬────────────────────────────────────┤
│   STAGE 1 — Member 1              │   STAGE 2 — Member 2 (This Layer)  │
│   Data Science & Machine Learning │   Scheme Intelligence & Application│
├───────────────────────────────────┼────────────────────────────────────┤
│ • ASUSE 2025 survey data analysis │ • Verified Scheme Knowledge Base   │
│ • Exploratory Data Analysis (EDA) │ • 18 Central & State Schemes       │
│ • Numerical CORE6 feature eng.    │ • Deterministic 3-State Rule Engine│
│ • Unsupervised Clustering         │ • FastAPI Backend & PostgreSQL     │
│ • Enterprise profile archetypes   │ • React 18 TypeScript Frontend     │
│ • Segment interpretation          │ • DPDP 2025 Compliance & Security  │
└───────────────────────────────────┴────────────────────────────────────┘
```

> **Mandatory Non-Interference Guarantee**:
> Machine learning cluster labels provide peer context only. A cluster label is **never** treated as proof of legal eligibility. Statutory qualification is decided strictly by verified scheme conditions evaluated by the deterministic rule engine.

---

## 2. Key Member 2 Features

1. **Authoritative Scheme Knowledge Base**:
   - **18 verified schemes** covering Central and State Government programmes (PMEGP, MUDRA Shishu/Kishore/Tarun, Stand-Up India, PM Vishwakarma, PM SVANidhi, PMFME, CGTMSE, MSME ZED, SISFS, DAY-NRLM, NSSH, Punjab IBDP, Maharashtra PSI, etc.).
   - Traceable official ministerial sources, application links, document checklists, and benefit ceilings.
2. **Deterministic Three-State Rule Engine**:
   - Zero `eval()`; safe operator dispatch (`EQ`, `GT`, `GTE`, `LTE`, `BETWEEN`, `IN`, `IS_TRUE`).
   - Distinguishes **`ELIGIBLE`**, **`INELIGIBLE`**, and **`NEEDS_VERIFICATION`**.
   - Missing profile values evaluate strictly to `UNKNOWN`, generating an actionable missing-items checklist.
   - Criterion-by-criterion explanation table linking directly to official guideline clauses.
3. **Member 1 Contract Ingestion Adapter**:
   - Consumes approved ASUSE 2025 Numerical CORE6 features, Categoricals, and Cluster metadata via `/api/integration/member1/ingest`.
   - Immutable versioning (`EnterpriseProfileVersion`) preserving all historical data without touching raw datasets.
4. **Interactive React 18 TypeScript Web App**:
   - 1-click loading of 5 benchmark synthetic enterprise cases.
   - Traffic-light eligibility badges, priority-ranked recommendations, and detailed breakdown modal.
   - Searchable scheme catalogue with level, category, and keyword filters.
   - Interactive Rule Sandbox allowing administrators to test AST operators live.

---

## 3. Directory Structure

```
schemematch/
├── backend/
│   ├── app/
│   │   ├── api/             # FastAPI REST endpoints (auth, schemes, eligibility, integration, admin)
│   │   ├── models/          # SQLAlchemy 2.0 ORM models (12 normalized tables)
│   │   ├── rules/           # Deterministic rule engine, AST operators, 3-state evaluator
│   │   ├── schemas/         # Pydantic v2 schemas and validation models
│   │   ├── seed/            # 18 verified schemes, statutory rules, synthetic profiles
│   │   ├── services/        # Business logic (SchemeService, EligibilityService, Member1Adapter)
│   │   ├── config.py        # Settings and environment configuration
│   │   ├── database.py      # Engine, session, and declarative Base
│   │   ├── main.py          # FastAPI application entrypoint with automatic startup seeder
│   │   └── security.py      # Native bcrypt hashing & JWT tokens
│   ├── tests/               # Pytest suite for rule engine, evaluator, schemes, and contract
│   ├── requirements.txt     # Python backend dependencies
│   └── run.py               # Uvicorn startup launcher
├── frontend/
│   ├── src/
│   │   ├── components/      # Header, Footer, EligibilityBadge, CriterionExplanationModal
│   │   ├── pages/           # Landing, EligibilityMatching, SchemeDiscovery, Member1Hub, Admin
│   │   ├── services/        # API client and high-fidelity mock data fallback
│   │   ├── types/           # TypeScript data interfaces
│   │   ├── App.tsx          # Navigation router
│   │   └── main.tsx         # Root React entrypoint
│   ├── package.json         # NPM scripts and dependencies (React 18, Vite, Tailwind CSS)
│   ├── tailwind.config.js   # Tailwind design tokens
│   └── vite.config.ts       # Vite configuration with /api backend proxy
├── docs/                    # Complete Member 2 documentation suite
│   ├── SCHEME_RESEARCH_METHODOLOGY.md
│   ├── SCHEME_DATA_DICTIONARY.md
│   ├── ELIGIBILITY_RULE_SPECIFICATION.md
│   ├── MEMBER1_INTEGRATION_CONTRACT.md
│   ├── BACKEND_ARCHITECTURE.md
│   └── TEST_REPORT.md
└── README.md                # This project document
```

---

## 4. Quickstart Setup & Run Guide

### 4.1 Prerequisites
- **Python 3.11+** or **Python 3.13**
- **Node.js v18+** or **v20+** and **npm**

### 4.2 Backend Setup & Execution
Open a terminal in `backend/`:

```bash
# 1. Navigate to backend directory
cd backend

# 2. Activate virtual environment (or create one: python -m venv .venv)
# On Windows:
.venv\Scripts\activate
# On Linux/macOS:
source .venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Start the FastAPI server
python run.py
```
The backend starts at `http://127.0.0.1:8000`.
- Interactive Swagger OpenAPI Docs: `http://127.0.0.1:8000/api/docs`
- Redoc Documentation: `http://127.0.0.1:8000/api/redoc`

*Note: On initial startup, the database automatically initializes and seeds all 18 schemes, rules, and synthetic test cases.*

### 4.3 Default Login Credentials
- **Administrator**: `admin@schemematch.gov.in` / `Admin@12345`
- **Demo Applicant**: `demo@schemematch.gov.in` / `Demo@12345`

### 4.4 Frontend Setup & Execution
Open a second terminal in `frontend/`:

```bash
# 1. Navigate to frontend directory
cd frontend

# 2. Install NPM dependencies (if not already installed)
npm install

# 3. Launch Vite dev server
npm run dev
```
Open `http://localhost:5173` in your browser.

---

## 5. Demonstrating the 5 Benchmark Cases in the Web UI

Go to the **Scheme Recommendations** tab in the web interface and toggle between the 5 pre-loaded scenarios:

1. **Scenario 1: Punjab Rural Agro-Food Micro Processing (Manpreet Kaur)**
   - Demonstrates **`ELIGIBLE`** status for PMFME (35% food processing subsidy), PMEGP (greenfield manufacturing), and Punjab State IBDP scheme.
   - Demonstrates **`NEEDS_VERIFICATION`** for Stand-Up India (requires no-default undertaking).
2. **Scenario 2: Urban Maharashtra Machine Shop (Rahul Deshmukh)**
   - Demonstrates **`ELIGIBLE`** for Maharashtra PSI (5% interest subsidy) and MUDRA Tarun (₹8L expansion).
   - Demonstrates **`INELIGIBLE`** for PMEGP (because it is an existing unit, not a greenfield).
3. **Scenario 3: Varanasi Handloom Silk Weaver (Mohammad Rizwan)**
   - Demonstrates **`ELIGIBLE`** for PM Vishwakarma (traditional artisan toolkit and 5% credit).
4. **Scenario 4: Urban Street Food Vendor (Ramesh Kumar Gupta)**
   - Demonstrates **`ELIGIBLE`** for PM SVANidhi (₹10,000 - ₹50,000 micro working capital).
5. **Scenario 5: Early Stage Tech Startup (Sneha Reddy)**
   - Demonstrates **`NEEDS_VERIFICATION`** across multiple schemes due to unverified applicant age and missing DPIIT recognition certificate.

Click **"View Rule Breakdown"** on any card to inspect the criterion-by-criterion explanation table, actual vs expected values, and official guideline citations!

---

## 6. Testing

Run backend tests using Pytest:
```bash
cd backend
pytest tests/ -v
```

Test the frontend build:
```bash
cd frontend
npm run build
```

---

## 7. Compliance & Standards
- **DPDP Rules 2025**: Strictly handles enterprise and applicant demographic data without secondary tracking or unapproved inferences.
- **Explainable AI Guidelines**: Replaces opaque black-box recommendations with deterministic criterion-by-criterion statutory explanations.
