"""Resume file validation, text extraction and structured-profile extraction."""
import io
import re

from .skills import extract_skills, extract_soft_skills

ALLOWED_EXT = {".pdf", ".docx"}


class ResumeFileError(ValueError):
    pass


def validate_upload(filename: str, data: bytes, max_mb: int) -> str:
    """Validate extension, size and magic bytes. Returns the lower-case extension."""
    name = (filename or "").lower()
    ext = "." + name.rsplit(".", 1)[-1] if "." in name else ""
    if ext not in ALLOWED_EXT:
        raise ResumeFileError("Only PDF and DOCX files are supported.")
    if not data:
        raise ResumeFileError("The uploaded file is empty.")
    if len(data) > max_mb * 1024 * 1024:
        raise ResumeFileError(f"File is larger than {max_mb} MB.")
    if ext == ".pdf" and not data.startswith(b"%PDF"):
        raise ResumeFileError("File content is not a valid PDF.")
    if ext == ".docx" and not data.startswith(b"PK"):
        raise ResumeFileError("File content is not a valid DOCX.")
    return ext


def extract_text(data: bytes, ext: str) -> str:
    try:
        text = _pdf_text(data) if ext == ".pdf" else _docx_text(data)
    except Exception as exc:
        raise ResumeFileError("Could not read the file. It may be corrupted or password-protected.") from exc
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if len(text) < 40:
        raise ResumeFileError(
            "No readable text found. Scanned/image-only resumes are not supported (no OCR) — upload a text-based PDF or DOCX."
        )
    return text


def _pdf_text(data: bytes) -> str:
    try:
        import pymupdf  # PyMuPDF

        with pymupdf.open(stream=data, filetype="pdf") as doc:
            text = "\n".join(page.get_text() for page in doc)
        if len(text.strip()) >= 40:
            return text
    except Exception:
        pass
    import pdfplumber  # fallback extractor

    with pdfplumber.open(io.BytesIO(data)) as pdf:
        return "\n".join((p.extract_text() or "") for p in pdf.pages)


def _docx_text(data: bytes) -> str:
    from docx import Document

    doc = Document(io.BytesIO(data))
    parts = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        for row in table.rows:
            parts.append(" | ".join(c.text.strip() for c in row.cells))
    return "\n".join(parts)


# ---------------------------------------------------------------- structure
SECTION_ALIASES = {
    "summary": ["summary", "professional summary", "profile", "objective", "career objective", "about me", "about"],
    "education": ["education", "academic background", "academics", "qualifications", "academic qualifications"],
    "experience": ["experience", "work experience", "professional experience", "employment", "internships", "internship experience", "work history"],
    "projects": ["projects", "academic projects", "personal projects", "key projects", "project work"],
    "skills": ["skills", "technical skills", "key skills", "core competencies", "skills & tools", "technologies", "tech stack"],
    "certifications": ["certifications", "certificates", "licenses", "courses", "training", "certifications & courses"],
    "achievements": ["achievements", "awards", "honors", "accomplishments", "extracurricular", "extracurricular activities", "positions of responsibility"],
}
_HEADER_LOOKUP = {a: sec for sec, al in SECTION_ALIASES.items() for a in al}

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE_RE = re.compile(r"(?<!\d)(?:\+?\d{1,3}[\s-]?)?(?:\(?\d{3,5}\)?[\s-]?)?\d{3,5}[\s-]?\d{4,5}(?!\d)")
URL_RE = re.compile(r"(?:https?://)?(?:www\.)?(?:linkedin\.com/in/|github\.com/)[\w\-./]+", re.I)
DEGREE_RE = re.compile(
    r"\b(b\.?\s?tech|b\.?\s?e\b|b\.?\s?sc|bca|mca|m\.?\s?tech|m\.?\s?sc|mba|b\.?\s?com|bachelor[^,\n]{0,40}|master[^,\n]{0,40}|ph\.?d|diploma|intermediate|higher secondary|ssc|hsc)\b",
    re.I,
)
YEAR_RE = re.compile(r"\b(19|20)\d{2}\b")
BULLET_RE = re.compile(r"^\s*[•\-–—*▪●◦·]\s*")
ACTION_VERBS = {
    "built", "developed", "designed", "implemented", "created", "led", "managed", "optimized", "improved",
    "reduced", "increased", "automated", "deployed", "integrated", "analyzed", "engineered", "launched",
    "architected", "collaborated", "delivered", "migrated", "refactored", "tested", "trained", "mentored",
}


def split_sections(text: str) -> dict[str, str]:
    sections: dict[str, list[str]] = {"header": []}
    current = "header"
    for line in text.splitlines():
        key = re.sub(r"[^a-z& ]", "", line.strip().lower()).strip()
        if key in _HEADER_LOOKUP and len(line.strip()) < 40:
            current = _HEADER_LOOKUP[key]
            sections.setdefault(current, [])
            continue
        sections.setdefault(current, []).append(line)
    return {k: "\n".join(v).strip() for k, v in sections.items() if "\n".join(v).strip()}


def _guess_name(header: str) -> str:
    for line in header.splitlines()[:6]:
        line = line.strip()
        if not line or EMAIL_RE.search(line) or re.search(r"\d", line) or len(line) > 50:
            continue
        if len(line.split()) <= 4 and re.fullmatch(r"[A-Za-z .'\-]+", line):
            return line.title() if line.isupper() else line
    return ""


