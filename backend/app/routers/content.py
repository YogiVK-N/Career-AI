"""Resume builder, cover letter, chatbot, reports."""
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from ..agents.graph import run_agent
from ..database import get_db
from ..models import GeneratedReport, GitHubProfile, ResumeAnalysis, SkillGap, User
from ..security import get_current_user
from ..services import ai, pdf_export
from ..services.report import build_report
from .common import jd_text_from, latest_resume, llm_guard, owned, raise_agent_errors

router = APIRouter(tags=["content"])


def _pdf(data: bytes, name: str) -> Response:
    return Response(data, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{name}"'})


# ------------------------------------------------------------ resume builder
class BuildIn(BaseModel):
    resume_id: int | None = None
    jd_id: int | None = None
    jd_text: str | None = Field(default=None, max_length=20000)
    target_role: str | None = None


@router.post("/builder/generate")
def builder_generate(body: BuildIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    resume = latest_resume(db, user, body.resume_id)
    jd = jd_text_from(db, user, body.jd_id, body.jd_text)
    state = run_agent("resume_builder", {"resume_text": resume.text, "candidate_profile": resume.profile.data, "jd_text": jd, "target_role": body.target_role or user.target_role})
    raise_agent_errors(state, "resume_builder")
    return state["built_resume"]


class ImproveIn(BaseModel):
    kind: str = Field(pattern="^(bullets|summary)$")
    text: str = Field(min_length=5, max_length=4000)
    role: str = ""


@router.post("/builder/improve")
def builder_improve(body: ImproveIn, user: User = Depends(get_current_user)):
    return llm_guard(ai.improve_text, body.kind, body.text, body.role or user.target_role)


class ResumePdfIn(BaseModel):
    resume: dict


@router.post("/builder/pdf")
def builder_pdf(body: ResumePdfIn, user: User = Depends(get_current_user)):
    if not (body.resume.get("name") or body.resume.get("experience") or body.resume.get("projects")):
        raise HTTPException(422, "Resume data is empty")
    try:
        data = pdf_export.resume_pdf(body.resume)
    except Exception:
        raise HTTPException(422, "Resume data has an unexpected structure")
    return _pdf(data, "resume.pdf")


# ------------------------------------------------------------ cover letter
class CoverIn(BaseModel):
    resume_id: int | None = None
    jd_id: int | None = None
    jd_text: str | None = Field(default=None, max_length=20000)
    company: str = Field(default="", max_length=255)
    role: str = Field(default="", max_length=255)
    tone: str = Field(default="professional", pattern="^(professional|enthusiastic|concise)$")


@router.post("/cover-letter/generate")
def cover_generate(body: CoverIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    resume = latest_resume(db, user, body.resume_id)
    jd = jd_text_from(db, user, body.jd_id, body.jd_text)
    if len(jd) < 30:
        raise HTTPException(422, "Provide a job description.")
    text = llm_guard(ai.cover_letter, resume.profile.data, resume.text, jd, body.company, body.role, body.tone)
    return {"text": text, "note": "Draft only — edit before use. Nothing has been sent."}


class CoverPdfIn(BaseModel):
    text: str = Field(min_length=20, max_length=8000)
    name: str = ""


@router.post("/cover-letter/pdf")
def cover_pdf(body: CoverPdfIn, user: User = Depends(get_current_user)):
    return _pdf(pdf_export.cover_letter_pdf(body.text, body.name), "cover-letter.pdf")


# ------------------------------------------------------------ chatbot
class Msg(BaseModel):
    role: str = Field(pattern="^(user|assistant)$")
    content: str = Field(max_length=4000)


class ChatIn(BaseModel):
    messages: list[Msg] = Field(min_length=1, max_length=40)
    resume_id: int | None = None


@router.post("/chat")
def chat(body: ChatIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if body.messages[-1].role != "user":
        raise HTTPException(422, "Last message must be from the user")
    profile = None
    try:
        r = latest_resume(db, user, body.resume_id)
        profile = r.profile.data if r.profile else None
    except HTTPException:
        pass  # chatting without a resume is fine
    extras = {}
    ats = db.scalars(select(ResumeAnalysis).where(ResumeAnalysis.user_id == user.id, ResumeAnalysis.kind == "ats").order_by(desc(ResumeAnalysis.id))).first()
    gap = db.scalars(select(SkillGap).where(SkillGap.user_id == user.id).order_by(desc(SkillGap.id))).first()
    if ats:
        extras["latest_ats_score"] = ats.score
    if gap:
        extras["target"] = gap.target
        extras["missing_skills"] = [m["skill"] for m in gap.data.get("missing_skills", [])][:10]
    if user.target_role:
        extras["target_role"] = user.target_role
    reply = llm_guard(ai.chat, [m.model_dump() for m in body.messages], profile, extras)
    return {"reply": reply}


# ------------------------------------------------------------ reports
@router.post("/reports/generate", status_code=201)
def report_generate(resume_id: int | None = None, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    try:
        data = build_report(db, user, resume_id)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    row = GeneratedReport(user_id=user.id, title=f"Career report {data['generated_at'][:10]}", data=data)
    db.add(row)
    db.commit()
    return {"id": row.id, "title": row.title, **data}


@router.get("/reports")
def report_list(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(GeneratedReport).where(GeneratedReport.user_id == user.id).order_by(desc(GeneratedReport.id)))
    return [{"id": r.id, "title": r.title, "created_at": r.created_at.isoformat(), "summary": r.data.get("summary", {})} for r in rows]


@router.get("/reports/{rid}")
def report_get(rid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    r = owned(db, GeneratedReport, rid, user, "Report")
    return {"id": r.id, "title": r.title, **r.data}


@router.get("/reports/{rid}/pdf")
def report_pdf(rid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    r = owned(db, GeneratedReport, rid, user, "Report")
    return _pdf(pdf_export.report_pdf(r.data), f"career-report-{rid}.pdf")


@router.delete("/reports/{rid}", status_code=204)
def report_delete(rid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.delete(owned(db, GeneratedReport, rid, user, "Report"))
    db.commit()
