from unittest.mock import patch

import httpx

from .conftest import JD_TEXT, RESUME_TEXT, make_docx, make_pdf


# ----------------------------------------------------------------- health / auth
def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json()["llm_configured"] is False


def test_auth_flow(client, auth):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer junk"}).status_code == 401
    me = client.get("/api/auth/me", headers=auth).json()
    assert me["email"] == "priya@example.com"
    assert client.post("/api/auth/register", json={"email": "PRIYA@example.com", "password": "Passw0rd!123"}).status_code == 409
    assert client.post("/api/auth/register", json={"email": "x@example.com", "password": "short"}).status_code == 422
    assert client.post("/api/auth/login", json={"email": "priya@example.com", "password": "wrong-password"}).status_code == 401
    ok = client.post("/api/auth/login", json={"email": "priya@example.com", "password": "Passw0rd!123"})
    assert ok.status_code == 200 and "access_token" in ok.json()
    upd = client.patch("/api/auth/me", headers=auth, json={"target_role": "Backend Developer", "location": "Bengaluru"})
    assert upd.json()["target_role"] == "Backend Developer"
    assert client.patch("/api/auth/me", headers=auth, json={"experience_level": "wizard"}).status_code == 422
    bad = client.post("/api/auth/change-password", headers=auth, json={"current_password": "nope", "new_password": "Another123!"})
    assert bad.status_code == 400


def test_password_not_stored_plain(client, auth):
    from app.database import SessionLocal
    from app.models import User

    with SessionLocal() as db:
        u = db.query(User).filter_by(email="priya@example.com").one()
        assert u.hashed_password.startswith("$2") and "Passw0rd" not in u.hashed_password


# ----------------------------------------------------------------- resumes
def test_resume_upload_and_parse(resume):
    p = resume["profile"]
    assert p["name"] == "Priya Sharma"
    assert p["email"] == "priya.sharma@example.com"
    assert {"Python", "SQL", "Docker", "Flask", "scikit-learn", "Pandas"} <= set(p["skills"])
    assert "AWS" in p["skills"]
    assert p["education"] and p["experience"] and p["projects"] and p["certifications"]
    assert any("github.com/priyasharma" in l for l in p["links"])
    q = resume["quality"]
    assert 0 <= q["quality_score"] <= 100 and q["strengths"] and "weaknesses" in q


