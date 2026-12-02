# Testing report

Environment: Python 3.13, Node 22, headless Google Chrome. Date: 2026-12-02.

## 1. Backend — `pytest` (25 tests, all passing)

Run with an isolated SQLite DB and **no** LLM key.

| Area | What is verified |
|---|---|
| Auth | register/login, duplicate email (409), weak password (422), bad token (401), profile update/validation, wrong current password, bcrypt hash stored |
| Resume upload | PDF and DOCX parse; name/email/phone/links, skills (incl. C++/C#/Node.js/.NET edge cases, no false positives for `C`/`R`/`Java` in `JavaScript`), sections; rejects wrong extension, empty, oversize, fake-PDF magic bytes, corrupt file; auth required |
| Isolation | another user cannot read/delete a resume (404) |
| ATS | score equals sum of components; matched/missing skills correct; relevant JD scores > irrelevant JD by >15 pts; no AI text appears without a key; short JD rejected |
| Skill gap | role and JD modes, priority ordering, resources present, unknown role → 422 (not 500) |
| Jobs | demo listings labelled; sorted by match; filters (type, level, location, salary); live source degrades gracefully offline |
| Roadmap | 30/60/90 produce exactly N sequential days and ⌈N/7⌉ weeks; progress toggling; invalid task/duration rejected |
| LLM features without key | interview, builder, improver, cover letter, chat → **503** naming `ANTHROPIC_API_KEY` |
| LLM features with stub model | interview start → answer → finish (score arithmetic, 409 after finish, bad index/empty answer rejected); chat personalised with skills; resume builder → PDF |
| GitHub | mocked HTTP transport: language counts, README quality, suggestions, score, 404 user, 429 rate limit, invalid username |
| Tracker | CRUD, status validation, auto applied-date, stats/rates, overdue reminders |
| LangGraph | full workflow order, conditional skipping, LLM agents fail gracefully while the rest complete, unknown agent → 422 |
| Reports | assembled from stored data, PDF generated, missing-resume → 400 |

## 2. Frontend

- `npm run build` succeeds (649 modules).
- **Headless-browser smoke test** (Playwright + Chrome) against live backend + Vite dev server:
  register through the UI → upload a PDF resume → parsed profile shown → ATS check → roadmap generate + tick a task (progress persisted) → add tracker entry → open all 14 app pages in light **and** dark mode → open mobile (390 px) menu → auth guard redirects logged-out users.
  Zero JavaScript errors apart from a favicon 404.
- Bug found and fixed by this test: Chatbot page crashed on load (a `useEffect` returned a non-function).

## 3. Not tested (be aware)
- Live Anthropic API calls (no key in the build environment) — only stubbed.
- Live Remotive and GitHub APIs (sandbox has no general internet) — GitHub tested via mock transport; Remotive failure path tested.
- Voice interview (requires a real microphone/Chrome speech service).
- PostgreSQL (tests use SQLite; models use portable SQLAlchemy `JSON`).
- Docker build/compose (Docker not available in the build environment).
- Load, accessibility audit, cross-browser beyond Chrome.