def _items(section_text: str, max_items: int = 12) -> list[str]:
    """Split a section into entries: bullet groups or blank-line separated blocks."""
    if not section_text:
        return []
    blocks = [b.strip() for b in re.split(r"\n\s*\n", section_text) if b.strip()]
    if len(blocks) <= 1:
        lines = [BULLET_RE.sub("", l).strip() for l in section_text.splitlines() if l.strip()]
        blocks = lines
    return blocks[:max_items]


def bullet_lines(text: str) -> list[str]:
    return [BULLET_RE.sub("", l).strip() for l in text.splitlines() if BULLET_RE.match(l) and len(l.strip()) > 8]


def parse_resume(text: str) -> dict:
    """Heuristic structured extraction (no LLM). Returns the candidate profile dict."""
    sections = split_sections(text)
    header = sections.get("header", text[:400])
    email = EMAIL_RE.search(text)
    phone = next((m.group().strip() for m in PHONE_RE.finditer(header) if len(re.sub(r"\D", "", m.group())) >= 10), "")
    links = list(dict.fromkeys(m.group() for m in URL_RE.finditer(text)))

    education = []
    for block in _items(sections.get("education", ""), 6):
        deg = DEGREE_RE.search(block)
        yrs = YEAR_RE.findall(block)
        education.append({
            "text": block.replace("\n", " ")[:300],
            "degree": deg.group().strip() if deg else "",
            "years": [m.group() for m in re.finditer(r"\b(?:19|20)\d{2}\b", block)][:2],
        })

    skills_text = sections.get("skills", "")
    skills = extract_skills(text)  # whole resume: skills also appear in projects/experience
    listed = extract_skills(skills_text)

    def with_skills(items: list[str]) -> list[dict]:
        return [{"text": i[:600], "skills": extract_skills(i)} for i in items]

    return {
        "name": _guess_name(header),
        "email": email.group() if email else "",
        "phone": phone,
        "links": links,
        "summary": sections.get("summary", "")[:600],
        "education": education,
        "skills": skills,
        "skills_listed_in_skills_section": listed,
        "soft_skills": extract_soft_skills(text),
        "experience": with_skills(_items(sections.get("experience", ""), 8)),
        "projects": with_skills(_items(sections.get("projects", ""), 8)),
        "certifications": _items(sections.get("certifications", ""), 12),
        "achievements": _items(sections.get("achievements", ""), 8),
        "sections_found": [k for k in sections if k != "header"],
        "word_count": len(text.split()),
        "extraction_method": "rule-based",
    }


# ---------------------------------------------------------------- quality analysis
def analyze_resume_quality(text: str, profile: dict) -> dict:
    """Deterministic strengths/weaknesses based on measurable resume properties."""
    strengths, weaknesses = [], []
    words = profile["word_count"]
    bullets = bullet_lines(text)
    quantified = [b for b in bullets if re.search(r"\d+\s*(%|x|k|\+|users|ms|hours|projects|requests)|\$\s?\d|\d{2,}", b)]
    verb_bullets = [b for b in bullets if b.split()[0].lower().rstrip(",") in ACTION_VERBS]

    def check(cond, good, bad):
        (strengths if cond else weaknesses).append(good if cond else bad)

    check(bool(profile["email"]) and bool(profile["phone"]), "Contact details (email and phone) are present.", "Email or phone number is missing or not detectable.")
    check(bool(profile["links"]), "Professional links (LinkedIn/GitHub) are included.", "No LinkedIn or GitHub link found — recruiters expect one for tech roles.")
    check(bool(profile["summary"]), "Has a professional summary/objective.", "No summary or objective section — add 2-3 lines tailored to your target role.")
    check(bool(profile["education"]), "Education section detected.", "Education section not detected.")
    check(len(profile["skills"]) >= 8, f"Good breadth of technical skills ({len(profile['skills'])} detected).", f"Only {len(profile['skills'])} technical skills detected — list your tools and technologies explicitly.")
    check(bool(profile["projects"]), "Projects section present.", "No projects section — add 2-3 projects with tech stack and outcomes.")
    check(bool(profile["experience"]) or bool(profile["projects"]), "Practical work (experience or projects) is demonstrated.", "No experience or projects found.")
    check(bool(profile["certifications"]), "Certifications listed.", "No certifications listed (optional, but helpful for freshers).")
    check(400 <= words <= 1100, f"Length is appropriate ({words} words).", f"Length ({words} words) is outside the typical 400-1100 word range for a resume.")
    if bullets:
        check(len(quantified) / len(bullets) >= 0.25, f"{len(quantified)} of {len(bullets)} bullets include measurable results.", f"Only {len(quantified)} of {len(bullets)} bullets include numbers/metrics — quantify impact (%, users, time saved).")
        check(len(verb_bullets) / len(bullets) >= 0.5, "Bullets start with strong action verbs.", "Many bullets don't start with action verbs (Built, Designed, Optimized...).")
    else:
        weaknesses.append("No bullet points detected — use bullets for experience and projects to improve readability and ATS parsing.")

    score = round(100 * len(strengths) / max(1, len(strengths) + len(weaknesses)))
    return {
        "quality_score": score,
        "strengths": strengths,
        "weaknesses": weaknesses,
        "metrics": {"bullets": len(bullets), "quantified_bullets": len(quantified), "action_verb_bullets": len(verb_bullets), "words": words},
    }