def test_docx_upload(client, auth):
    r = client.post("/api/resumes", headers=auth, files={"file": ("cv.docx", make_docx(RESUME_TEXT), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")})
    assert r.status_code == 201 and "Python" in r.json()["profile"]["skills"]


def test_upload_validation(client, auth):
    h = auth
    assert client.post("/api/resumes", headers=h, files={"file": ("a.txt", b"hello world" * 10, "text/plain")}).status_code == 422
    assert client.post("/api/resumes", headers=h, files={"file": ("a.pdf", b"not a pdf at all" * 10, "application/pdf")}).status_code == 422
    assert client.post("/api/resumes", headers=h, files={"file": ("a.pdf", b"", "application/pdf")}).status_code == 422
    assert client.post("/api/resumes", headers=h, files={"file": ("a.pdf", b"%PDF-1.4 " + b"x" * (6 * 1024 * 1024), "application/pdf")}).status_code == 422
    assert client.post("/api/resumes", headers=h, files={"file": ("a.pdf", b"%PDF-1.4 garbage", "application/pdf")}).status_code == 422
    assert client.post("/api/resumes", files={"file": ("a.pdf", make_pdf(RESUME_TEXT), "application/pdf")}).status_code == 401


def test_resume_list_get_isolation(client, auth, resume):
    assert any(r["id"] == resume["id"] for r in client.get("/api/resumes", headers=auth).json())
    assert "text" in client.get(f"/api/resumes/{resume['id']}", headers=auth).json()
    other = client.post("/api/auth/register", json={"email": "other@example.com", "password": "Passw0rd!123"}).json()
    oh = {"Authorization": f"Bearer {other['access_token']}"}
    assert client.get(f"/api/resumes/{resume['id']}", headers=oh).status_code == 404  # no cross-user access
    assert client.delete(f"/api/resumes/{resume['id']}", headers=oh).status_code == 404
    assert client.get("/api/resumes", headers=oh).json() == []


# ----------------------------------------------------------------- ATS
def test_ats(client, auth, resume):
    r = client.post("/api/ats/check", headers=auth, json={"resume_id": resume["id"], "jd_text": JD_TEXT})
    assert r.status_code == 200, r.text
    d = r.json()
    assert 0 < d["score"] < 100
    assert set(d["breakdown"]) == {"keyword_match", "semantic_similarity", "sections", "formatting"}
    total = sum(v["points"] for v in d["breakdown"].values())
    assert abs(total - d["score"]) < 0.2  # score is exactly the sum of its explained parts
    assert {"Python", "Docker", "Git", "REST APIs"} <= set(d["matched_skills"])
    assert {"Kubernetes", "CI/CD", "FastAPI"} <= set(d["missing_skills"])
    assert d["suggestions"] and d["explanation"]
    assert "ai_suggestions" not in d  # no LLM key -> no fabricated AI output
    assert client.get("/api/ats/history", headers=auth).json()


def test_ats_score_responds_to_content(client, auth):
    perfect_jd = "Python SQL Docker Git Flask MySQL Pandas scikit-learn REST APIs developer"
    a = client.post("/api/ats/check", headers=auth, json={"jd_text": perfect_jd + " building APIs and models"}).json()["score"]
    b = client.post("/api/ats/check", headers=auth, json={"jd_text": "Rust Go Kotlin Swift Flutter Terraform Azure GraphQL Angular role"}).json()["score"]
    assert a > b + 15


def test_ats_requires_jd(client, auth):
    assert client.post("/api/ats/check", headers=auth, json={"jd_text": "short"}).status_code == 422


# ----------------------------------------------------------------- skill gap + jobs
def test_skill_gap_with_role(client, auth, resume):
    r = client.post("/api/skills/gap", headers=auth, json={"resume_id": resume["id"], "target_role": "Backend Developer"})
    assert r.status_code == 200, r.text
    d = r.json()
    assert "Python" in d["existing_skills"]
    assert any(m["skill"] == "PostgreSQL" for m in d["missing_skills"])
    assert all(m["resources"] for m in d["missing_skills"])
    prios = [m["priority"] for m in d["missing_skills"]]
    assert prios == sorted(prios, key=["High", "Medium", "Low"].index)
    assert 0 <= d["match_percentage"] <= 100


def test_skill_gap_with_jd_and_errors(client, auth):
    d = client.post("/api/skills/gap", headers=auth, json={"jd_text": JD_TEXT, "target_role": "Backend Developer"}).json()
    assert "Kubernetes" in [m["skill"] for m in d["missing_skills"]]
    r = client.post("/api/skills/gap", headers=auth, json={"target_role": "Astronaut"})
    assert r.status_code == 422 and "recognised" in r.json()["detail"]


def test_jobs(client, auth, resume):
    r = client.get("/api/jobs/recommend", headers=auth, params={"resume_id": resume["id"]})
    d = r.json()
    assert r.status_code == 200 and d["jobs"]
    assert all(j["source"] == "demo" and j["note"] for j in d["jobs"])  # demo data is clearly labelled
    scores = [j["match_score"] for j in d["jobs"]]
    assert scores == sorted(scores, reverse=True)
    f = client.get("/api/jobs/recommend", headers=auth, params={"job_type": "internship", "experience": "fresher"}).json()["jobs"]
    assert f and all(j["type"] == "internship" for j in f)
    loc = client.get("/api/jobs/recommend", headers=auth, params={"location": "Pune"}).json()["jobs"]
    assert loc and all("pune" in j["location"].lower() or "remote" in j["location"].lower() for j in loc)
    sal = client.get("/api/jobs/recommend", headers=auth, params={"min_salary_lpa": 15}).json()["jobs"]
    assert all(j["salary_max_lpa"] >= 15 for j in sal)
    live = client.get("/api/jobs/recommend", headers=auth, params={"live": "true"})
    assert live.status_code == 200 and live.json()["live_status"]  # degrades gracefully when offline


# ----------------------------------------------------------------- roadmap
def test_roadmap_generate_and_progress(client, auth, resume):
    for days in (30, 60, 90):
        r = client.post("/api/roadmap/generate", headers=auth, json={"resume_id": resume["id"], "target_role": "Backend Developer", "days": days})
        assert r.status_code == 201, r.text
        d = r.json()
        assert len(d["tasks"]) == days and [t["day"] for t in d["tasks"]] == list(range(1, days + 1))
        assert len(d["weeks"]) == (days + 6) // 7 and d["project_recommendations"] and d["generated_by"] == "rule-based"
    rid = d["id"]
    t0 = d["tasks"][0]["id"]
    p = client.patch(f"/api/roadmap/{rid}/progress", headers=auth, json={"task_id": t0, "done": True}).json()
    assert p["completed_tasks"] == [t0] and p["progress_pct"] == round(100 / 90)
    assert client.patch(f"/api/roadmap/{rid}/progress", headers=auth, json={"task_id": "zzz", "done": True}).status_code == 422
    assert client.patch(f"/api/roadmap/{rid}/progress", headers=auth, json={"task_id": t0, "done": False}).json()["completed_tasks"] == []
    assert client.post("/api/roadmap/generate", headers=auth, json={"days": 45, "target_role": "Backend Developer"}).status_code == 422
    assert len(client.get("/api/roadmap", headers=auth).json()) >= 3


# ----------------------------------------------------------------- LLM-dependent features: honest 503 without key
def test_llm_features_report_unconfigured(client, auth, resume):
    h = auth
    cases = [
        ("post", "/api/interview/start", {"role": "Backend Developer", "count": 3}),
        ("post", "/api/builder/generate", {"resume_id": resume["id"]}),
        ("post", "/api/builder/improve", {"kind": "bullets", "text": "worked on api for the team"}),
        ("post", "/api/cover-letter/generate", {"jd_text": JD_TEXT, "company": "Acme"}),
        ("post", "/api/chat", {"messages": [{"role": "user", "content": "How do I learn Docker?"}]}),
    ]
    for method, url, body in cases:
        r = getattr(client, method)(url, headers=h, json=body)
        assert r.status_code == 503, (url, r.status_code, r.text)
        assert "ANTHROPIC_API_KEY" in r.json()["detail"]


# ----------------------------------------------------------------- LLM paths with a stubbed model (tests only)
def test_interview_flow_with_stub_llm(client, auth):
    import json

    def fake(system, messages, max_tokens=None):
        prompt = messages if isinstance(messages, str) else messages[-1]["content"]
        if "interview questions" in prompt:
            return json.dumps({"questions": [{"question": "Explain REST", "type": "technical", "topic": "APIs", "what_good_looks_like": "stateless, verbs"},
                                              {"question": "Tell me about a conflict", "type": "hr", "topic": "teamwork", "what_good_looks_like": "STAR"}]})
        return json.dumps({"score": 7.5, "feedback": "Good", "strengths": ["clear"], "improvements": ["examples"], "model_answer_outline": "..."})

    with patch("app.services.llm.complete", side_effect=fake), patch("app.services.llm._client"), patch("app.config.Settings.llm_configured", True):
        s = client.post("/api/interview/start", headers=auth, json={"role": "Backend Developer", "kind": "mixed", "count": 2})
        assert s.status_code == 201, s.text
        sid = s.json()["id"]
        a = client.post(f"/api/interview/{sid}/answer", headers=auth, json={"index": 0, "answer": "REST is a stateless architectural style using HTTP verbs."})
        assert a.status_code == 200 and a.json()["evaluation"]["score"] == 7.5
        assert client.post(f"/api/interview/{sid}/answer", headers=auth, json={"index": 9, "answer": "x"}).status_code == 422
        assert client.post(f"/api/interview/{sid}/answer", headers=auth, json={"index": 1, "answer": "  "}).status_code == 422
        f = client.post(f"/api/interview/{sid}/finish", headers=auth).json()
        assert f["finished"] and f["score"] == 37.5  # 7.5 / (2 questions x 10) -> unanswered counts as 0
        assert client.post(f"/api/interview/{sid}/answer", headers=auth, json={"index": 1, "answer": "late"}).status_code == 409


def test_chat_and_builder_with_stub_llm(client, auth, resume):
    import json

    seen = {}

    def fake(system, messages, max_tokens=None):
        seen["system"] = system
        text = messages if isinstance(messages, str) else messages[-1]["content"]
        if "Rewrite this candidate" in text:
            return json.dumps({"name": "Priya Sharma", "email": "priya.sharma@example.com", "phone": "", "location": "", "links": [], "summary": "Backend-focused CS student.",
                               "skills": {"Languages": ["Python", "SQL"]}, "experience": [{"title": "Python Developer Intern", "company": "TechStart", "dates": "2024", "bullets": ["Automated reports"]}],
                               "projects": [], "education": [{"degree": "B.Tech CS", "institution": "ABC", "dates": "2025", "details": ""}], "certifications": []})
        return "Learn Docker by containerising your Flask project."

    with patch("app.services.llm.complete", side_effect=fake), patch("app.services.llm._client"), patch("app.config.Settings.llm_configured", True):
        c = client.post("/api/chat", headers=auth, json={"messages": [{"role": "user", "content": "How do I learn Docker?"}]})
        assert c.status_code == 200 and "Docker" in c.json()["reply"]
        assert "Python" in seen["system"]  # personalised with the candidate's skills
        b = client.post("/api/builder/generate", headers=auth, json={"resume_id": resume["id"]})
        assert b.status_code == 200 and b.json()["name"] == "Priya Sharma"
        pdf = client.post("/api/builder/pdf", headers=auth, json={"resume": b.json()})
        assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    assert client.post("/api/chat", headers=auth, json={"messages": [{"role": "assistant", "content": "hi"}]}).status_code == 422


def test_cover_letter_pdf(client, auth):
    r = client.post("/api/cover-letter/pdf", headers=auth, json={"text": "Dear Hiring Manager,\n\nI am excited to apply.\n\nRegards", "name": "Priya"})
    assert r.status_code == 200 and r.content.startswith(b"%PDF")


# ----------------------------------------------------------------- GitHub (mocked HTTP transport)
def test_github(client, auth):
    from app.services import github as gh

    def handler(req: httpx.Request):
        p = req.url.path
        if p == "/users/octo":
            return httpx.Response(200, json={"login": "octo", "name": "Octo", "bio": "dev", "followers": 3, "public_repos": 2, "html_url": "https://github.com/octo"})
        if p == "/users/octo/repos":
            return httpx.Response(200, json=[
                {"name": "api", "fork": False, "language": "Python", "stargazers_count": 4, "pushed_at": "2999-01-01T00:00:00Z", "description": "x", "topics": ["fastapi"], "html_url": "u"},
                {"name": "site", "fork": False, "language": "JavaScript", "stargazers_count": 0, "pushed_at": "2020-01-01T00:00:00Z", "description": None, "topics": [], "html_url": "u"}])
        if p == "/repos/octo/api/readme":
            return httpx.Response(200, json={"size": 3000})
        return httpx.Response(404, json={})

    mock = httpx.Client(transport=httpx.MockTransport(handler))
    with patch("httpx.Client", return_value=mock):
        r = client.post("/api/github/analyze", headers=auth, json={"username": "octo"})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["original_repos"] == 2 and d["languages"] == {"Python": 1, "JavaScript": 1}
    assert [x["quality"] for x in d["readme_review"]] == ["good", "missing"]
    assert any("site" in s for s in d["suggestions"]) and 0 < d["portfolio_score"] <= 100
    assert client.get("/api/github/latest", headers=auth).json()["username"] == "octo"
    assert client.post("/api/github/analyze", headers=auth, json={"username": "bad name!"}).status_code == 422
    notfound = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(404, json={})))
    with patch("httpx.Client", return_value=notfound):
        assert client.post("/api/github/analyze", headers=auth, json={"username": "ghost"}).status_code == 404
    limited = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(403, json={})))
    with patch("httpx.Client", return_value=limited):
        assert client.post("/api/github/analyze", headers=auth, json={"username": "x"}).status_code == 429


