"""Roadmap, mock interview, job tracker."""
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from ..agents.graph import run_agent
from ..database import get_db
from ..models import CareerRoadmap, InterviewSession, JobApplication, SkillGap, User
from ..security import get_current_user
from ..services import ai
from .common import jd_text_from, latest_resume, llm_guard, owned, raise_agent_errors

router = APIRouter(tags=["career"])


# ------------------------------------------------------------------ roadmap
class RoadmapIn(BaseModel):
    resume_id: int | None = None
    jd_id: int | None = None
    jd_text: str | None = Field(default=None, max_length=20000)
    target_role: str | None = None
    days: int = 30
    use_llm: bool = False


def _roadmap_out(r: CareerRoadmap) -> dict:
    total = len(r.data.get("tasks", []))
    return {"id": r.id, "target": r.target, "days": r.days, "created_at": r.created_at.isoformat(), **r.data,
            "completed_tasks": r.completed_tasks, "progress_pct": round(100 * len(r.completed_tasks) / total) if total else 0}


@router.post("/roadmap/generate", status_code=201)
def generate_roadmap(body: RoadmapIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if body.days not in (30, 60, 90):
        raise HTTPException(422, "days must be 30, 60 or 90")
    resume = latest_resume(db, user, body.resume_id)
    jd = jd_text_from(db, user, body.jd_id, body.jd_text)
    profile = resume.profile.data if resume.profile else {}
    base = {"resume_text": resume.text, "candidate_profile": profile, "jd_text": jd, "target_role": body.target_role or user.target_role}
    state = run_agent("skill_analysis", base)
    raise_agent_errors(state, "skill_analysis")
    state = run_agent("career_roadmap", {**state, "roadmap_days": body.days, "use_llm": body.use_llm})
    raise_agent_errors(state, "career_roadmap")
    row = CareerRoadmap(user_id=user.id, target=state["skill_gap"]["target"], days=body.days, data=state["roadmap"], completed_tasks=[])
    db.add(row)
    db.add(SkillGap(user_id=user.id, resume_id=resume.id, target=state["skill_gap"]["target"], data=state["skill_gap"]))
    db.commit()
    return {**_roadmap_out(row), "warnings": state.get("warnings", [])}


@router.get("/roadmap")
def list_roadmaps(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(CareerRoadmap).where(CareerRoadmap.user_id == user.id).order_by(desc(CareerRoadmap.id)))
    return [{"id": r.id, "target": r.target, "days": r.days, "created_at": r.created_at.isoformat(),
             "progress_pct": round(100 * len(r.completed_tasks) / max(1, len(r.data.get("tasks", []))))} for r in rows]


@router.get("/roadmap/{rid}")
def get_roadmap(rid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _roadmap_out(owned(db, CareerRoadmap, rid, user, "Roadmap"))


class ProgressIn(BaseModel):
    task_id: str
    done: bool


@router.patch("/roadmap/{rid}/progress")
def roadmap_progress(rid: int, body: ProgressIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    r = owned(db, CareerRoadmap, rid, user, "Roadmap")
    if body.task_id not in {t["id"] for t in r.data.get("tasks", [])}:
        raise HTTPException(422, "Unknown task id")
    done = set(r.completed_tasks)
    (done.add if body.done else done.discard)(body.task_id)
    r.completed_tasks = sorted(done)  # reassign so SQLAlchemy detects the JSON change
    db.commit()
    return _roadmap_out(r)


@router.delete("/roadmap/{rid}", status_code=204)
def delete_roadmap(rid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.delete(owned(db, CareerRoadmap, rid, user, "Roadmap"))
    db.commit()


# ------------------------------------------------------------------ interview
class StartIn(BaseModel):
    role: str = Field(min_length=2, max_length=255)
    kind: str = Field(default="mixed", pattern="^(technical|hr|mixed)$")
    count: int = Field(default=5, ge=1, le=15)
    resume_id: int | None = None


class AnswerIn(BaseModel):
    index: int
    answer: str = Field(max_length=6000)


def _session_out(s: InterviewSession) -> dict:
    answered = {a["index"] for a in s.answers}
    return {"id": s.id, "role": s.role, "kind": s.kind, "questions": s.questions, "answers": s.answers, "score": s.score,
            "finished": s.finished, "answered": len(answered), "total": len(s.questions), "created_at": s.created_at.isoformat()}


@router.post("/interview/start", status_code=201)
def interview_start(body: StartIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = None
    if body.resume_id:
        profile = latest_resume(db, user, body.resume_id).profile.data
    state = run_agent("interview_preparation", {"target_role": body.role, "interview_kind": body.kind, "interview_count": body.count, "candidate_profile": profile})
    raise_agent_errors(state, "interview_preparation")
    s = InterviewSession(user_id=user.id, role=body.role, kind=body.kind, questions=state["interview_questions"], answers=[])
    db.add(s)
    db.commit()
    return _session_out(s)


@router.post("/interview/{sid}/answer")
def interview_answer(sid: int, body: AnswerIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    s = owned(db, InterviewSession, sid, user, "Interview session")
    if s.finished:
        raise HTTPException(409, "Session already finished")
    q = next((q for q in s.questions if q["index"] == body.index), None)
    if not q:
        raise HTTPException(422, "Unknown question index")
    if not body.answer.strip():
        raise HTTPException(422, "Answer is empty")
    ev = llm_guard(ai.evaluate_answer, s.role, q, body.answer)
    entry = {"index": body.index, "answer": body.answer, **{k: ev.get(k) for k in ("score", "feedback", "strengths", "improvements", "model_answer_outline")}}
    s.answers = [a for a in s.answers if a["index"] != body.index] + [entry]
    db.commit()
    return {"evaluation": entry, "session": _session_out(s)}


@router.post("/interview/{sid}/finish")
def interview_finish(sid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    s = owned(db, InterviewSession, sid, user, "Interview session")
    if not s.answers:
        raise HTTPException(422, "Answer at least one question before finishing")
    # Score is plain arithmetic: mean of per-answer scores (0-10) x 10, unanswered questions count as 0.
    total = sum(a["score"] for a in s.answers)
    s.score = round(10 * total / len(s.questions), 1)
    s.finished = True
    db.commit()
    return _session_out(s)


@router.get("/interview")
def interview_list(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(InterviewSession).where(InterviewSession.user_id == user.id).order_by(desc(InterviewSession.id)))
    return [{k: v for k, v in _session_out(s).items() if k not in ("questions", "answers")} for s in rows]


@router.get("/interview/{sid}")
def interview_get(sid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _session_out(owned(db, InterviewSession, sid, user, "Interview session"))


# ------------------------------------------------------------------ tracker
STATUSES = ["saved", "applied", "interview", "offer", "rejected", "withdrawn"]


class AppIn(BaseModel):
    company: str = Field(min_length=1, max_length=255)
    role: str = Field(min_length=1, max_length=255)
    status: str = "saved"
    job_url: str = Field(default="", max_length=1000)
    notes: str = Field(default="", max_length=5000)
    applied_date: date | None = None
    interview_date: date | None = None
    follow_up_date: date | None = None


class AppPatch(BaseModel):
    company: str | None = None
    role: str | None = None
    status: str | None = None
    job_url: str | None = None
    notes: str | None = None
    applied_date: date | None = None
    interview_date: date | None = None
    follow_up_date: date | None = None


def _app_out(a: JobApplication) -> dict:
    return {"id": a.id, "company": a.company, "role": a.role, "status": a.status, "job_url": a.job_url, "notes": a.notes,
            "applied_date": a.applied_date.isoformat() if a.applied_date else None,
            "interview_date": a.interview_date.isoformat() if a.interview_date else None,
            "follow_up_date": a.follow_up_date.isoformat() if a.follow_up_date else None}


def _check_status(s):
    if s not in STATUSES:
        raise HTTPException(422, f"status must be one of {STATUSES}")


@router.post("/tracker", status_code=201)
def tracker_create(body: AppIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    _check_status(body.status)
    a = JobApplication(user_id=user.id, **body.model_dump())
    db.add(a)
    db.commit()
    return _app_out(a)


@router.get("/tracker")
def tracker_list(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return [_app_out(a) for a in db.scalars(select(JobApplication).where(JobApplication.user_id == user.id).order_by(desc(JobApplication.id)))]


@router.get("/tracker/stats")
def tracker_stats(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    counts = dict(db.execute(select(JobApplication.status, func.count()).where(JobApplication.user_id == user.id).group_by(JobApplication.status)).all())
    by_status = {s: counts.get(s, 0) for s in STATUSES}
    total = sum(by_status.values())
    applied = total - by_status["saved"]
    progressed = by_status["interview"] + by_status["offer"]
    return {"total": total, "by_status": by_status, "applied": applied,
            "interview_rate_pct": round(100 * progressed / applied) if applied else 0,
            "offer_rate_pct": round(100 * by_status["offer"] / applied) if applied else 0}


@router.get("/tracker/reminders")
def tracker_reminders(days: int = 7, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """In-app reminders only: follow-ups and interviews due (or overdue) within `days`. No emails are sent."""
    horizon = date.today() + timedelta(days=days)
    out = []
    for a in db.scalars(select(JobApplication).where(JobApplication.user_id == user.id, JobApplication.status.notin_(["rejected", "withdrawn", "offer"]))):
        if a.follow_up_date and a.follow_up_date <= horizon:
            out.append({"type": "follow_up", "date": a.follow_up_date.isoformat(), "overdue": a.follow_up_date < date.today(), **_app_out(a)})
        if a.interview_date and date.today() <= a.interview_date <= horizon:
            out.append({"type": "interview", "date": a.interview_date.isoformat(), "overdue": False, **_app_out(a)})
    return sorted(out, key=lambda x: x["date"])


@router.patch("/tracker/{aid}")
def tracker_update(aid: int, body: AppPatch, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    a = owned(db, JobApplication, aid, user, "Application")
    data = body.model_dump(exclude_unset=True)
    if "status" in data:
        _check_status(data["status"])
        if data["status"] == "applied" and not a.applied_date and "applied_date" not in data:
            data["applied_date"] = date.today()
    for k, v in data.items():
        setattr(a, k, v)
    db.commit()
    return _app_out(a)


@router.delete("/tracker/{aid}", status_code=204)
def tracker_delete(aid: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.delete(owned(db, JobApplication, aid, user, "Application"))
    db.commit()
