from fastapi import HTTPException
from sqlalchemy.orm import Session

from ..models import JobDescription, Resume, User
from ..services.llm import LLMError, LLMNotConfigured


def owned(db: Session, model, obj_id: int, user: User, label: str = "Item"):
    """Fetch a row and make sure it belongs to the user (404 either way, to avoid leaking existence)."""
    obj = db.get(model, obj_id)
    if not obj or obj.user_id != user.id:
        raise HTTPException(404, f"{label} not found")
    return obj


def latest_resume(db: Session, user: User, resume_id: int | None) -> Resume:
    from sqlalchemy import desc, select

    if resume_id:
        return owned(db, Resume, resume_id, user, "Resume")
    r = db.scalars(select(Resume).where(Resume.user_id == user.id).order_by(desc(Resume.id)).limit(1)).first()
    if not r:
        raise HTTPException(400, "Upload a resume first.")
    return r


def jd_text_from(db: Session, user: User, jd_id: int | None, jd_text: str | None) -> str:
    if jd_text and jd_text.strip():
        return jd_text.strip()
    if jd_id:
        return owned(db, JobDescription, jd_id, user, "Job description").text
    return ""


def raise_agent_errors(state: dict, agent_name: str):
    """Translate an agent error recorded in state into an HTTP error."""
    for e in state.get("errors", []):
        if e["agent"] != agent_name:
            continue
        kind = e.get("kind")
        code = {"llm_not_configured": 503, "llm_error": 502, "input": 422, "github": int(e.get("status", 502))}.get(kind, 500 if kind == "unexpected" else 422)
        raise HTTPException(code, e["error"])


def llm_guard(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except LLMNotConfigured as exc:
        raise HTTPException(503, str(exc))
    except LLMError as exc:
        raise HTTPException(502, str(exc))
