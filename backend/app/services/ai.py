"""LLM-backed features. Every function calls the real model; nothing is canned.
Prompts instruct the model to use only facts present in the candidate's data (no invented experience)."""
import json

from . import llm

TRUTH_RULE = ("Use ONLY facts present in the candidate data. Never invent employers, degrees, dates, metrics or skills. "
              "If a number is not in the data, do not make one up.")


def _profile_brief(profile: dict, resume_text: str = "") -> str:
    slim = {k: profile.get(k) for k in ("name", "education", "skills", "experience", "projects", "certifications", "summary")}
    s = json.dumps(slim, ensure_ascii=False)[:6000]
    if resume_text:
        s += "\n\nRAW RESUME TEXT:\n" + resume_text[:6000]
    return s


def refine_profile(resume_text: str, rule_profile: dict) -> dict:
    """Resume Parser Agent (LLM step): fixes/extends the rule-based extraction."""
    system = ("You extract structured data from resumes. " + TRUTH_RULE)
    prompt = f"""Extract this resume into JSON with keys:
name, email, phone, links (list), summary, education (list of {{degree, institution, years, details}}),
experience (list of {{title, company, dates, bullets (list)}}), projects (list of {{name, tech, bullets (list)}}),
certifications (list of strings), achievements (list of strings).
Use empty strings/lists when absent.

RESUME:
{resume_text[:9000]}"""
    return llm.complete_json(system, prompt, 3500)


def resume_insights(resume_text: str, profile: dict) -> dict:
    system = "You are a senior technical recruiter giving honest, specific resume feedback. " + TRUTH_RULE
    prompt = f"""Review this candidate. Return JSON: {{"strengths": [..max 5..], "weaknesses": [..max 5..], "top_improvements": [..max 5 concrete rewrites or actions..]}}

{_profile_brief(profile, resume_text)}"""
    return llm.complete_json(system, prompt, 1500)


def ats_suggestions(resume_text: str, jd_text: str, ats: dict) -> list[str]:
    system = "You are an ATS/resume optimisation expert. " + TRUTH_RULE
    prompt = f"""Given the ATS result and job description, return JSON {{"suggestions": [up to 6 specific, actionable edits, each mentioning which resume section to change]}}.
Do not tell the candidate to claim skills they lack; suggest learning them or reframing existing experience honestly.

MISSING SKILLS: {ats['missing_skills']}
MISSING KEYWORDS: {ats['missing_keywords'][:10]}
JOB DESCRIPTION:
{jd_text[:3500]}
RESUME:
{resume_text[:3500]}"""
    return llm.complete_json(system, prompt, 1200).get("suggestions", [])


def generate_questions(role: str, kind: str, count: int, profile: dict | None) -> list[dict]:
    system = "You are an experienced interviewer."
    kinds = {"technical": "technical", "hr": "HR/behavioural", "mixed": "a mix of technical and HR/behavioural"}[kind]
    ctx = f"\nCandidate skills: {', '.join((profile or {}).get('skills', [])[:25])}" if profile else ""
    prompt = f"""Create {count} {kinds} interview questions for a {role} position.{ctx}
Order from easier to harder. Return JSON: {{"questions": [{{"question": str, "type": "technical"|"hr", "topic": str, "what_good_looks_like": str}}]}}"""
    qs = llm.complete_json(system, prompt, 2500).get("questions", [])
    return [{"index": i, **q} for i, q in enumerate(qs[:count])]


def evaluate_answer(role: str, question: dict, answer: str) -> dict:
    system = "You are a strict but fair interviewer scoring candidate answers."
    prompt = f"""Role: {role}
Question: {question['question']}
Reference of a good answer: {question.get('what_good_looks_like', '')}
Candidate answer: {answer[:3000]}

Score 0-10 (0 = no answer/irrelevant, 5 = partially correct, 8+ = strong). Return JSON:
{{"score": number, "feedback": str, "strengths": [str], "improvements": [str], "model_answer_outline": str}}"""
    out = llm.complete_json(system, prompt, 1200)
    out["score"] = max(0.0, min(10.0, float(out.get("score", 0))))
    return out


