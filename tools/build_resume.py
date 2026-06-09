"""Build an ATS-safe tailored resume DOCX from structured JSON.

The script formats; it does not decide what the resume should say. Agents should
tailor into JSON first, then call this builder.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


ROOT = Path(__file__).resolve().parents[1]

BULLET_BUDGETS: dict[str, dict[str, int]] = {
    "healthcare_ops": {},
    "bdr_sales": {},
    "operations_admin": {},
    "analyst_data": {},
}

DEFAULT_POSITION_BUDGETS = [3, 4, 2, 2, 2, 2, 1]


def clean_filename_part(value: str) -> str:
    value = re.sub(r"\b(LLP|LLC|Inc|Ltd|Corp|Corporation|Company)\b\.?", "", value, flags=re.I)
    value = value.replace("&", " and ").replace("+", " and ")
    value = re.sub(r"[^A-Za-z0-9]+", "_", value)
    return re.sub(r"_+", "_", value).strip("_")


def output_path_for(job: dict[str, Any], resume: dict[str, Any]) -> Path:
    output = resume.get("output_path")
    if output:
        path = Path(output)
        return path if path.is_absolute() else ROOT / path

    role = clean_filename_part(job.get("role_title") or "Resume")
    company = clean_filename_part(job.get("company") or "")
    name = f"Resume_{company}_{role}.docx" if company else f"Resume_{role}.docx"
    return ROOT / "outputs" / name


def normalize_key(value: str) -> str:
    return re.sub(r"[^a-z0-9 ]+", "", value.lower())


def budget_for_entry(archetype: str, entry: dict[str, Any], index: int) -> int:
    if "max_bullets" in entry:
        return int(entry["max_bullets"])

    company = normalize_key(entry.get("company", ""))
    budgets = BULLET_BUDGETS.get(archetype, {})
    for needle, limit in budgets.items():
        if needle in company:
            return limit

    if index < len(DEFAULT_POSITION_BUDGETS):
        return DEFAULT_POSITION_BUDGETS[index]
    return 1


def set_run(run, *, size: float, bold: bool = False, color: str = "000000", font: str = "Arial") -> None:
    run.font.name = font
    run._element.rPr.rFonts.set(qn("w:eastAsia"), font)
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = RGBColor.from_string(color)


def add_rule(paragraph, color: str = "A0A0A0", size: str = "8") -> None:
    p_pr = paragraph._p.get_or_add_pPr()
    p_bdr = p_pr.find(qn("w:pBdr"))
    if p_bdr is None:
        p_bdr = OxmlElement("w:pBdr")
        p_pr.append(p_bdr)
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), size)
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), color)
    p_bdr.append(bottom)


def add_heading(doc: Document, text: str):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(7)
    p.paragraph_format.space_after = Pt(3)
    add_rule(p)
    run = p.add_run(text.upper())
    set_run(run, size=11, bold=True, color="000000")
    return p


def add_text(doc: Document, text: str, size: float = 9.2, after: float = 3) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.line_spacing = 1.0
    run = p.add_run(text)
    set_run(run, size=size)


def add_experience(doc: Document, entries: list[dict[str, Any]], archetype: str) -> None:
    for index, entry in enumerate(entries):
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(1)
        tab_stops = p.paragraph_format.tab_stops
        tab_stops.add_tab_stop(Inches(6.5))
        left = " | ".join(
            part for part in [entry.get("company"), entry.get("location"), entry.get("title")] if part
        )
        run = p.add_run(left)
        set_run(run, size=9.2, bold=True)
        dates = entry.get("dates")
        if dates:
            date_run = p.add_run(f"\t{dates}")
            set_run(date_run, size=9.2)

        limit = budget_for_entry(archetype, entry, index)
        for bullet in entry.get("bullets", [])[:limit]:
            bp = doc.add_paragraph()
            bp.paragraph_format.left_indent = Inches(0.18)
            bp.paragraph_format.first_line_indent = Inches(-0.18)
            bp.paragraph_format.space_after = Pt(1.4)
            bp.paragraph_format.line_spacing = 1.0
            run = bp.add_run(f"- {bullet}")
            set_run(run, size=8.8)


def validate_payload(payload: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    job = payload.get("job", payload.get("job_schema", {}))
    resume = payload.get("resume", payload.get("resume_schema", payload))
    missing = []
    for key in ["summary", "experience", "education", "skills"]:
        if key not in resume:
            missing.append(f"resume.{key}")
    for key in ["role_title"]:
        if key not in job:
            missing.append(f"job.{key}")
    if missing:
        raise ValueError("missing required fields: " + ", ".join(missing))
    return job, resume


def build_docx(payload: dict[str, Any]) -> Path:
    job, resume = validate_payload(payload)
    archetype = payload.get("archetype") or resume.get("archetype") or job.get("resume_angle") or "default"
    out_path = output_path_for(job, resume)

    doc = Document()
    section = doc.sections[0]
    section.page_width = Inches(8.5)
    section.page_height = Inches(11)
    section.top_margin = Inches(0.76)
    section.bottom_margin = Inches(0.55)
    section.left_margin = Inches(0.7)
    section.right_margin = Inches(0.7)

    header = section.header.paragraphs[0]
    header.alignment = WD_ALIGN_PARAGRAPH.CENTER
    name = resume.get("contact", {}).get("name", "YOUR NAME")
    name_run = header.add_run(name.upper())
    set_run(name_run, size=14, bold=True, color="1F4E79")

    contact_bits = resume.get("contact_line")
    if not contact_bits:
        contact = resume.get("contact", {})
        contact_bits = "  |  ".join(
            part
            for part in [contact.get("email"), contact.get("linkedin"), contact.get("phone"), contact.get("location")]
            if part
        )
    cp = doc.add_paragraph()
    cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cp.paragraph_format.space_after = Pt(5)
    run = cp.add_run(contact_bits)
    set_run(run, size=8.8)

    add_heading(doc, "Professional Summary")
    add_text(doc, resume["summary"], size=9.2, after=4)

    add_heading(doc, "Work Experience")
    add_experience(doc, resume["experience"], normalize_key(archetype).replace(" ", "_"))

    edu_heading = add_heading(doc, "Education")
    if edu_heading is not None:
        edu_heading.paragraph_format.keep_with_next = True
    education = resume["education"]
    if isinstance(education, list):
        education = "; ".join(education)
    edu_p = doc.add_paragraph()
    edu_p.paragraph_format.space_after = Pt(3)
    edu_p.paragraph_format.line_spacing = 1.0
    edu_p.paragraph_format.keep_together = True
    run = edu_p.add_run(education)
    set_run(run, size=9.2)

    add_heading(doc, "Key Skills")
    skills = resume["skills"]
    if isinstance(skills, list):
        skills = ", ".join(skills)
    add_text(doc, skills, size=8.8, after=0)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_path))
    return out_path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("json_path", help="Structured tailoring JSON")
    args = parser.parse_args()

    payload = json.loads(Path(args.json_path).read_text(encoding="utf-8-sig"))
    out_path = build_docx(payload)
    print(out_path.relative_to(ROOT) if out_path.is_relative_to(ROOT) else out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

