"""ATS checker, skill gap, job recommendations, GitHub analyzer, full multi-agent workflow."""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from ..agents.graph import DEFAULT_INCLUDE, ORDER, run_agent, run_workflow
from ..database import get_db
from ..models import GitHubProfile, ResumeAnalysis, SkillGap, User
from ..security import get_current_user
from ..services.skills import ROLES
from .common import jd_text_from, latest_resume, raise_agent_errors

router = APIRouter(tags=["analysis"])


def _state(resume, user, jd_text="", role="", **extra):
    return {"resume_text": resume.text, "candidate_profile": resume.profile.data if resume.profile else {}, "jd_text": jd_text,
            "target_role": role or user.target_role, "use_llm": True, **extra}


# ---- ATS ----------------------------------------------------------------------
class ATSIn(BaseModel):
    resume_id: int | None = None
    jd_id: int | None = None
    jd_text: str | None = Field(default=None, max_length=20000)


@router.post("/ats/check")
def ats_check(body: ATSIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    resume = latest_resume(db, user, body.resume_id)
    jd = jd_text_from(db, user, body.jd_id, body.jd_text)
    if len(jd) < 30:
        raise HTTPException(422, "Provide a job description (at least 30 characters).")
    state = run_agent("ats_analysis", _state(resume, user, jd))
    raise_agent_errors(state, "ats_analysis")
    ats = state["ats"]
    row = ResumeAnalysis(user_id=user.id, resume_id=resume.id, jd_id=body.jd_id, kind="ats", score=ats["score"], data=ats)
    db.add(row)
    db.commit()
    return {"id": row.id, "resume_id": resume.id, **ats, "warnings": state.get("warnings", [])}


@router.get("/ats/history")
def ats_history(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(ResumeAnalysis).where(ResumeAnalysis.user_id == user.id, ResumeAnalysis.kind == "ats").order_by(desc(ResumeAnalysis.id)).limit(20))
    return [{"id": r.id, "resume_id": r.resume_id, "jd_id": r.jd_id, "score": r.score, "created_at": r.created_at.isoformat()} for r in rows]


# ---- Skill gap ---------------------------------------------------------------
class GapIn(BaseModel):
    resume_id: int | None = None
    jd_id: int | None = None
    jd_text: str | None = Field(default=None, max_length=20000)
    target_role: str | None = Field(default=None, max_length=255)


@router.get("/skills/roles")
def roles():
    return [{"role": r, "required": req, "nice_to_have": opt} for r, (req, opt) in ROLES.items()]


@router.post("/skills/gap")
def skill_gap(body: GapIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    resume = latest_resume(db, user, body.resume_id)
    jd = jd_text_from(db, user, body.jd_id, body.jd_text)
    state = run_agent("skill_analysis", _state(resume, user, jd, body.target_role or ""))
    raise_agent_errors(state, "skill_analysis")
    gap = state["skill_gap"]
    row = SkillGap(user_id=user.id, resume_id=resume.id, target=gap["target"], data=gap)
    db.add(row)
    db.commit()
    return {"id": row.id, "resume_id": resume.id, **gap}


@router.get("/skills/gap/latest")
def latest_gap(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.scalars(select(SkillGap).where(SkillGap.user_id == user.id).order_by(desc(SkillGap.id))).first()
    return {"id": row.id, "resume_id": row.resume_id, **row.data} if row else None


# ---- Jobs ---------------------------------------------------------------------
@router.get("/jobs/recommend")
def recommend_jobs(resume_id: int | None = None, location: str = "", experience: str = Query("", pattern="^(|fresher|junior|mid|senior)$"),
                   role: str = "", min_salary_lpa: float = 0, job_type: str = "", live: bool = False,
                   user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from ..services import jobs as jobs_svc

    resume = latest_resume(db, user, resume_id)
    skills = resume.profile.data.get("skills", []) if resume.profile else []
    pool = jobs_svc.demo_jobs()
    live_status = "not requested"
    if live:
        live_jobs = jobs_svc.fetch_live_jobs(role or user.target_role or " ".join(skills[:2]))
        live_status = f"{len(live_jobs)} live listings" if live_jobs else "live source unreachable or no results"
        pool = live_jobs + pool
    results = jobs_svc.match_jobs(skills, pool, location=location, experience=experience, role=role, min_salary_lpa=min_salary_lpa, job_type=job_type)
    return {"candidate_skills": skills, "live_status": live_status,
            "disclaimer": "Entries with source='demo' are illustrative examples, not real openings. Verify live listings on the employer's site before applying.",
            "jobs": results[:30]}


# ---- GitHub -------------------------------------------------------------------
class GitHubIn(BaseModel):
    username: str = Field(min_length=1, max_length=39)


@router.post("/github/analyze")
def github_analyze(body: GitHubIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    state = run_agent("github_analysis", {"github_username": body.username.strip().lstrip("@")})
    raise_agent_errors(state, "github_analysis")
    gh = state["github"]
    db.add(GitHubProfile(user_id=user.id, username=gh["username"], data=gh))
    db.commit()
    return gh


@router.get("/github/latest")
def github_latest(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.scalars(select(GitHubProfile).where(GitHubProfile.user_id == user.id).order_by(desc(GitHubProfile.id))).first()
    return row.data if row else None


# ---- Multi-agent workflow (LangGraph) ---------------------------------------
class WorkflowIn(BaseModel):
    resume_id: int | None = None
    jd_id: int | None = None
    jd_text: str | None = Field(default=None, max_length=20000)
    target_role: str | None = None
    company: str = ""
    github_username: str | None = None
    roadmap_days: int = Field(default=30)
    include: list[str] = Field(default_factory=lambda: list(DEFAULT_INCLUDE))
    use_llm: bool = True


@router.post("/agents/full-analysis")
def full_analysis(body: WorkflowIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Runs the LangGraph multi-agent workflow and stores its results. Never performs external actions."""
    bad = [i for i in body.include if i not in ORDER]
    if bad:
        raise HTTPException(422, f"Unknown agents: {bad}. Valid: {ORDER}")
    if body.roadmap_days not in (30, 60, 90):
        raise HTTPException(422, "roadmap_days must be 30, 60 or 90")
    from ..models import CareerRoadmap

    resume = latest_resume(db, user, body.resume_id)
    jd = jd_text_from(db, user, body.jd_id, body.jd_text)
    role = body.target_role or user.target_role
    include = list(body.include)
    if not jd and "ats_analysis" in include:
        include.remove("ats_analysis")
    if not (jd or role) and "skill_analysis" in include:
        include.remove("skill_analysis")
    gh_user = (body.github_username or user.github_username or "").lstrip("@")
    if not gh_user and "github_analysis" in include:
        include.remove("github_analysis")

    final = run_workflow({"resume_text": resume.text, "jd_text": jd, "target_role": role, "company": body.company, "github_username": gh_user,
                          "roadmap_days": body.roadmap_days, "include": include, "use_llm": body.use_llm, "interview_kind": "mixed", "interview_count": 8})
    # persist what was produced
    if final.get("ats"):
        db.add(ResumeAnalysis(user_id=user.id, resume_id=resume.id, jd_id=body.jd_id, kind="ats", score=final["ats"]["score"], data=final["ats"]))
    if final.get("skill_gap"):
        db.add(SkillGap(user_id=user.id, resume_id=resume.id, target=final["skill_gap"]["target"], data=final["skill_gap"]))
    if final.get("roadmap"):
        db.add(CareerRoadmap(user_id=user.id, target=final["roadmap"]["target"], days=final["roadmap"]["days"], data=final["roadmap"], completed_tasks=[]))
    if final.get("github"):
        db.add(GitHubProfile(user_id=user.id, username=final["github"]["username"], data=final["github"]))
    db.commit()
    keys = ["candidate_profile", "resume_quality", "ats", "skill_gap", "jobs", "roadmap", "interview_questions", "built_resume", "github", "cover_letter", "report"]
    return {"ran": final.get("completed", []), "errors": final.get("errors", []), "warnings": final.get("warnings", []), **{k: final.get(k) for k in keys}}