# ----------------------------------------------------------------- tracker
def test_tracker(client, auth):
    from datetime import date, timedelta

    today = date.today()
    a = client.post("/api/tracker", headers=auth, json={"company": "Acme", "role": "Intern", "status": "saved", "follow_up_date": (today - timedelta(days=1)).isoformat()})
    assert a.status_code == 201
    aid = a.json()["id"]
    b = client.post("/api/tracker", headers=auth, json={"company": "Globex", "role": "SDE", "status": "interview", "interview_date": (today + timedelta(days=2)).isoformat()}).json()
    assert client.post("/api/tracker", headers=auth, json={"company": "X", "role": "Y", "status": "nonsense"}).status_code == 422
    up = client.patch(f"/api/tracker/{aid}", headers=auth, json={"status": "applied"}).json()
    assert up["status"] == "applied" and up["applied_date"] == today.isoformat()
    stats = client.get("/api/tracker/stats", headers=auth).json()
    assert stats["total"] == 2 and stats["by_status"]["applied"] == 1 and stats["interview_rate_pct"] == 50
    rem = client.get("/api/tracker/reminders", headers=auth).json()
    types = {(r["type"], r["company"]) for r in rem}
    assert ("follow_up", "Acme") in types and ("interview", "Globex") in types
    assert next(r for r in rem if r["company"] == "Acme")["overdue"] is True
    assert client.delete(f"/api/tracker/{b['id']}", headers=auth).status_code == 204
    assert client.patch("/api/tracker/99999", headers=auth, json={"status": "offer"}).status_code == 404


