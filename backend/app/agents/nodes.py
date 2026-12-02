"""The ten specialised agents. Each is a function  state -> partial state  with:
  * a declared input contract (`requires`) checked before running
  * a single responsibility and declared outputs (`produces`)
  * error handling: failures are recorded in state["errors"], never raised, so the graph keeps going
  * structured results (plain dicts, JSON-serialisable)

Deterministic work (scoring, matching, scheduling) is plain Python. The LLM is called only where
language understanding/generation is needed, and only if configured.
"""
import functools
import logging
from typing import Callable

from ..config import get_settings
from ..services import ai, ats as ats_svc, gap as gap_svc, github as gh_svc, jobs as jobs_svc, parser, report as report_svc
from ..services.llm import LLMError, LLMNotConfigured
from .state import CareerState

log = logging.getLogger("agents")


class AgentInputError(ValueError):
    """Caller supplied unusable input (reported as a 422, not a server error)."""


def agent(name: str, requires: list[str], produces: list[str]) -> Callable:
    def deco(fn):
        @functools.wraps(fn)
        def wrapper(state: CareerState) -> dict:
            missing = [k for k in requires if not state.get(k)]
            if missing:
                return {"errors": [{"agent": name, "error": f"Missing input: {', '.join(missing)}", "kind": "input"}]}
            try:
                out = fn(state) or {}
                out["completed"] = [name]
                return out
            except AgentInputError as exc:
                return {"errors": [{"agent": name, "error": str(exc), "kind": "input"}]}
            except LLMNotConfigured as exc:
                return {"errors": [{"agent": name, "error": str(exc), "kind": "llm_not_configured"}]}
            except LLMError as exc:
                return {"errors": [{"agent": name, "error": str(exc), "kind": "llm_error"}]}
            except gh_svc.GitHubError as exc:
                return {"errors": [{"agent": name, "error": str(exc), "kind": "github", "status": str(exc.status)}]}
            except Exception as exc:  # noqa: BLE001 - agents must never crash the workflow
                log.exception("Agent %s failed", name)
                return {"errors": [{"agent": name, "error": f"{type(exc).__name__}: {exc}", "kind": "unexpected"}]}

        wrapper.agent_name = name
        wrapper.requires = requires
        wrapper.produces = produces
        return wrapper

    return deco


# 1 -------------------------------------------------------------------------
@agent("resume_parser", requires=["resume_text"], produces=["candidate_profile", "resume_quality"])
def resume_parser_agent(state: CareerState) -> dict:
    """Input: resume_text. Output: structured candidate profile + quality assessment."""
    text = state["resume_text"]
    profile = parser.parse_resume(text)
    warnings = []
    if get_settings().llm_configured and state.get("use_llm", True):
        try:
            refined = ai.refine_profile(text, profile)
            for key in ("name", "email", "phone", "summary"):
                if refined.get(key):
                    profile[key] = refined[key]
            for key in ("education", "experience", "projects", "certifications", "achievements", "links"):
                if refined.get(key):
                    profile[key] = refined[key]
            # keep skills found by the deterministic taxonomy (auditable), add any in refined text
            profile["extraction_method"] = "rule-based + LLM refinement"
        except (LLMError, LLMNotConfigured) as exc:
            warnings.append({"agent": "resume_parser", "warning": f"LLM refinement skipped: {exc}"})
    quality = parser.analyze_resume_quality(text, profile)
    if get_settings().llm_configured and state.get("use_llm", True):
        try:
            quality["ai_insights"] = ai.resume_insights(text, profile)
        except (LLMError, LLMNotConfigured) as exc:
            warnings.append({"agent": "resume_parser", "warning": f"AI insights skipped: {exc}"})
    return {"candidate_profile": profile, "resume_quality": quality, "warnings": warnings}


# 2 -------------------------------------------------------------------------
@agent("ats_analysis", requires=["resume_text", "candidate_profile", "jd_text"], produces=["ats"])
def ats_analysis_agent(state: CareerState) -> dict:
    """Input: resume + JD. Output: explainable ATS score, missing keywords, suggestions."""
    result = ats_svc.compute_ats(state["resume_text"], state["candidate_profile"], state["jd_text"])
    warnings = []
    if get_settings().llm_configured and state.get("use_llm", True):
        try:
            extra = ai.ats_suggestions(state["resume_text"], state["jd_text"], result)
            result["ai_suggestions"] = extra
        except (LLMError, LLMNotConfigured) as exc:
            warnings.append({"agent": "ats_analysis", "warning": f"AI suggestions skipped: {exc}"})
    return {"ats": result, "warnings": warnings}


# 3 -------------------------------------------------------------------------
@agent("skill_analysis", requires=["candidate_profile"], produces=["skill_gap"])
def skill_analysis_agent(state: CareerState) -> dict:
    """Input: profile + (JD text or target role). Output: prioritised skill gap with resources."""
    p = state["candidate_profile"]
    gap = gap_svc.compute_gap(p.get("skills", []), p.get("soft_skills", []), state.get("jd_text", ""), state.get("target_role", ""))
    if "error" in gap:
        raise AgentInputError(gap["error"])
    return {"skill_gap": gap}


