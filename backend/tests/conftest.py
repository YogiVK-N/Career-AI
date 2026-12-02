import io
import os
import tempfile

# Use an isolated DB and no real LLM key for the whole test run (must be set before app import).
_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["ANTHROPIC_API_KEY"] = ""
os.environ["SECRET_KEY"] = "test-secret"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

RESUME_TEXT = """Priya Sharma
priya.sharma@example.com | +91 98765 43210 | github.com/priyasharma | linkedin.com/in/priyasharma

SUMMARY
Final-year computer science student passionate about backend development and machine learning.

EDUCATION
B.Tech in Computer Science, ABC Institute of Technology, 2021 - 2025, CGPA 8.4

SKILLS
Python, SQL, Git, Docker, Flask, MySQL, Pandas, NumPy, scikit-learn, HTML, CSS, JavaScript

PROJECTS
Student Result Portal (Flask, MySQL)
- Built a REST API with Flask and MySQL serving 500+ students
- Designed role-based login and reduced manual work by 40%
- Deployed using Docker on a cloud VM

Churn Prediction Model (Python, scikit-learn)
- Developed a classification model with 87% accuracy using Pandas and scikit-learn
- Analyzed 20,000 customer records and presented insights to the team

EXPERIENCE
Python Developer Intern, TechStart Pvt Ltd, Jun 2024 - Aug 2024
- Automated report generation scripts in Python, saving 6 hours per week
- Collaborated with a team of 4 engineers using Git and Agile practices
- Optimized SQL queries, improving page load time by 30%

CERTIFICATIONS
Python for Data Science - NPTEL
AWS Cloud Practitioner Essentials

ACHIEVEMENTS
Winner, college hackathon 2024
"""

JD_TEXT = """We are hiring a Backend Developer (Python). Requirements: strong Python, FastAPI or Django, PostgreSQL,
REST APIs, Docker, Kubernetes, CI/CD pipelines, Git, unit testing with pytest, and AWS. Experience building microservices
and writing clean, tested APIs. Good communication and teamwork. Nice to have: Redis, system design."""


def make_pdf(text: str) -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    y = 800
    for line in text.splitlines():
        c.drawString(40, y, line.replace("•", "-"))
        y -= 13
        if y < 40:
            c.showPage()
            y = 800
    c.save()
    return buf.getvalue()


def make_docx(text: str) -> bytes:
    from docx import Document

    d = Document()
    for line in text.splitlines():
        d.add_paragraph(line)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="session")
def auth(client):
    r = client.post("/api/auth/register", json={"email": "priya@example.com", "password": "Passw0rd!123", "full_name": "Priya Sharma"})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope="session")
def resume(client, auth):
    r = client.post("/api/resumes", headers=auth, files={"file": ("priya.pdf", make_pdf(RESUME_TEXT), "application/pdf")})
    assert r.status_code == 201, r.text
    return r.json()