# ----------------------------------------------------------------- agents workflow + reports
def test_langgraph_workflow(client, auth, resume):
    r = client.post("/api/agents/full-analysis", headers=auth, json={
        "resume_id": resume["id"], "jd_text": JD_TEXT, "target_role": "Backend Developer", "roadmap_days": 30,
        "include": ["ats_analysis", "skill_analysis", "job_recommendation", "career_roadmap", "interview_preparation", "cover_letter", "github_analysis"]})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["ran"][0] == "resume_parser" and d["ran"][-1] == "report_generation"
    assert {"ats_analysis", "skill_analysis", "job_recommendation", "career_roadmap"} <= set(d["ran"])
    assert d["ats"]["score"] and d["skill_gap"] and d["roadmap"]["days"] == 30 and d["jobs"] and d["report"]
    failed = {e["agent"]: e["kind"] for e in d["errors"]}
    # LLM agents fail gracefully and the workflow continues; github skipped (no username)
    assert failed.get("interview_preparation") == "llm_not_configured" and failed.get("cover_letter") == "llm_not_configured"
    assert "github_analysis" not in d["ran"] and "github_analysis" not in failed
    assert client.post("/api/agents/full-analysis", headers=auth, json={"include": ["hacker"]}).status_code == 422


def test_workflow_skips_unrequested_agents(client, auth, resume):
    d = client.post("/api/agents/full-analysis", headers=auth, json={"resume_id": resume["id"], "include": ["job_recommendation"], "target_role": ""}).json()
    assert d["ran"] == ["resume_parser", "job_recommendation", "report_generation"]


