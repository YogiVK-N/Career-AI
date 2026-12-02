import operator
from typing import Annotated, Any, TypedDict


class CareerState(TypedDict, total=False):
    """Shared LangGraph state. Each agent reads some keys and writes others.

    inputs (set by caller)
      resume_text, jd_text, target_role, github_username, roadmap_days, interview_kind,
      interview_count, company, include (list of agent names to run)
    outputs (written by agents)
      candidate_profile, resume_quality, ats, skill_gap, jobs, roadmap, interview_questions,
      built_resume, github, cover_letter, report
    bookkeeping (reducers append across nodes)
      completed, errors, warnings
    """

    resume_text: str
    jd_text: str
    target_role: str
    company: str
    github_username: str
    roadmap_days: int
    interview_kind: str
    interview_count: int
    use_llm: bool
    include: list[str]

    candidate_profile: dict[str, Any]
    resume_quality: dict[str, Any]
    ats: dict[str, Any]
    skill_gap: dict[str, Any]
    jobs: list[dict[str, Any]]
    roadmap: dict[str, Any]
    interview_questions: list[dict[str, Any]]
    built_resume: dict[str, Any]
    github: dict[str, Any]
    cover_letter: str
    report: dict[str, Any]

    completed: Annotated[list[str], operator.add]
    errors: Annotated[list[dict[str, str]], operator.add]
    warnings: Annotated[list[dict[str, str]], operator.add]
