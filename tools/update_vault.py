"""Mechanical vault updates from structured resume-tailoring JSON."""

from __future__ import annotations

import argparse
from datetime import date, timedelta
import json
from pathlib import Path
import re
from typing import Any


def next_business_day(d: date) -> date:
    """Return d if it is a weekday, otherwise advance to Monday."""
    while d.weekday() >= 5:  # 5=Saturday, 6=Sunday
        d += timedelta(days=1)
    return d


def follow_up_date(from_date: date, business_days: int = 7) -> date:
    """Return the date that is `business_days` weekdays after `from_date`."""
    d = from_date
    count = 0
    while count < business_days:
        d += timedelta(days=1)
        if d.weekday() < 5:
            count += 1
    return d


ROOT = Path(__file__).resolve().parents[1]


def clean_filename_part(value: str) -> str:
    value = re.sub(r"\b(LLP|LLC|Inc|Ltd|Corp|Corporation|Company)\b\.?", "", value, flags=re.I)
    value = value.replace("&", " and ").replace("+", " and ")
    value = re.sub(r"[^A-Za-z0-9]+", "_", value)
    return re.sub(r"_+", "_", value).strip("_") or "Unknown"


def rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def append_once(path: Path, text: str, marker: str, dry_run: bool, actions: list[str]) -> None:
    existing = path.read_text(encoding="utf-8") if path.exists() else ""
    if marker in existing:
        actions.append(f"skip existing marker in {rel(path)}")
        return
    actions.append(f"append {rel(path)}")
    if not dry_run:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(existing.rstrip() + "\n\n" + text.strip() + "\n", encoding="utf-8")


def write_file(path: Path, text: str, dry_run: bool, actions: list[str]) -> None:
    actions.append(f"write {rel(path)}")
    if not dry_run:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def list_values(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(item) for item in value if str(item).strip()]
    if isinstance(value, str) and value.strip():
        return [value.strip()]
    return []


def derive_keywords_by_tier(job: dict[str, Any], vault: dict[str, Any]) -> dict[str, list[str]]:
    keywords = vault.get("keywords_by_tier")
    if isinstance(keywords, dict) and keywords:
        return {
            str(tier): list_values(values)
            for tier, values in keywords.items()
            if list_values(values)
        }

    derived = {
        "Tier 1": list_values(job.get("must_have_keywords")),
        "Tier 2": list_values(job.get("preferred_keywords")),
    }
    return {tier: values for tier, values in derived.items() if values}


def derive_strong_bullets(resume: dict[str, Any], vault: dict[str, Any], limit: int = 3) -> list[str]:
    bullets = list_values(vault.get("strong_bullets"))
    if bullets:
        return bullets

    derived: list[str] = []
    for entry in resume.get("experience", []):
        if not isinstance(entry, dict):
            continue
        for bullet in list_values(entry.get("bullets")):
            derived.append(bullet)
            if len(derived) >= limit:
                return derived
    return derived


