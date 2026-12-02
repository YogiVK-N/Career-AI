from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from ..agents.graph import run_agent
from ..config import get_settings
from ..database import get_db
from ..models import CandidateProfile, JobDescription, Resume, ResumeAnalysis, User
from ..security import get_current_user
from ..services import parser
from .common import owned, raise_agent_errors

router = APIRouter(tags=["resumes"])


def resume_out(r: Resume, with_text=False) -> dict:
    d = {"id": r.id, "filename": r.filename, "created_at": r.created_at.isoformat(), "profile": r.profile.data if r.profile else None}
    if with_text:
        d["text"] = r.text
    return d


@router.post("/resumes", status_code=201)
async def upload_resume(file: UploadFile = File(...), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    s = get_settings()
    data = await file.read(s.max_upload_mb * 1024 * 1024 + 1)
    try:
        ext = parser.validate_upload(file.filename or "", data, s.max_upload_mb)
        text = parser.extract_text(data, ext)
    except parser.ResumeFileError as exc:
        raise HTTPException(422, str(exc))

    state = run_agent("resume_parser", {"resume_text": text, "use_llm": True})
    raise_agent_errors(state, "resume_parser")
    safe_name = (file.filename or "resume")[:200].replace("/", "_").replace("\\", "_")
    resume = Resume(user_id=user.id, filename=safe_name, text=text)
    resume.profile = CandidateProfile(user_id=user.id, data=state["candidate_profile"])
    db.add(resume)
    db.flush()
    q = state["resume_quality"]
    db.add(ResumeAnalysis(user_id=user.id, resume_id=resume.id, kind="resume", score=q["quality_score"], data=q))
    db.commit()
    return {**resume_out(resume), "quality": q, "warnings": state.get("warnings", [])}


@router.get("/resumes")
def list_resumes(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Resume).where(Resume.user_id == user.id).order_by(desc(Resume.id)))
    return [resume_out(r) for r in rows]


@router.get("/resumes/{resume_id}")
def get_resume(resume_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    r = owned(db, Resume, resume_id, user, "Resume")
    qa = db.scalars(select(ResumeAnalysis).where(ResumeAnalysis.resume_id == r.id, ResumeAnalysis.kind == "resume").order_by(desc(ResumeAnalysis.id))).first()
    return {**resume_out(r, with_text=True), "quality": qa.data if qa else None}


@router.delete("/resumes/{resume_id}", status_code=204)
def delete_resume(resume_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    r = owned(db, Resume, resume_id, user, "Resume")
    db.delete(r)
    db.commit()


# ---- job descriptions -------------------------------------------------------
class JDIn(BaseModel):
    title: str = Field(default="", max_length=255)
    company: str = Field(default="", max_length=255)
    text: str = Field(min_length=30, max_length=20000)


@router.post("/job-descriptions", status_code=201)
def create_jd(body: JDIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    jd = JobDescription(user_id=user.id, **body.model_dump())
    db.add(jd)
    db.commit()
    return {"id": jd.id, "title": jd.title, "company": jd.company}


@router.get("/job-descriptions")
def list_jds(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(JobDescription).where(JobDescription.user_id == user.id).order_by(desc(JobDescription.id)))
    return [{"id": j.id, "title": j.title, "company": j.company, "text": j.text, "created_at": j.created_at.isoformat()} for j in rows]


@router.delete("/job-descriptions/{jd_id}", status_code=204)
def delete_jd(jd_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.delete(owned(db, JobDescription, jd_id, user, "Job description"))
    db.commit()
