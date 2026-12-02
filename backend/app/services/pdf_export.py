"""PDF generation with reportlab: ATS-friendly resume, cover letter and career report."""
import io
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import HRFlowable, ListFlowable, ListItem, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

_ss = getSampleStyleSheet()
BODY = ParagraphStyle("body", parent=_ss["Normal"], fontName="Helvetica", fontSize=10, leading=13.5, alignment=TA_LEFT)
H1 = ParagraphStyle("h1", parent=BODY, fontName="Helvetica-Bold", fontSize=18, leading=22, spaceAfter=2)
H2 = ParagraphStyle("h2", parent=BODY, fontName="Helvetica-Bold", fontSize=11.5, leading=14, spaceBefore=9, spaceAfter=2, textColor=colors.HexColor("#1e3a8a"))
H3 = ParagraphStyle("h3", parent=BODY, fontName="Helvetica-Bold", fontSize=10.5)
SMALL = ParagraphStyle("small", parent=BODY, fontSize=9, textColor=colors.HexColor("#444444"))


def p(text, style=BODY):
    return Paragraph(escape(str(text or "")).replace("\n", "<br/>"), style)


def _bullets(items, style=BODY):
    items = [i for i in items if i]
    if not items:
        return []
    return [ListFlowable([ListItem(p(i, style), leftIndent=12) for i in items], bulletType="bullet", start="•", leftIndent=12)]


def _doc(buf, title):
    return SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=15 * mm, bottomMargin=15 * mm, title=title, author="")


def _section(title):
    return [Paragraph(escape(title.upper()), H2), HRFlowable(width="100%", thickness=0.6, color=colors.HexColor("#9ca3af"), spaceAfter=3)]


def resume_pdf(r: dict) -> bytes:
    """r = {name, email, phone, location, links[], summary, skills{group:[...]} | [...], experience[{title, company, dates, bullets[]}],
    projects[{name, tech, bullets[]}], education[{degree, institution, dates, details}], certifications[]}"""
    buf = io.BytesIO()
    story = [p(r.get("name") or "Your Name", H1)]
    contact = " | ".join(x for x in [r.get("email"), r.get("phone"), r.get("location"), *(r.get("links") or [])] if x)
    if contact:
        story.append(p(contact, SMALL))
    if r.get("summary"):
        story += _section("Professional Summary") + [p(r["summary"])]
    skills = r.get("skills")
    if skills:
        story += _section("Skills")
        if isinstance(skills, dict):
            for g, v in skills.items():
                story.append(Paragraph(f"<b>{escape(g)}:</b> {escape(', '.join(v))}", BODY))
        else:
            story.append(p(", ".join(skills)))
    if r.get("experience"):
        story += _section("Experience")
        for e in r["experience"]:
            story.append(Paragraph(f"<b>{escape(e.get('title', ''))}</b>, {escape(e.get('company', ''))} <font color='#666666'>— {escape(e.get('dates', ''))}</font>", BODY))
            story += _bullets(e.get("bullets", []))
            story.append(Spacer(1, 3))
    if r.get("projects"):
        story += _section("Projects")
        for pr in r["projects"]:
            tech = f" <font color='#666666'>({escape(pr['tech'])})</font>" if pr.get("tech") else ""
            story.append(Paragraph(f"<b>{escape(pr.get('name', ''))}</b>{tech}", BODY))
            story += _bullets(pr.get("bullets", []))
            story.append(Spacer(1, 3))
    if r.get("education"):
        story += _section("Education")
        for ed in r["education"]:
            story.append(Paragraph(f"<b>{escape(ed.get('degree', ''))}</b>, {escape(ed.get('institution', ''))} <font color='#666666'>— {escape(ed.get('dates', ''))}</font>", BODY))
            if ed.get("details"):
                story.append(p(ed["details"], SMALL))
    if r.get("certifications"):
        story += _section("Certifications") + _bullets(r["certifications"])
    _doc(buf, f"{r.get('name', 'Resume')} - Resume").build(story)
    return buf.getvalue()


