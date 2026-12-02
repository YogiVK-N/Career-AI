"""Skill-gap analysis and rule-based roadmap generation (deterministic)."""
from .skills import category_of, extract_skills, extract_soft_skills, resources_for, role_requirements

# estimated learning days for a skill, by category (used to schedule the roadmap)
_DAYS = {"Language": 12, "Frontend": 8, "Backend": 10, "Database": 7, "DevOps": 7, "Cloud": 10, "AI/ML": 12,
         "Data": 8, "Testing": 6, "Process": 3, "CS Fundamentals": 14, "Security": 8, "Mobile": 14, "Other": 7}


def compute_gap(candidate_skills: list[str], candidate_soft: list[str], jd_text: str = "", role: str = "") -> dict:
    """Compare candidate skills with JD text and/or a known role profile."""
    required: list[str] = []
    nice: list[str] = []
    source = []
    if jd_text.strip():
        required = extract_skills(jd_text)
        source.append("job description")
    rr = role_requirements(role)
    if rr:
        req, opt = rr
        if not required:  # role profile is the primary source only when no JD
            required = list(req)
            nice = list(opt)
        else:  # with a JD, role profile only contributes nice-to-haves
            nice = [s for s in (*req, *opt) if s not in required]
        source.append(f"role profile ({role})")
    if not required and not nice:
        return {"error": "Provide a job description or a recognised target role (e.g. 'Backend Developer')."}

    have = set(candidate_skills)
    present = [s for s in required if s in have]
    missing_required = [s for s in required if s not in have]
    missing_nice = [s for s in nice if s not in have]

    # priority: High = required & core, Medium = required (non-core category) , Low = nice-to-have
    def prio(skill, is_required):
        if not is_required:
            return "Low"
        return "High" if category_of(skill) in {"Language", "Backend", "Frontend", "Database", "AI/ML", "CS Fundamentals", "Data"} else "Medium"

    missing = [{"skill": s, "category": category_of(s), "priority": prio(s, True), "resources": resources_for(s)} for s in missing_required]
    missing += [{"skill": s, "category": category_of(s), "priority": "Low", "resources": resources_for(s)} for s in missing_nice]
    order = {"High": 0, "Medium": 1, "Low": 2}
    missing.sort(key=lambda m: order[m["priority"]])

    jd_soft = extract_soft_skills(jd_text) if jd_text else ["Communication", "Teamwork", "Problem Solving"]
    soft_missing = [s for s in jd_soft if s not in candidate_soft]
    match_pct = round(100 * len(present) / len(required)) if required else 0

    return {
        "target": role or "Job description",
        "sources": source,
        "required_skills": required,
        "existing_skills": present,
        "extra_skills": [s for s in candidate_skills if s not in required],
        "missing_skills": missing,
        "missing_soft_skills": soft_missing,
        "match_percentage": match_pct,
    }


def build_roadmap(gap: dict, days: int, target: str) -> dict:
    """Schedule missing skills (High -> Low priority) across `days` days. Deterministic.

    Each day has a learning task; every 7th day is a project/review day; the last week is
    reserved for a capstone project and interview prep.
    """
    assert days in (30, 60, 90)
    missing = gap.get("missing_skills", [])
    # budget: reserve last 7 days for capstone/interview prep
    learn_days = days - 7
    skills = [m for m in missing]
    if not skills:
        skills = [{"skill": "Advanced Practice", "category": "Other", "priority": "Medium", "resources": [{"title": "LeetCode", "url": "https://leetcode.com/problemset/"}]}]
    # proportional allocation by estimated need, never fewer than 3 days each
    need = [_DAYS.get(s["category"], 7) for s in skills]
    selected, used = [], 0
    for s, n in zip(skills, need):
        n = min(n, max(3, learn_days // 3))
        if used + n > learn_days:
            n = learn_days - used
        if n < 3:
            break
        selected.append((s, n))
        used += n
    if selected and used < learn_days:  # spread leftover days over the highest-priority skills
        extra = learn_days - used
        i = 0
        while extra > 0:
            s, n = selected[i % len(selected)]
            selected[i % len(selected)] = (s, n + 1)
            extra -= 1
            i += 1

    tasks, weeks = [], []
    day = 1
    for s, n in selected:
        name = s["skill"]
        res = s["resources"][0]
        for k in range(n):
            if day > learn_days:
                break
            if day % 7 == 0:
                title = f"Review & mini-project: apply {name} in a small hands-on exercise"
                kind = "project"
            elif k == 0:
                title = f"Start {name}: read '{res['title']}' and set up your environment"
                kind = "learn"
            elif k == n - 1:
                title = f"Consolidate {name}: build and push a small demo to GitHub"
                kind = "project"
            elif k % 3 == 2:
                title = f"Practice {name}: solve 3 exercises / coding problems"
                kind = "practice"
            else:
                title = f"Learn {name}: continue '{res['title']}' (take notes, code along)"
                kind = "learn"
            tasks.append({"id": f"d{day}", "day": day, "skill": name, "kind": kind, "title": title, "resource": res})
            day += 1
    capstone = [
        "Plan a capstone project that uses your new skills (write README with problem, stack, features)",
        "Build core features of the capstone project",
        "Build remaining features and add tests",
        "Deploy / containerise the project and write a clear README with screenshots",
        "Update resume and LinkedIn with the new skills and project",
        "Practice interview questions for the role (technical + HR)",
        "Do a full mock interview and review weak areas",
    ]
    for i, t in enumerate(capstone):
        if day > days:
            break
        tasks.append({"id": f"d{day}", "day": day, "skill": "Capstone & interview prep", "kind": "project" if i < 5 else "practice",
                      "title": t, "resource": {"title": "LeetCode", "url": "https://leetcode.com/problemset/"} if i >= 5 else None})
        day += 1
    while day <= days:  # safety net for rounding
        tasks.append({"id": f"d{day}", "day": day, "skill": "Revision", "kind": "practice", "title": "Revise weak topics and practice coding problems", "resource": None})
        day += 1

    for w in range((days + 6) // 7):
        wt = [t for t in tasks if (t["day"] - 1) // 7 == w]
        skills_in = list(dict.fromkeys(t["skill"] for t in wt))
        weeks.append({"week": w + 1, "focus": skills_in, "milestone": f"By end of week {w + 1}: working knowledge of {', '.join(skills_in[:3])} with at least one small demo committed to GitHub."})

    projects = [f"Build a small project that demonstrates {s['skill']}" for s, _ in selected[:4]]
    projects.append(f"Capstone: an end-to-end project aligned with a {target or 'target'} role, deployed and documented")
    return {
        "target": target,
        "days": days,
        "generated_by": "rule-based",
        "tasks": tasks,
        "weeks": weeks,
        "project_recommendations": projects,
        "coding_practice": "Solve 1-2 problems per day on LeetCode/HackerRank: arrays, strings and hash maps first, then trees and dynamic programming.",
        "skills_covered": [s["skill"] for s, _ in selected],
    }
