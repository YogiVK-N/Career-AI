"""Job matching.

Two sources:
  * DEMO  - a small built-in dataset, every entry is flagged source="demo" (NOT real openings).
  * LIVE  - Remotive public API (remote jobs, no API key). Only used when live=true and reachable.
Matching score is plain Python: share of a job's required skills that the candidate has.
"""
import logging
import re

import httpx

from .skills import extract_skills

log = logging.getLogger("jobs")

# (title, company, location, type, level, salary_lpa_min, salary_lpa_max, skills, url)
_DEMO = [
    ("Python Backend Intern", "DemoCorp Labs", "Bengaluru", "internship", "fresher", 3, 5, ["Python", "SQL", "Git", "REST APIs"]),
    ("Junior Backend Developer", "Example Systems", "Hyderabad", "full-time", "fresher", 5, 8, ["Python", "FastAPI", "PostgreSQL", "Docker", "Git"]),
    ("Frontend Developer (React)", "Sample Web Co", "Remote", "full-time", "junior", 6, 10, ["JavaScript", "React", "HTML", "CSS", "Git", "REST APIs"]),
    ("React Developer Intern", "Demo Studio", "Pune", "internship", "fresher", 2, 4, ["React", "JavaScript", "HTML", "CSS"]),
    ("Full Stack Engineer", "Placeholder Tech", "Bengaluru", "full-time", "junior", 8, 14, ["React", "Node.js", "MongoDB", "JavaScript", "REST APIs", "Git"]),
    ("Data Analyst", "Insight Demo Ltd", "Mumbai", "full-time", "fresher", 4, 7, ["SQL", "Excel", "Python", "Power BI", "Data Analysis"]),
    ("Data Science Intern", "DemoData Inc", "Remote", "internship", "fresher", 3, 5, ["Python", "Pandas", "NumPy", "Machine Learning", "scikit-learn"]),
    ("Machine Learning Engineer", "Sample AI Labs", "Bengaluru", "full-time", "junior", 10, 18, ["Python", "Machine Learning", "PyTorch", "Docker", "scikit-learn", "Git"]),
    ("AI Engineer (LLM Applications)", "Example AI", "Remote", "full-time", "junior", 10, 20, ["Python", "LLM", "LangChain", "FastAPI", "RAG", "Docker"]),
    ("GenAI Intern", "Demo Intelligence", "Hyderabad", "internship", "fresher", 3, 6, ["Python", "LLM", "Prompt Engineering", "LangChain", "Git"]),
    ("DevOps Engineer", "Sample Cloud Co", "Chennai", "full-time", "mid", 9, 16, ["Linux", "Docker", "Kubernetes", "CI/CD", "AWS", "Bash"]),
    ("Cloud Support Associate", "Demo Hosting", "Remote", "full-time", "fresher", 4, 7, ["Linux", "AWS", "Bash", "Git"]),
    ("Java Backend Developer", "Example Fintech", "Pune", "full-time", "junior", 6, 11, ["Java", "Spring Boot", "MySQL", "REST APIs", "Git"]),
    ("Software Engineer I", "Placeholder Software", "Bengaluru", "full-time", "fresher", 7, 12, ["Data Structures", "Algorithms", "Java", "SQL", "OOP", "Git"]),
    ("SDET / QA Automation Engineer", "Demo QA Systems", "Remote", "full-time", "mid", 8, 15, ["Selenium", "Python", "Unit Testing", "CI/CD", "Postman", "Agile"]),
    ("QA Intern", "Sample Testing Co", "Hyderabad", "internship", "fresher", 2, 3, ["Selenium", "Postman", "Agile", "SQL"]),
    ("Android Developer", "Demo Mobile", "Bengaluru", "full-time", "junior", 6, 12, ["Android", "Kotlin", "Git", "REST APIs"]),
    ("Flutter Developer Intern", "Example Apps", "Remote", "internship", "fresher", 2, 4, ["Flutter", "Git", "REST APIs"]),
    ("Cybersecurity Analyst Trainee", "Demo SecOps", "Noida", "full-time", "fresher", 4, 7, ["Cybersecurity", "Linux", "Computer Networks", "Python"]),
    ("Technical Business Analyst", "Sample Consulting", "Gurugram", "full-time", "junior", 6, 10, ["SQL", "Excel", "Agile", "Jira", "Communication"]),
]


def demo_jobs() -> list[dict]:
    out = []
    for i, (title, company, loc, jtype, level, lo, hi, skills) in enumerate(_DEMO):
        out.append({
            "id": f"demo-{i}", "title": title, "company": company, "location": loc, "type": jtype,
            "experience": level, "salary_min_lpa": lo, "salary_max_lpa": hi, "required_skills": skills,
            "description": f"{title} at {company}. Required skills: {', '.join(skills)}.",
            "apply_url": "", "source": "demo",
            "note": "Demo listing for illustration — not a real opening.",
        })
    return out


def fetch_live_jobs(query: str, limit: int = 20) -> list[dict]:
    """Remotive public API. Returns [] (and logs) on any failure."""
    try:
        r = httpx.get("https://remotive.com/api/remote-jobs", params={"search": query, "limit": limit}, timeout=10)
        r.raise_for_status()
        data = r.json().get("jobs", [])
    except Exception as exc:
        log.warning("Live job fetch failed: %s", type(exc).__name__)
        return []
    out = []
    for j in data[:limit]:
        desc = re.sub(r"<[^>]+>", " ", j.get("description", ""))
        skills = extract_skills(f"{j.get('title', '')} {' '.join(j.get('tags', []))} {desc}")
        out.append({
            "id": f"remotive-{j.get('id')}", "title": j.get("title", ""), "company": j.get("company_name", ""),
            "location": j.get("candidate_required_location") or "Remote", "type": (j.get("job_type") or "").replace("_", "-"),
            "experience": "", "salary_min_lpa": None, "salary_max_lpa": None, "salary_text": j.get("salary", ""),
            "required_skills": skills, "description": desc[:600].strip(), "apply_url": j.get("url", ""),
            "source": "remotive", "note": "Live listing from Remotive.",
        })
    return out


def match_jobs(candidate_skills: list[str], jobs: list[dict], *, location="", experience="", role="", min_salary_lpa=0, job_type="") -> list[dict]:
    have = set(candidate_skills)
    results = []
    for j in jobs:
        if location and location.lower() not in j["location"].lower() and "remote" not in j["location"].lower():
            continue
        if experience and j.get("experience") and j["experience"] != experience:
            continue
        if role and role.lower() not in j["title"].lower():
            continue
        if job_type and j.get("type") and job_type.lower() not in j["type"].lower():
            continue
        if min_salary_lpa and (j.get("salary_max_lpa") is None or j["salary_max_lpa"] < min_salary_lpa):
            continue
        req = j["required_skills"]
        matched = [s for s in req if s in have]
        score = round(100 * len(matched) / len(req)) if req else 0
        results.append({**j, "match_score": score, "matched_skills": matched, "missing_skills": [s for s in req if s not in have]})
    results.sort(key=lambda x: (-x["match_score"], x["title"]))
    return results
