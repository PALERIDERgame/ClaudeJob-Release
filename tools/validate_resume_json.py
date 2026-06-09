"""Validate a resume tailoring JSON before passing it to build_resume.py.

Usage:
    python tools/validate_resume_json.py <json_path>

Exits 0 on success, 1 on any validation failure. All errors are printed
before exiting so you can fix them in one pass.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Required field definitions
# ---------------------------------------------------------------------------

REQUIRED_TOP_LEVEL = ["archetype", "job", "resume"]

VALID_ARCHETYPES = {
    "healthcare_ops",
    "bdr_sales",
    "operations_admin",
    "analyst_data",
    "default",
}

REQUIRED_JOB_FIELDS = ["role_title", "company"]

REQUIRED_RESUME_FIELDS = ["summary", "experience", "education", "skills"]

REQUIRED_EXPERIENCE_FIELDS = ["company", "title", "dates", "bullets"]

# Unicode em dash and its look-alikes
EM_DASH_PATTERN = re.compile(r"[—–﹘﹣－]")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _flatten_strings(obj, path: str = "") -> list[tuple[str, str]]:
    """Recursively yield (json_path, string_value) for every string in obj."""
    results: list[tuple[str, str]] = []
    if isinstance(obj, str):
        results.append((path, obj))
    elif isinstance(obj, dict):
        for k, v in obj.items():
            results.extend(_flatten_strings(v, f"{path}.{k}" if path else k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            results.extend(_flatten_strings(v, f"{path}[{i}]"))
    return results


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

def validate(payload: dict) -> list[str]:
    errors: list[str] = []

    # 1. Top-level keys
    for key in REQUIRED_TOP_LEVEL:
        if key not in payload:
            errors.append(f"Missing top-level field: '{key}'")

    if errors:
        # Can't go deeper without the basics
        return errors

    archetype = payload.get("archetype", "")
    job = payload["job"]
    resume = payload["resume"]

    # 2. Archetype
    if archetype not in VALID_ARCHETYPES:
        errors.append(
            f"Invalid archetype '{archetype}'. Must be one of: {', '.join(sorted(VALID_ARCHETYPES))}"
        )

    # 3. Job fields
    if not isinstance(job, dict):
        errors.append("'job' must be an object")
    else:
        for key in REQUIRED_JOB_FIELDS:
            if not job.get(key):
                errors.append(f"Missing or empty job field: 'job.{key}'")

    # 4. Resume fields
    if not isinstance(resume, dict):
        errors.append("'resume' must be an object")
    else:
        for key in REQUIRED_RESUME_FIELDS:
            if key not in resume:
                errors.append(f"Missing resume field: 'resume.{key}'")

        # 5. Experience structure
        experience = resume.get("experience")
        if experience is not None:
            if not isinstance(experience, list):
                errors.append(
                    "'resume.experience' must be an array of job objects, not a "
                    + type(experience).__name__
                )
            else:
                if len(experience) == 0:
                    errors.append("'resume.experience' is empty — at least one entry required")
                for i, entry in enumerate(experience):
                    prefix = f"resume.experience[{i}]"
                    if not isinstance(entry, dict):
                        errors.append(f"{prefix} must be an object, got {type(entry).__name__}")
                        continue
                    for field in REQUIRED_EXPERIENCE_FIELDS:
                        if field not in entry:
                            errors.append(f"{prefix} missing required field: '{field}'")
                    bullets = entry.get("bullets")
                    if bullets is not None:
                        if not isinstance(bullets, list):
                            errors.append(f"{prefix}.bullets must be a list of strings")
                        else:
                            for j, b in enumerate(bullets):
                                if not isinstance(b, str):
                                    errors.append(
                                        f"{prefix}.bullets[{j}] must be a string, got {type(b).__name__}"
                                    )

        # 6. Skills and education basic type checks
        skills = resume.get("skills")
        if skills is not None and not isinstance(skills, (list, str)):
            errors.append("'resume.skills' must be a list or string")

        education = resume.get("education")
        if education is not None and not isinstance(education, (list, str)):
            errors.append("'resume.education' must be a list or string")

    # 7. Em-dash scan across entire payload
    em_dash_hits: list[str] = []
    for path, value in _flatten_strings(payload):
        if EM_DASH_PATTERN.search(value):
            snippet = value[:80] + ("..." if len(value) > 80 else "")
            em_dash_hits.append(f"  {path}: {repr(snippet)}")
    if em_dash_hits:
        errors.append(
            "Em dash or en dash detected (replace with hyphen '-'):\n" + "\n".join(em_dash_hits)
        )

    return errors


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(description="Validate a resume tailoring JSON file.")
    parser.add_argument("json_path", help="Path to the tailoring JSON file")
    parser.add_argument(
        "--fix-dashes",
        action="store_true",
        help="Auto-replace em/en dashes with hyphens and write the file back",
    )
    args = parser.parse_args()

    path = Path(args.json_path)
    if not path.exists():
        print(f"ERROR: File not found: {path}", file=sys.stderr)
        return 1

    try:
        raw = path.read_text(encoding="utf-8-sig")
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        print(f"ERROR: JSON parse failed: {exc}", file=sys.stderr)
        return 1

    # Optional auto-fix for dashes before validation
    if args.fix_dashes:
        fixed = EM_DASH_PATTERN.sub("-", raw)
        if fixed != raw:
            path.write_text(fixed, encoding="utf-8")
            print(f"Fixed em/en dashes in {path}")
            raw = fixed
            payload = json.loads(raw)

    errors = validate(payload)

    if not errors:
        print(f"OK: {path} passed all validation checks.")
        return 0

    print(f"FAILED: {len(errors)} error(s) in {path}\n", file=sys.stderr)
    for i, err in enumerate(errors, 1):
        print(f"  {i}. {err}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
