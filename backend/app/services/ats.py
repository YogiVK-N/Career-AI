"""ATS compatibility scoring. Fully deterministic and explainable.

Estimated score (0-100) =
  50 pts  keyword/skill match   (JD skills + important JD terms found in resume)
  20 pts  semantic similarity   (sentence-transformers if installed, else TF-IDF cosine)
  15 pts  section completeness  (contact, summary, education, experience/projects, skills)
  15 pts  formatting & content  (length, bullets, action verbs, metrics)

This is an *estimate*: real ATS products use proprietary rules.
"""
import math
import re
from collections import Counter

from .parser import ACTION_VERBS, bullet_lines
from .skills import extract_skills, extract_soft_skills, resources_for

STOP = set("""a an the and or of to in for on with by at from as is are be this that these those will you your we our they their it its
have has had can could should would may might must not but if then than such into over under about across per via using use used
work working experience experienced years year strong good excellent ability able knowledge understanding etc including
looking join role responsibilities requirements required preferred skills skill candidate team teams company job position
plus must-have nice-to-have apply opportunity responsible responsibilities willing within also well new""".split())

_WORD = re.compile(r"[A-Za-z][A-Za-z+#.\-]{1,}")


def tokens(text: str) -> list[str]:
    return [w.lower().strip(".-") for w in _WORD.findall(text) if w.lower() not in STOP and len(w) > 2]


def important_terms(jd_text: str, top: int = 25) -> list[str]:
    """Frequent non-skill JD terms (unigrams + bigrams) used as extra keywords."""
    toks = tokens(jd_text)
    uni = Counter(toks)
    bi = Counter(f"{a} {b}" for a, b in zip(toks, toks[1:]))
    cand = [(t, c) for t, c in bi.items() if c >= 2] + [(t, c) for t, c in uni.items() if c >= 2]
    cand.sort(key=lambda x: (-x[1], -len(x[0])))
    seen, out = set(), []
    skill_words = {s.lower() for s in extract_skills(jd_text)}
    for term, _ in cand:
        if term in skill_words or any(term in o or o in term for o in out):
            continue
        out.append(term)
        if len(out) >= top:
            break
    return out


def tfidf_cosine(a: str, b: str) -> float:
    ta, tb = Counter(tokens(a)), Counter(tokens(b))
    if not ta or not tb:
        return 0.0
    vocab = set(ta) | set(tb)
    # 2-document IDF: terms in both docs get lower weight than distinctive terms
    idf = {w: math.log(3 / (1 + (w in ta) + (w in tb))) + 1 for w in vocab}
    va = {w: ta[w] * idf[w] for w in ta}
    vb = {w: tb[w] * idf[w] for w in tb}
    dot = sum(va[w] * vb.get(w, 0) for w in va)
    na = math.sqrt(sum(v * v for v in va.values()))
    nb = math.sqrt(sum(v * v for v in vb.values()))
    return dot / (na * nb) if na and nb else 0.0


_ST_MODEL = None


def semantic_similarity(a: str, b: str) -> tuple[float, str]:
    """Returns (similarity 0-1, method). Uses sentence-transformers when available."""
    global _ST_MODEL
    try:
        if _ST_MODEL is None:
            from sentence_transformers import SentenceTransformer

            _ST_MODEL = SentenceTransformer("all-MiniLM-L6-v2")
        from sentence_transformers import util

        emb = _ST_MODEL.encode([a[:4000], b[:4000]], convert_to_tensor=True)
        return max(0.0, float(util.cos_sim(emb[0], emb[1]))), "sentence-transformers (all-MiniLM-L6-v2)"
    except Exception:
        return tfidf_cosine(a, b), "tf-idf cosine"


