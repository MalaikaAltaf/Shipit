# ShipIt — Full-Cycle Junior Backend Engineer Simulator

ShipIt is a cloud-native training platform that simulates the real day-to-day workflow of a junior backend software engineer: receiving an ambiguous Jira-style ticket, clarifying hidden requirements with a stateful AI Product Manager, coding and running tests directly in an in-browser Monaco IDE backed by isolated cloud sandboxes, and receiving automated behavioral `pytest` grading, auto-extracted OpenAPI contract audits, and line-anchored Senior Engineer PR reviews.

## Highlights (v4.0 — Cloud-Only, $0 Free-Tier Architecture)

- **5 Realistic Junior Backend Tracks:** Curated scenarios across **API Design**, **Bugfix & Async**, **Database Integrity**, **Security (IDOR)**, and **Refactoring**.
- **Dynamic AI Ticket Generator + Automated Verification Gate:** Generate brand-new tickets on demand by choosing Domain, Track, and Difficulty. Every generated scenario is automatically verified in a **Modal Cloud Sandbox** (`reference_solution` must pass 100% of hidden tests; `starter_code` must fail ≥ 1 test) before it is ever assigned.
- **Stateful AI Product Manager + Ambiguity Discovery Scoring:** Powered by **Google Gemini (`gemini-3.5-flash-lite`)** with structured JSON outputs. Tracks which hidden requirements the engineer uncovered before coding and includes progressive junior-friendly clarification hints.
- **Isolated Cloud Code Execution (Modal Sandboxes):** Untrusted FastAPI submissions execute inside ephemeral, network-blocked (`block_network=True`) Modal containers with strict CPU, RAM, and timeout limits — automatically extracting `app.openapi()`, running hidden `pytest` acceptance suites, and running `ruff`, `bandit`, and `radon`.
- **In-Browser Monaco Editor + Cloud Dry-Run:** Starter code is pre-loaded in VS Code's Monaco Editor with a **Run Public Tests** button (zero local setup or manual OpenAPI JSON pasting required).
- **AI Senior Engineer PR Review & Skill Profile:** Combines static analysis and test results into mentorship-style, line-anchored PR comments (`blocker`, `suggestion`, `nit`) and tracks scores across Behavioral Tests, Requirements Discovery, API Design, and Code Quality.

## Cloud-Only Tech Stack ($0 / No Credit Card Required)

| Layer | Technology |
|---|---|
| **Frontend** | React 19, Vite, React Router, Monaco Editor (`@monaco-editor/react`), Axios |
| **Backend API** | Python 3.11+, FastAPI, SQLAlchemy 2.0, Alembic, JWT + bcrypt |
| **Database** | Neon Serverless PostgreSQL |
| **Cloud Sandbox** | Modal Sandboxes (`block_network=True`, `pytest`, `ruff`, `bandit`, `radon`) |
| **AI Engine** | Google Gemini API (`google-genai`, `gemini-3.5-flash-lite`) |
| **Async Queue** | Upstash QStash (signed webhooks + Postgres `SELECT ... FOR UPDATE` idempotency) |
| **Deployment** | Render Blueprint (`render.yaml`) + Vercel / Render Static Site |

## Local Development Setup

### 1. Backend

Create `.env.local` in the project root:

```env
DATABASE_URL=postgresql://user:password@host/database
JWT_SECRET_KEY=replace-with-a-long-random-value
QSTASH_URL=
QSTASH_TOKEN=
QSTASH_CURRENT_SIGNING_KEY=
QSTASH_NEXT_SIGNING_KEY=
APP_BASE_URL=
GEMINI_API_KEY=your-google-ai-studio-key
GEMINI_MODEL=gemini-3.5-flash-lite
MODAL_TOKEN_ID=ak-...
MODAL_TOKEN_SECRET=as-...
```

Install dependencies and apply migrations:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
alembic upgrade head
uvicorn main:app --reload --port 8000
```

### 2. Frontend

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

## Verification Commands

```powershell
# Backend tests
.\venv\Scripts\python.exe -m unittest discover -s tests -v

# Frontend lint & production build
cd frontend
npm run lint
npm run build
```
