# API reference

Interactive docs (Swagger UI): `http://localhost:8000/docs` · ReDoc: `/redoc` · OpenAPI JSON: `/openapi.json`

All endpoints except `/api/health`, `/api/auth/register` and `/api/auth/login` require `Authorization: Bearer <token>`.

Errors: `401` bad/expired token · `404` not found (also for other users' data) · `422` invalid input · `503` AI feature requested but `ANTHROPIC_API_KEY` is not set · `502` the LLM provider call failed.

| Method | Path | Summary |
|---|---|---|
| POST | `/api/agents/full-analysis` | Full Analysis |
| POST | `/api/ats/check` | Ats Check |
| GET | `/api/ats/history` | Ats History |
| POST | `/api/auth/change-password` | Change Password |
| POST | `/api/auth/login` | Login |
| GET | `/api/auth/me` | Me |
| PATCH | `/api/auth/me` | Update Me |
| POST | `/api/auth/register` | Register |
| POST | `/api/builder/generate` | Builder Generate |
| POST | `/api/builder/improve` | Builder Improve |
| POST | `/api/builder/pdf` | Builder Pdf |
| POST | `/api/chat` | Chat |
| POST | `/api/cover-letter/generate` | Cover Generate |
| POST | `/api/cover-letter/pdf` | Cover Pdf |
| POST | `/api/github/analyze` | Github Analyze |
| GET | `/api/github/latest` | Github Latest |
| GET | `/api/health` | Health |
| GET | `/api/interview` | Interview List |
| POST | `/api/interview/start` | Interview Start |
| GET | `/api/interview/{sid}` | Interview Get |
| POST | `/api/interview/{sid}/answer` | Interview Answer |
| POST | `/api/interview/{sid}/finish` | Interview Finish |
| GET | `/api/job-descriptions` | List Jds |
| POST | `/api/job-descriptions` | Create Jd |
| DELETE | `/api/job-descriptions/{jd_id}` | Delete Jd |
| GET | `/api/jobs/recommend` | Recommend Jobs |
| GET | `/api/reports` | Report List |
| POST | `/api/reports/generate` | Report Generate |
| GET | `/api/reports/{rid}` | Report Get |
| DELETE | `/api/reports/{rid}` | Report Delete |
| GET | `/api/reports/{rid}/pdf` | Report Pdf |
| GET | `/api/resumes` | List Resumes |
| POST | `/api/resumes` | Upload Resume |
| GET | `/api/resumes/{resume_id}` | Get Resume |
| DELETE | `/api/resumes/{resume_id}` | Delete Resume |
| GET | `/api/roadmap` | List Roadmaps |
| POST | `/api/roadmap/generate` | Generate Roadmap |
| GET | `/api/roadmap/{rid}` | Get Roadmap |
| DELETE | `/api/roadmap/{rid}` | Delete Roadmap |
| PATCH | `/api/roadmap/{rid}/progress` | Roadmap Progress |
| POST | `/api/skills/gap` | Skill Gap |
| GET | `/api/skills/gap/latest` | Latest Gap |
| GET | `/api/skills/roles` | Roles |
| GET | `/api/tracker` | Tracker List |
| POST | `/api/tracker` | Tracker Create |
| GET | `/api/tracker/reminders` | Tracker Reminders |
| GET | `/api/tracker/stats` | Tracker Stats |
| PATCH | `/api/tracker/{aid}` | Tracker Update |
| DELETE | `/api/tracker/{aid}` | Tracker Delete |