def build_resume(profile: dict, resume_text: str, jd_text: str = "", target_role: str = "") -> dict:
    system = "You write concise, ATS-friendly resumes. " + TRUTH_RULE
    tail = f"\nTailor wording and ordering to this job description (reuse its keywords only where the candidate genuinely has the skill):\n{jd_text[:3500]}" if jd_text else ""
    prompt = f"""Rewrite this candidate's resume content. Return JSON:
{{"name": str, "email": str, "phone": str, "location": str, "links": [str], "summary": str (2-3 sentences, target role: {target_role or 'as implied by data'}),
"skills": {{"Group name": [skills]}}, "experience": [{{"title","company","dates","bullets":[str]}}],
"projects": [{{"name","tech","bullets":[str]}}], "education": [{{"degree","institution","dates","details"}}], "certifications": [str]}}
Bullets: start with a strong action verb, one line each, keep any real numbers, do not add new ones.{tail}

{_profile_brief(profile, resume_text)}"""
    return llm.complete_json(system, prompt, 4000)


def improve_text(kind: str, text: str, role: str = "") -> dict:
    system = "You are a resume editor. " + TRUTH_RULE
    what = {"bullets": "Rewrite each of these experience/project bullets to be impactful: action verb first, specific, concise.",
            "summary": "Write a 2-3 sentence professional summary from this information."}[kind]
    prompt = f"""{what} Target role: {role or 'not specified'}.
Return JSON: {{"improved": [str]}} (one item per input line for bullets; a single item for summary). Do not invent metrics — if the input has no numbers, add a placeholder like "[add metric]" where a number would strengthen it.

INPUT:
{text[:4000]}"""
    return llm.complete_json(system, prompt, 1500)


def cover_letter(profile: dict, resume_text: str, jd_text: str, company: str, role: str, tone: str) -> str:
    system = "You write personalised, genuine cover letters. " + TRUTH_RULE
    prompt = f"""Write a {tone} cover letter (max 300 words, 3-4 short paragraphs, no placeholders except the signature name if unknown) for the {role or 'advertised'} position at {company or 'the company'}.
Connect 2-3 real projects/skills from the candidate to the job requirements. Plain text only, no markdown.

JOB DESCRIPTION:
{jd_text[:3500]}

{_profile_brief(profile, resume_text)}"""
    return llm.complete(system, prompt, 1200)


def chat(messages: list[dict], profile: dict | None, extras: dict) -> str:
    ctx = ""
    if profile:
        ctx = ("\nCandidate profile (for personalisation): " + json.dumps(
            {"name": profile.get("name"), "skills": profile.get("skills", [])[:30], "education": [e.get("text", "")[:120] for e in profile.get("education", [])][:2]},
            ensure_ascii=False))
    if extras:
        ctx += "\nLatest analysis results: " + json.dumps(extras, ensure_ascii=False)[:1500]
    system = ("You are an AI career coach for students, freshers and early-career developers. Give practical, honest, concise guidance on careers, "
              "programming languages, job search, interview preparation, technical skills and learning roadmaps. If you are unsure, say so. "
              "Never promise job outcomes." + ctx)
    clean = [{"role": m["role"], "content": m["content"][:4000]} for m in messages[-12:] if m["role"] in ("user", "assistant")]
    return llm.complete(system, clean, 1500)


def enrich_roadmap(roadmap: dict, gap: dict, profile: dict) -> dict:
    """Optional LLM pass: replaces generic task titles with specific, concrete daily tasks."""
    system = "You are a mentor writing a concrete study plan. " + TRUTH_RULE
    tasks = [{"id": t["id"], "day": t["day"], "skill": t["skill"], "title": t["title"]} for t in roadmap["tasks"]]
    prompt = f"""Improve the wording of these daily tasks so each is specific and actionable (name a concrete topic or exercise, e.g. "Build a CRUD API with FastAPI + SQLAlchemy"). Keep ids, days and skills unchanged.
Return JSON {{"tasks": [{{"id": str, "title": str}}]}} with one entry per input task.
Target: {roadmap['target']}. Candidate skills: {profile.get('skills', [])[:20]}. Missing: {[m['skill'] for m in gap.get('missing_skills', [])][:12]}

TASKS:
{json.dumps(tasks)[:9000]}"""
    new = {t["id"]: t["title"] for t in llm.complete_json(system, prompt, 4000).get("tasks", []) if "id" in t and "title" in t}
    for t in roadmap["tasks"]:
        if t["id"] in new:
            t["title"] = new[t["id"]]
    roadmap["generated_by"] = "rule-based schedule + LLM task wording"
    return roadmap