def update_index(index_path: Path, app_link: str, jd_link: str, today: str, dry_run: bool, actions: list[str]) -> None:
    text = index_path.read_text(encoding="utf-8") if index_path.exists() else "# Vault Index\n\nApplications: 0\n"
    already_has_app = app_link in text

    if not already_has_app:
        match = re.search(r"Applications:\s*(\d+)", text)
        if match:
            count = int(match.group(1)) + 1
            text = text[: match.start()] + f"Applications: {count}" + text[match.end() :]
        else:
            text = text.rstrip() + "\n\nApplications: 1\n"

        heading = f"## Recent Applications ({today})"
        if heading in text:
            text = text.replace(heading, f"{heading}\n{app_link}", 1)
        else:
            text = text.rstrip() + f"\n\n{heading}\n{app_link}\n"

    if jd_link not in text:
        if "## Job Descriptions" in text:
            text = text.replace("## Job Descriptions", f"## Job Descriptions\n{jd_link}", 1)
        else:
            text = text.rstrip() + f"\n\n## Job Descriptions\n{jd_link}\n"

    actions.append(f"update {rel(index_path)}")
    if not dry_run:
        index_path.write_text(text, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("json_path", help="Structured tailoring JSON")
    parser.add_argument("--jd-file", help="Plain-text or markdown job description file to preserve in the vault")
    parser.add_argument("--minimal", action="store_true", help="Write only application, JD, session, and index entries")
    parser.add_argument("--dry-run", action="store_true", help="Print planned writes without mutating files")
    args = parser.parse_args()

    payload = json.loads(Path(args.json_path).read_text(encoding="utf-8-sig"))
    job: dict[str, Any] = payload.get("job", {})
    resume: dict[str, Any] = payload.get("resume", {})
    vault: dict[str, Any] = payload.get("vault", {})

    today = vault.get("date") or date.today().isoformat()
    today_date = date.fromisoformat(today)
    job_source = vault.get("job_source") or ""
    followup = follow_up_date(today_date, business_days=7).isoformat()
    company = job.get("company") or vault.get("company") or "Unknown Company"
    role = job.get("role_title") or vault.get("role") or "Unknown Role"
    company_slug = clean_filename_part(company)
    role_slug = clean_filename_part(role)
    base = f"{company_slug}_{role_slug}"
    output_path = resume.get("output_path") or f"outputs/Resume_{base}.docx"
    match_strength = job.get("match_strength") or vault.get("match_strength") or "Medium"
    minimal = args.minimal or str(match_strength).strip().lower() == "low"
    tags = vault.get("tags") or ["application"]
    tags_text = "[" + ", ".join(tags) + "]"

    jd_path = ROOT / "vault" / "raw" / "job-descriptions" / f"{base}.md"
    app_path = ROOT / "vault" / "applications" / f"{today}_{base}.md"
    session_path = ROOT / "vault" / "sessions" / f"{today}.md"
    index_path = ROOT / "vault" / "index.md"
    keywords_path = ROOT / "vault" / "wiki" / "tailoring" / "keywords.md"
    summaries_path = ROOT / "vault" / "wiki" / "tailoring" / "summaries.md"
    bullets_path = ROOT / "vault" / "wiki" / "tailoring" / "bullets.md"

    actions: list[str] = []
    jd_text = ""
    if args.jd_file:
        jd_text = Path(args.jd_file).read_text(encoding="utf-8-sig")
    else:
        jd_text = vault.get("jd_text") or payload.get("jd_text") or ""
    write_file(
        jd_path,
        f"# {company} - {role}\n\n## Source\nStructured resume-tailor JSON, {today}\n\n## Job Description\n\n{jd_text.strip()}\n",
        args.dry_run,
        actions,
    )

    write_file(
        app_path,
        (
            "---\n"
            "type: application\n"
            f"date: {today}\n"
            f"company: {company}\n"
            f"role: {role}\n"
            f"file: {output_path}\n"
            f"match_strength: {match_strength}\n"
            "outcome: pending\n"
            f"job_source: {job_source}\n"
            f"follow_up_date: {followup}\n"
            f"tags: {tags_text}\n"
            "---\n\n"
            "## Summary\n\n"
            f"{job.get('match_reason') or vault.get('summary') or 'Tailored resume generated.'}\n\n"
            "## Tailoring Notes\n\n"
            f"- Resume angle: {job.get('resume_angle') or resume.get('archetype') or 'default'}\n"
            f"- Key emphasis: {resume.get('key_emphasis') or vault.get('key_emphasis') or 'targeted fit'}\n"
        ),
        args.dry_run,
        actions,
    )

    session_header = f"# Session Notes - {today}"
    session_existing = session_path.read_text(encoding="utf-8") if session_path.exists() else session_header + "\n"
    note = (
        f"- Tailored resume for {company} - {role}; match strength {match_strength}; "
        f"emphasized {resume.get('key_emphasis') or 'targeted fit'}; saved as {Path(output_path).name}"
    )
    if note not in session_existing:
        actions.append(f"append {rel(session_path)}")
        if not args.dry_run:
            session_path.parent.mkdir(parents=True, exist_ok=True)
            session_path.write_text(session_existing.rstrip() + "\n" + note + "\n", encoding="utf-8")

    app_link = f"- [{today} - {company}, {role}]({rel(app_path).replace('vault/', '')})"
    jd_link = f"- [{company} - {role}]({rel(jd_path).replace('vault/', '')})"
    update_index(index_path, app_link, jd_link, today, args.dry_run, actions)

    keywords = derive_keywords_by_tier(job, vault)
    if keywords and not minimal:
        lines = [f"## {job.get('resume_angle') or role}", "", f"*Source: {company} {role} ({today})*"]
        for tier, values in keywords.items():
            lines.extend(["", f"### {tier}"])
            lines.extend(f"- {value}" for value in values)
        append_once(keywords_path, "\n".join(lines), f"*Source: {company} {role} ({today})*", args.dry_run, actions)

    summary_used = vault.get("summary_used") or resume.get("summary")
    if summary_used and not minimal:
        text = (
            f"## {job.get('resume_angle') or role}\n\n"
            f"**Used for:** {company} - {role} ({today})\n"
            f"**Match strength:** {match_strength}\n\n"
            f"> \"{summary_used}\"\n"
        )
        append_once(summaries_path, text, f"**Used for:** {company} - {role} ({today})", args.dry_run, actions)

    strong_bullets = derive_strong_bullets(resume, vault)
    if strong_bullets and not minimal:
        lines = [f"## {job.get('resume_angle') or role}", ""]
        lines.extend(f"- \"{bullet}\"" for bullet in strong_bullets)
        append_once(bullets_path, "\n".join(lines), f"## {job.get('resume_angle') or role}", args.dry_run, actions)

    print("\n".join(actions))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
