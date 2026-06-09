"""Refresh context/master-resume-extract.md only when master-resume.docx is stale.

Usage:
  python tools/refresh_master_extract.py --check
  python tools/refresh_master_extract.py
"""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path
import re
import sys


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DOCX = ROOT / "context" / "master-resume.docx"
DEFAULT_EXTRACT = ROOT / "context" / "master-resume-extract.md"
DEFAULT_TECH_PROJECTS = ROOT / "context" / "tech-projects.md"


def is_fresh(docx_path: Path, extract_path: Path) -> bool:
    if not extract_path.exists():
        return False
    return extract_path.stat().st_mtime >= docx_path.stat().st_mtime


def iter_docx_text(docx_path: Path) -> list[str]:
    try:
        from docx import Document
    except ImportError as exc:  # pragma: no cover - environment guard
        raise SystemExit("python-docx is required to refresh the master resume extract") from exc

    doc = Document(str(docx_path))
    lines: list[str] = []

    for paragraph in doc.paragraphs:
        text = " ".join(paragraph.text.split())
        if text:
            lines.append(text)

    for table in doc.tables:
        for row in table.rows:
            cells = [" ".join(cell.text.split()) for cell in row.cells]
            text = " | ".join(cell for cell in cells if cell)
            if text:
                lines.append(text)

    return lines


def split_technical_projects(body: str) -> tuple[str, str]:
    match = re.search(r"(?m)^## Selected Technical Projects\s*$", body)
    if not match:
        return body.strip(), ""
    return body[: match.start()].strip(), body[match.start() :].strip()


def build_markdown(lines: list[str], docx_path: Path) -> tuple[str, str]:
    updated = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    docx_mtime = datetime.fromtimestamp(docx_path.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")
    body = "\n\n".join(lines).strip()
    body, tech_projects = split_technical_projects(body)
    extract = (
        "# Master Resume Extract\n\n"
        f"_Generated: {updated}_\n"
        f"_Source: context/master-resume.docx, modified {docx_mtime}_\n\n"
        f"{body}\n"
    )
    return extract, tech_projects


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--docx", default=str(DEFAULT_DOCX), help="Path to master .docx")
    parser.add_argument("--extract", default=str(DEFAULT_EXTRACT), help="Path to markdown extract")
    parser.add_argument(
        "--tech-projects",
        default=str(DEFAULT_TECH_PROJECTS),
        help="Path to write technical projects split from the main extract",
    )
    parser.add_argument("--check", action="store_true", help="Return 0 if extract is fresh, 1 if stale")
    args = parser.parse_args(argv)

    docx_path = Path(args.docx)
    extract_path = Path(args.extract)
    tech_projects_path = Path(args.tech_projects)

    if not docx_path.exists():
        print(f"missing master resume: {docx_path}", file=sys.stderr)
        return 2

    fresh = is_fresh(docx_path, extract_path)
    if args.check:
        status = "fresh" if fresh else "stale"
        print(f"master resume extract is {status}: {extract_path}")
        return 0 if fresh else 1

    if fresh:
        print(f"master resume extract already fresh: {extract_path}")
        return 0

    lines = iter_docx_text(docx_path)
    extract_text, tech_projects_text = build_markdown(lines, docx_path)
    extract_path.parent.mkdir(parents=True, exist_ok=True)
    extract_path.write_text(extract_text, encoding="utf-8")
    if tech_projects_text:
        tech_projects_path.parent.mkdir(parents=True, exist_ok=True)
        tech_projects_path.write_text(tech_projects_text + "\n", encoding="utf-8")
    print(f"refreshed master resume extract: {extract_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
