"""Career report assembly (deterministic). `assemble` is shared by the REST endpoint (data from DB)
and the Report Generation Agent (data from LangGraph state)."""
from datetime import datetime, timezone

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from .. import models as m
from .jobs import demo_jobs, match_jobs


def assemble(*, candidate: dict, quality=None, ats=None, gap=None, jobs=None, roadmap=None, interviews=None, github=None) -> dict:
    plan = []
    if quality:
        plan += quality.get("weaknesses", [])[:4]
    if ats:
        plan += ats.get("suggestions", [])[:4]
    if gap:
        high = [x["skill"] for x in gap.get("missing_skills", []) if x["priority"] == "High"][:5]
        if high:
            plan.append(f"Prioritise learning: {', '.join(high)}.")
    if github:
        plan += github.get("suggestions", [])[:3]
    if interviews and interviews.get("average_score") is not None and interviews["average_score"] < 70:
        plan.append("Practice more mock interviews; your average score is below 70.")

    parts = {"resume analysis": quality, "ats": ats, "skill gap": gap, "jobs": jobs, "roadmap": roadmap, "interviews": interviews, "github": github}
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "candidate": candidate,
        "resume_analysis": quality,
        "ats": ats,
        "skill_gap": gap,
        "jobs": jobs,
        "roadmap": {k: v for k, v in roadmap.items() if k != "tasks"} if roadmap else None,
        "interviews": interviews,
        "github": github,
        "improvement_plan": plan,
        "missing_sections": [k for k, v in parts.items() if not v],
        "summary": {
            "Resume quality": f"{quality.get('quality_score')}/100" if quality else "n/a",
            "ATS score (latest)": f"{ats.get('score')}/100" if ats else "n/a",
            "Skill match": f"{gap.get('match_percentage')}%" if gap else "n/a",
            "Interview average": f"{interviews['average_score']}/100" if interviews and interviews.get("average_score") is not None else "n/a",
            "GitHub portfolio": f"{github.get('portfolio_score')}/100" if github else "n/a",
        },
    }


def _latest(db: Session, model, user_id, **flt):
    q = select(model).where(model.user_id == user_id)
    for k, v in flt.items():
        q = q.where(getattr(model, k) == v)
    return db.scalars(q.order_by(desc(model.id)).limit(1)).first()


def build_report(db: Session, user: m.User, resume_id: int | None = None) -> dict:
    resume = db.get(m.Resume, resume_id) if resume_id else _latest(db, m.Resume, user.id)
    if not resume or resume.user_id != user.id:
        raise ValueError("Upload a resume first.")
    profile = resume.profile.data if resume.profile else {}
    qa = _latest(db, m.ResumeAnalysis, user.id, kind="resume", resume_id=resume.id)
    ats = _latest(db, m.ResumeAnalysis, user.id, kind="ats", resume_id=resume.id)
    gap = _latest(db, m.SkillGap, user.id, resume_id=resume.id)
    roadmap = _latest(db, m.CareerRoadmap, user.id)
    gh = _latest(db, m.GitHubProfile, user.id)
    sessions = list(db.scalars(select(m.InterviewSession).where(m.InterviewSession.user_id == user.id, m.InterviewSession.finished.is_(True))))

    iv = None
    if sessions:
        scores = [s.score for s in sessions if s.score is not None]
        iv = {"sessions": len(sessions), "average_score": round(sum(scores) / len(scores), 1) if scores else None,
              "best": max(scores) if scores else None, "roles": sorted({s.role for s in sessions})}
    jobs = match_jobs(profile["skills"], demo_jobs())[:8] if profile.get("skills") else None
    return assemble(
        candidate={"name": profile.get("name") or user.full_name, "email": profile.get("email") or user.email, "target_role": user.target_role},
        quality=qa.data if qa else None, ats=ats.data if ats else None, gap=gap.data if gap else None, jobs=jobs,
        roadmap=roadmap.data if roadmap else None, interviews=iv, github=gh.data if gh else None,
    )