def cover_letter_pdf(text: str, name: str = "") -> bytes:
    buf = io.BytesIO()
    story = []
    if name:
        story += [p(name, H1), Spacer(1, 8)]
    for para in [x.strip() for x in text.split("\n\n") if x.strip()]:
        story += [p(para), Spacer(1, 8)]
    _doc(buf, "Cover Letter").build(story)
    return buf.getvalue()


def report_pdf(report: dict) -> bytes:
    """report = output of services.report.build_report"""
    buf = io.BytesIO()
    story = [p("AI Career Report", H1), p(f"{report.get('candidate', {}).get('name') or 'Candidate'} — generated {report.get('generated_at', '')[:10]}", SMALL)]

    def table(rows, widths=None):
        t = Table(rows, colWidths=widths, hAlign="LEFT")
        t.setStyle(TableStyle([("FONTNAME", (0, 0), (-1, -1), "Helvetica"), ("FONTSIZE", (0, 0), (-1, -1), 9),
                               ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#d1d5db")), ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f3f4f6")),
                               ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        return t

    s = report.get("summary", {})
    story += _section("Overview")
    story.append(table([[k, str(v)] for k, v in s.items()], [60 * mm, 110 * mm]))

    ra = report.get("resume_analysis")
    if ra:
        story += _section("1. Resume Analysis") + [p(f"Quality score: {ra.get('quality_score')}/100"), p("Strengths", H3)] + _bullets(ra.get("strengths", []))
        story += [p("Weaknesses", H3)] + _bullets(ra.get("weaknesses", []))
    ats = report.get("ats")
    if ats:
        story += _section("2. ATS Compatibility") + [p(f"Estimated score: {ats.get('score')}/100 ({ats.get('verdict')})"), p(ats.get("explanation", ""), SMALL)]
        story += [p("Missing skills: " + (", ".join(ats.get("missing_skills", [])) or "none"))] + _bullets(ats.get("suggestions", [])[:8])
    gap = report.get("skill_gap")
    if gap:
        story += _section("3. Skill Gap Analysis") + [p(f"Target: {gap.get('target')} — match {gap.get('match_percentage')}%"), p("Existing: " + (", ".join(gap.get("existing_skills", [])) or "none"))]
        story += [p(f"{m['priority']}: {m['skill']}") for m in gap.get("missing_skills", [])[:15]]
    jobs = report.get("jobs")
    if jobs:
        story += _section("4. Job Recommendations")
        story.append(p("Demo data is labeled as such; verify any listing before applying.", SMALL))
        story += [p(f"{j['title']} — {j['company']} ({j['location']}) — {j['match_score']}% match [{j['source']}]") for j in jobs[:8]]
    rm = report.get("roadmap")
    if rm:
        story += _section(f"5. Career Roadmap ({rm.get('days')} days)")
        for w in rm.get("weeks", []):
            story.append(p(f"Week {w['week']}: {w['milestone']}"))
        story += _bullets(rm.get("project_recommendations", []))
    iv = report.get("interviews")
    if iv:
        story += _section("6. Interview Performance") + [p(f"Sessions: {iv.get('sessions')} — average score {iv.get('average_score')}/100")]
    gh = report.get("github")
    if gh:
        story += _section("7. GitHub Portfolio") + [p(f"@{gh.get('username')} — portfolio score {gh.get('portfolio_score')}/100")] + _bullets(gh.get("suggestions", []))
    story += _section("Personalized Improvement Suggestions") + _bullets(report.get("improvement_plan", []))
    if report.get("missing_sections"):
        story += [Spacer(1, 6), p("Not included (no data yet): " + ", ".join(report["missing_sections"]), SMALL)]
    _doc(buf, "AI Career Report").build(story)
    return buf.getvalue()
