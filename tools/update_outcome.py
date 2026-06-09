"""
update_outcome.py -- Mark a job application outcome in the vault.

Usage:
    python -B tools/update_outcome.py "Acme Corp" rejected
    python -B tools/update_outcome.py "Acme Corp" interviewed
    python -B tools/update_outcome.py "Acme Corp" offer
    python -B tools/update_outcome.py "Acme Corp" withdrawn
    python -B tools/update_outcome.py "Acme Corp" ghosted

Valid outcomes: rejected, interviewed, offer, withdrawn, ghosted

Behavior by outcome:
  - rejected / withdrawn / ghosted: sets outcome, clears follow_up_date
  - interviewed: sets outcome, clears follow_up_date (new stage tracked manually)
  - offer: sets outcome, clears follow_up_date

Use --dry-run to preview changes without writing.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
APPS_DIR = ROOT / "vault" / "applications"

VALID_OUTCOMES = {"rejected", "interviewed", "offer", "withdrawn", "ghosted"}

# Outcomes that close the loop entirely
CLOSED_OUTCOMES = {"rejected", "withdrawn", "ghosted", "offer"}


def find_application(company: str) -> list[Path]:
    """Return vault application files whose company field fuzzy-matches the query."""
    query = company.strip().lower()
    matches: list[Path] = []
    for path in sorted(APPS_DIR.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        m = re.search(r"^company:\s*(.+)$", text, re.MULTILINE)
        if m and query in m.group(1).strip().lower():
            matches.append(path)
    return matches


def patch_frontmatter(text: str, updates: dict[str, str]) -> str:
    """Apply key:value updates inside the YAML frontmatter block."""
    def replace_field(t: str, key: str, value: str) -> str:
        pattern = rf"^({re.escape(key)}:\s*)(.*)$"
        if re.search(pattern, t, re.MULTILINE):
            return re.sub(pattern, rf"\g<1>{value}", t, flags=re.MULTILINE)
        # Field doesn't exist — insert after the opening ---
        return re.sub(r"(^---\n)", rf"\1{key}: {value}\n", t, count=1)

    for key, value in updates.items():
        text = replace_field(text, key, value)
    return text


def main() -> int:
    parser = argparse.ArgumentParser(description="Update the outcome of a job application in the vault.")
    parser.add_argument("company", help="Company name (partial match is fine)")
    parser.add_argument("outcome", choices=sorted(VALID_OUTCOMES), help="New outcome")
    parser.add_argument("--dry-run", action="store_true", help="Preview without writing")
    args = parser.parse_args()

    outcome = args.outcome.strip().lower()

    if not APPS_DIR.exists():
        print("No vault/applications directory found.")
        return 1

    matches = find_application(args.company)

    if not matches:
        print(f"No pending application found matching '{args.company}'.")
        print("Tip: check vault/applications/ for the exact company name.")
        return 1

    if len(matches) > 1:
        print(f"Multiple matches for '{args.company}':")
        for i, p in enumerate(matches, 1):
            m = re.search(r"^company:\s*(.+)$", p.read_text(encoding="utf-8"), re.MULTILINE)
            role_m = re.search(r"^role:\s*(.+)$", p.read_text(encoding="utf-8"), re.MULTILINE)
            company_name = m.group(1).strip() if m else "?"
            role_name = role_m.group(1).strip() if role_m else "?"
            print(f"  {i}. {company_name} -- {role_name}  ({p.name})")
        choice = input("Enter number to select, or 0 to cancel: ").strip()
        if not choice.isdigit() or int(choice) == 0 or int(choice) > len(matches):
            print("Cancelled.")
            return 0
        matches = [matches[int(choice) - 1]]

    path = matches[0]
    text = path.read_text(encoding="utf-8")

    # Extract current values for display
    company_m = re.search(r"^company:\s*(.+)$", text, re.MULTILINE)
    role_m = re.search(r"^role:\s*(.+)$", text, re.MULTILINE)
    company_name = company_m.group(1).strip() if company_m else path.stem
    role_name = role_m.group(1).strip() if role_m else "Unknown Role"

    updates: dict[str, str] = {"outcome": outcome}

    # Clear follow_up_date for all outcomes (per user preference)
    updates["follow_up_date"] = ""

    new_text = patch_frontmatter(text, updates)

    print(f"{'[DRY RUN] ' if args.dry_run else ''}Updating: {company_name} -- {role_name}")
    print(f"  outcome: pending -> {outcome}")
    print(f"  follow_up_date: cleared")
    print(f"  file: {path.relative_to(ROOT)}")

    if not args.dry_run:
        path.write_text(new_text, encoding="utf-8")
        print("Done.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