def compute_ats(resume_text: str, profile: dict, jd_text: str) -> dict:
    resume_low = resume_text.lower()
    jd_skills = extract_skills(jd_text)
    res_skills = set(profile.get("skills") or extract_skills(resume_text))
    matched_skills = [s for s in jd_skills if s in res_skills]
    missing_skills = [s for s in jd_skills if s not in res_skills]

    terms = important_terms(jd_text)
    matched_terms = [t for t in terms if t in resume_low]
    missing_terms = [t for t in terms if t not in resume_low]

    # --- keyword (50): skills weigh 80%, extra terms 20%
    skill_ratio = len(matched_skills) / len(jd_skills) if jd_skills else None
    term_ratio = len(matched_terms) / len(terms) if terms else None
    if skill_ratio is None and term_ratio is None:
        kw_ratio = 0.0
    elif skill_ratio is None:
        kw_ratio = term_ratio
    elif term_ratio is None:
        kw_ratio = skill_ratio
    else:
        kw_ratio = 0.8 * skill_ratio + 0.2 * term_ratio
    keyword_pts = round(50 * kw_ratio, 1)

    # --- semantic (20): raw cosine is typically 0.1-0.6 for related docs; scale so 0.5 => full marks
    sim, sim_method = semantic_similarity(resume_text, jd_text)
    semantic_pts = round(20 * min(1.0, sim / 0.5), 1)

    # --- sections (15)
    found = set(profile.get("sections_found", []))
    checks = {
        "Contact info": bool(profile.get("email")) and bool(profile.get("phone")),
        "Summary": "summary" in found,
        "Education": "education" in found,
        "Experience or projects": bool({"experience", "projects"} & found),
        "Skills section": "skills" in found,
    }
    section_pts = round(15 * sum(checks.values()) / len(checks), 1)

    # --- formatting/content (15)
    bullets = bullet_lines(resume_text)
    words = len(resume_text.split())
    fmt_checks = {
        "Reasonable length (350-1100 words)": 350 <= words <= 1100,
        "Uses bullet points": len(bullets) >= 5,
        "Action-verb bullets (>=50%)": bool(bullets) and sum(b.split()[0].lower() in ACTION_VERBS for b in bullets) / len(bullets) >= 0.5,
        "Quantified achievements (>=25% of bullets)": bool(bullets) and sum(bool(re.search(r"\d", b)) for b in bullets) / len(bullets) >= 0.25,
        "Plain-text parsable (no excessive special characters)": len(re.findall(r"[^\x00-\x7F]", resume_text)) / max(1, len(resume_text)) < 0.02,
    }
    format_pts = round(15 * sum(fmt_checks.values()) / len(fmt_checks), 1)

    total = round(keyword_pts + semantic_pts + section_pts + format_pts, 1)
    verdict = "Strong match" if total >= 75 else "Moderate match" if total >= 55 else "Weak match"

    suggestions = []
    if missing_skills:
        suggestions.append(f"Add the missing skills you genuinely have (or plan to learn): {', '.join(missing_skills[:8])}.")
    if missing_terms:
        suggestions.append(f"Mirror important job-description wording where truthful: {', '.join(missing_terms[:6])}.")
    for label, ok in {**checks, **fmt_checks}.items():
        if not ok:
            suggestions.append(f"Improve: {label}.")
    if sim < 0.2:
        suggestions.append("Overall wording is far from the job description — tailor your summary and project bullets to this role.")

    explanation = (
        f"Keyword match {keyword_pts}/50: {len(matched_skills)} of {len(jd_skills)} JD skills found"
        f"{f' and {len(matched_terms)} of {len(terms)} key JD terms' if terms else ''}. "
        f"Semantic similarity {semantic_pts}/20 ({sim_method}, cosine={sim:.2f}). "
        f"Sections {section_pts}/15. Formatting & content {format_pts}/15. This is an estimate; real ATS systems differ."
    )
    return {
        "score": total,
        "verdict": verdict,
        "breakdown": {
            "keyword_match": {"points": keyword_pts, "max": 50},
            "semantic_similarity": {"points": semantic_pts, "max": 20, "raw_cosine": round(sim, 3), "method": sim_method},
            "sections": {"points": section_pts, "max": 15, "checks": checks},
            "formatting": {"points": format_pts, "max": 15, "checks": fmt_checks},
        },
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "matched_keywords": matched_terms,
        "missing_keywords": missing_terms,
        "jd_soft_skills": extract_soft_skills(jd_text),
        "suggestions": suggestions,
        "explanation": explanation,
        "jd_skill_count": len(jd_skills),
    }
