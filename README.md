# CareerAI — AI Career Automation & Agentic AI Platform

A full-stack platform for students, freshers and job seekers: resume analysis, ATS scoring, skill-gap analysis, job matching,
30/60/90-day roadmaps, AI mock interviews (with voice), resume builder, cover letters, GitHub analysis, job tracking, a career
chatbot and downloadable reports — coordinated by **10 LangGraph agents**.

**Stack:** React 18 + Vite + Tailwind · FastAPI · SQLAlchemy (SQLite dev / PostgreSQL prod) · LangGraph · Anthropic API ·
PyMuPDF/pdfplumber/python-docx · ReportLab · Docker.

> **Built from scratch.** No existing project ZIP was received, so this is a new codebase (nothing was modified or removed).

---

## Quick start (local)

**Backend** (Python 3.11+)
```bash
cd backend
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                   # then edit: SECRET_KEY, ANTHROPIC_API_KEY
uvicorn app.main:app --reload --port 8000              # API docs: http://localhost:8000/docs
```

**Frontend** (Node 18+)
```bash
cd frontend
npm install
npm run dev                                            # http://localhost:5173 (proxies /api -> :8000)
```

**Docker (PostgreSQL + backend + nginx frontend)**
```bash
cp backend/.env.example backend/.env                   # set SECRET_KEY and ANTHROPIC_API_KEY
docker compose up --build                              # app: http://localhost:8080
```

**Tests**
```bash
cd backend && pytest -q
```

## What works without an API key vs. with one

| Works with **no** key (deterministic Python) | Needs `ANTHROPIC_API_KEY` |
|---|---|
| Register/login, profile, PDF/DOCX parsing, resume quality analysis | Mock interview question generation + answer evaluation |
| ATS score with full breakdown, missing keywords/skills | Resume Builder (AI rewrite) and bullet/summary improver |
| Skill gap (JD or target role) with learning resources | Cover letter generator |
| Job matching/filtering (demo data + optional live Remotive) | Career chatbot |
| 30/60/90-day roadmap (rule-based schedule) + progress tracking | LLM refinement of parsed resume, AI insights, AI ATS tips, AI task wording |
| GitHub analyzer, job tracker + reminders, reports + PDF | |

With no key, AI endpoints return **HTTP 503** with a clear message and the UI says so. **There are no canned/fake AI answers anywhere.**

## Architecture

```
React (Vite, Tailwind) ──/api──▶ FastAPI routers ──▶ services (pure Python) ─┐
                                      │                                       ├─▶ SQLAlchemy ─▶ SQLite/PostgreSQL
                                      └──▶ LangGraph agents ──▶ LLM (optional)┘
```

```
backend/app/
  main.py config.py database.py models.py security.py
  routers/   auth resumes analysis career content common
  services/  parser ats skills gap jobs github ai llm report pdf_export
  agents/    state.py nodes.py graph.py        # LangGraph
backend/tests/  conftest.py test_api.py
frontend/src/   api.js context.jsx components/ pages/ (16 pages)
docs/           API.md  TESTING.md
```

### The agents (LangGraph, `backend/app/agents`)

Shared state: `CareerState` (TypedDict with reducers for `completed`, `errors`, `warnings`).
Each agent declares required inputs, validates them, returns structured results, and **never raises** — failures are recorded in `state["errors"]` and the workflow continues.

| # | Agent | Input → Output | Uses LLM? |
|---|---|---|---|
| 1 | Resume Parser | resume text → candidate profile + quality | Optional refinement/insights |
| 2 | ATS Analysis | resume + JD → explainable score, gaps | Optional extra tips |
| 3 | Skill Analysis | profile + JD/role → prioritised gap + resources | No |
| 4 | Job Recommendation | skills → ranked jobs (demo/live) | No |
| 5 | Career Roadmap | gap + 30/60/90 → daily plan | Optional task wording |
| 6 | Interview Preparation | role → questions | **Yes** |
| 7 | Resume Builder | profile (+JD) → structured resume | **Yes** |
| 8 | GitHub Analysis | username → portfolio analysis | No |
| 9 | Cover Letter | profile + JD → draft | **Yes** |
| 10 | Report Generation | state → consolidated report | No |

`POST /api/agents/full-analysis` runs the graph (conditional edges skip agents you didn't request; inputs missing → recorded error, not a crash).
The individual REST endpoints call the **same agent functions**, so there is one implementation of each capability.
Repeatable calculations (ATS scoring, matching, scheduling, interview score) are plain Python by design.

### ATS score (estimate, fully explainable)
50 pts keyword/skill match · 20 pts semantic similarity (sentence-transformers if installed, otherwise TF-IDF cosine) · 15 pts section completeness · 15 pts formatting/content. The API returns every component so the UI can show exactly how the score was built. Real ATS products use proprietary logic, so treat it as guidance.

## Security
- JWT auth, bcrypt password hashing, per-user data isolation (other users' rows return 404).
- API keys only in backend env; the frontend never sees them.
- Uploads validated (extension, size, magic bytes); parser errors return 422; no OCR/scans.
- Prompts/resume text are never logged; unhandled errors return a generic 500.
- **No external actions without the user:** the platform never submits applications or sends email. Cover letters/resumes are drafts to download; reminders are in-app only.
- Production checklist: set a strong `SECRET_KEY`, use PostgreSQL, restrict `CORS_ORIGINS`, serve over HTTPS, add rate limiting (e.g. a reverse proxy) and Alembic migrations (tables are auto-created for convenience).

## Feature status

| Module | Status |
|---|---|
| 1 Resume Analyzer | ✅ Done (rule-based extraction; LLM refinement when key set) |
| 2 ATS Checker | ✅ Done |
| 3 Job Recommendations | ✅ Done — **built-in listings are labelled DEMO**; live remote jobs via Remotive API are optional. No salary/location data for live jobs beyond what Remotive provides |
| 4 Skill Gap | ✅ Done (curated skill taxonomy of ~100 skills, 10 role profiles) |
| 5 Roadmap 30/60/90 | ✅ Done (rule-based schedule; optional LLM wording) |
| 6 Mock Interview | ✅ Done, **needs API key**; voice via browser Web Speech API (Chrome/Edge) |
| 7 Resume Builder | ✅ Done, needs API key; PDF export works without one |
| 8 GitHub Analyzer | ✅ Done (README quality judged by length only) |
| 9 Cover Letter | ✅ Done, needs API key |
| 10 Job Tracker | ✅ Done |
| 11 Chatbot | ✅ Done, needs API key |
| 12 Career Report | ✅ Done (PDF) |
| LangGraph agents | ✅ 10 agents, tested without LLM; LLM branches verified with a stubbed model |

**Known limitations / pending**
- LLM-backed paths were exercised with a stubbed model in tests; they have **not** been run against the live Anthropic API in this build environment (no key available). Try them with your key and report issues.
- spaCy and sentence-transformers are *optional* (heavy downloads): sentence-transformers is auto-used if installed; spaCy is not wired in — skills use a curated taxonomy plus regex.
- No OCR for scanned resumes, no email sending, no automatic job applying (by design).
- No Alembic migrations, rate limiting or refresh tokens yet; single-language UI.
- Single-page bundle ~630 kB (code-splitting would help).
