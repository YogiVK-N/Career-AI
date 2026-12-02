"""LangGraph workflow wiring all agents through a shared CareerState.

Order: resume_parser -> ats_analysis -> skill_analysis -> job_recommendation -> career_roadmap
       -> interview_preparation -> github_analysis -> resume_builder -> cover_letter -> report_generation

Conditional edges skip any agent not listed in state["include"] (resume_parser and report_generation
always run). Agents whose inputs are missing record an error and the graph carries on.
The workflow only produces results; it never submits applications or sends email (no external actions).
"""
from functools import lru_cache

from langgraph.graph import END, START, StateGraph

from .nodes import AGENTS
from .state import CareerState

ORDER = [
    "resume_parser", "ats_analysis", "skill_analysis", "job_recommendation", "career_roadmap",
    "interview_preparation", "github_analysis", "resume_builder", "cover_letter", "report_generation",
]
ALWAYS = {"resume_parser", "report_generation"}
DEFAULT_INCLUDE = ["ats_analysis", "skill_analysis", "job_recommendation", "career_roadmap", "github_analysis"]


def _next_after(idx: int):
    def router(state: CareerState) -> str:
        wanted = set(state.get("include") or DEFAULT_INCLUDE) | ALWAYS
        for name in ORDER[idx + 1:]:
            if name in wanted:
                return name
        return END

    return router


@lru_cache(maxsize=1)
def build_graph():
    g = StateGraph(CareerState)
    for name in ORDER:
        g.add_node(name, AGENTS[name])
    g.add_edge(START, "resume_parser")
    for i, name in enumerate(ORDER):
        targets = {n: n for n in ORDER[i + 1:]}
        targets[END] = END
        g.add_conditional_edges(name, _next_after(i), targets)
    return g.compile()


def run_workflow(initial: CareerState) -> CareerState:
    initial.setdefault("completed", [])
    initial.setdefault("errors", [])
    initial.setdefault("warnings", [])
    return build_graph().invoke(initial)


def run_agent(name: str, state: CareerState) -> CareerState:
    """Run ONE agent on a state (used by individual REST endpoints so they share the agent code)."""
    out = AGENTS[name](state)
    merged = dict(state)
    for k, v in out.items():
        merged[k] = (merged.get(k, []) + v) if k in ("completed", "errors", "warnings") else v
    return merged