def test_report(client, auth, resume):
    r = client.post("/api/reports/generate", headers=auth, params={"resume_id": resume["id"]})
    assert r.status_code == 201, r.text
    d = r.json()
    assert d["resume_analysis"] and d["ats"] and d["skill_gap"] and d["jobs"] and d["roadmap"]
    assert "interviews" in d["missing_sections"] or d["interviews"]
    assert d["improvement_plan"]
    pdf = client.get(f"/api/reports/{d['id']}/pdf", headers=auth)
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF") and len(pdf.content) > 2000
    assert client.get("/api/reports", headers=auth).json()[0]["id"] == d["id"]
    assert client.get(f"/api/reports/{d['id']}", headers=auth).status_code == 200


def test_report_requires_resume(client):
    r = client.post("/api/auth/register", json={"email": "empty@example.com", "password": "Passw0rd!123"}).json()
    h = {"Authorization": f"Bearer {r['access_token']}"}
    assert client.post("/api/reports/generate", headers=h).status_code == 400
    assert client.get("/api/tracker/stats", headers=h).json()["total"] == 0


# ----------------------------------------------------------------- unit checks
def test_skill_extraction_edge_cases():
    from app.services.skills import extract_skills

    s = extract_skills("Experienced in C++, C#, Node.js, .NET and React.js. Used Go for tooling. Likes cooking.")
    assert {"C++", "C#", "Node.js", ".NET", "React"} <= set(s)
    assert "C" not in s and "R" not in s  # no false positives from plain letters
    assert "Java" not in extract_skills("I know JavaScript")  # word boundaries
    assert "JavaScript" in extract_skills("I know JavaScript")