# 4 -------------------------------------------------------------------------
@agent("job_recommendation", requires=["candidate_profile"], produces=["jobs"])
def job_recommendation_agent(state: CareerState) -> dict:
    """Input: profile skills. Output: ranked jobs (demo data is labelled source='demo')."""
    skills = state["candidate_profile"].get("skills", [])
    pool = jobs_svc.demo_jobs()
    warnings = []
    role = state.get("target_role", "")
    if role and state.get("use_live_jobs"):
        live = jobs_svc.fetch_live_jobs(role)
        if live:
            pool = live + pool
        else:
            warnings.append({"agent": "job_recommendation", "warning": "Live job source unreachable; showing demo data only."})
    return {"jobs": jobs_svc.match_jobs(skills, pool)[:15], "warnings": warnings}


# 5 -------------------------------------------------------------------------
@agent("career_roadmap", requires=["skill_gap"], produces=["roadmap"])
def career_roadmap_agent(state: CareerState) -> dict:
    """Input: skill gap + horizon. Output: day-by-day roadmap. Schedule is deterministic; LLM (optional) rewrites task wording."""
    days = state.get("roadmap_days", 30)
    if days not in (30, 60, 90):
        raise AgentInputError("roadmap_days must be 30, 60 or 90")
    rm = gap_svc.build_roadmap(state["skill_gap"], days, state["skill_gap"].get("target", ""))
    warnings = []
    if state.get("use_llm") and get_settings().llm_configured:
        try:
            rm = ai.enrich_roadmap(rm, state["skill_gap"], state.get("candidate_profile", {}))
        except (LLMError, LLMNotConfigured) as exc:
            warnings.append({"agent": "career_roadmap", "warning": f"LLM task wording skipped: {exc}"})
    return {"roadmap": rm, "warnings": warnings}


# 6 -------------------------------------------------------------------------
@agent("interview_preparation", requires=["target_role"], produces=["interview_questions"])
def interview_preparation_agent(state: CareerState) -> dict:
    """Input: role (+profile). Output: interview questions generated by the LLM (requires API key)."""
    qs = ai.generate_questions(state["target_role"], state.get("interview_kind", "mixed"), state.get("interview_count", 8), state.get("candidate_profile"))
    if not qs:
        raise LLMError("The model returned no questions")
    return {"interview_questions": qs}


# 7 -------------------------------------------------------------------------
@agent("resume_builder", requires=["resume_text", "candidate_profile"], produces=["built_resume"])
def resume_builder_agent(state: CareerState) -> dict:
    """Input: profile (+JD). Output: ATS-friendly structured resume (LLM). Rendered to PDF by the API."""
    built = ai.build_resume(state["candidate_profile"], state["resume_text"], state.get("jd_text", ""), state.get("target_role", ""))
    return {"built_resume": built}


# 8 -------------------------------------------------------------------------
@agent("github_analysis", requires=["github_username"], produces=["github"])
def github_analysis_agent(state: CareerState) -> dict:
    """Input: public username. Output: portfolio analysis from the GitHub REST API."""
    return {"github": gh_svc.analyze(state["github_username"])}


# 9 -------------------------------------------------------------------------
@agent("cover_letter", requires=["candidate_profile", "jd_text"], produces=["cover_letter"])
def cover_letter_agent(state: CareerState) -> dict:
    """Input: profile + JD. Output: editable draft cover letter (LLM). Nothing is sent anywhere."""
    text = ai.cover_letter(state["candidate_profile"], state.get("resume_text", ""), state["jd_text"], state.get("company", ""), state.get("target_role", ""), "professional")
    return {"cover_letter": text}


# 10 ------------------------------------------------------------------------
@agent("report_generation", requires=["candidate_profile"], produces=["report"])
def report_generation_agent(state: CareerState) -> dict:
    """Input: everything produced so far. Output: consolidated report (rendered to PDF by the API)."""
    p = state["candidate_profile"]
    rep = report_svc.assemble(
        candidate={"name": p.get("name"), "email": p.get("email"), "target_role": state.get("target_role", "")},
        quality=state.get("resume_quality"), ats=state.get("ats"), gap=state.get("skill_gap"), jobs=state.get("jobs"),
        roadmap=state.get("roadmap"), interviews=None, github=state.get("github"),
    )
    return {"report": rep}


AGENTS = {
    "resume_parser": resume_parser_agent,
    "ats_analysis": ats_analysis_agent,
    "skill_analysis": skill_analysis_agent,
    "job_recommendation": job_recommendation_agent,
    "career_roadmap": career_roadmap_agent,
    "interview_preparation": interview_preparation_agent,
    "resume_builder": resume_builder_agent,
    "github_analysis": github_analysis_agent,
    "cover_letter": cover_letter_agent,
    "report_generation": report_generation_agent,
}
