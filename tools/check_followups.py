"""
check_followups.py -- Morning digest of pending job applications due for follow-up.

Scans vault/applications/*.md for entries where:
  - outcome: pending
  - follow_up_date <= today

Usage:
    python -B tools/check_followups.py
    python -B tools/check_followups.py --all        # show all pending, not just overdue
    python -B tools/check_followups.py --upcoming N # also show applications due within N days
"""

from __future__ import annotations

import argparse
from datetime import date, timedelta
from pathlib import Path
import re
import sys


ROOT = Path(__file__).resolve().parents[1]
APPS_DIR = ROOT / "vault" / "applications"


def parse_frontmatter(text: str) -> dict[str, str]:
    """Extract key: value pairs from YAML frontmatter (between --- lines)."""
    match = re.match(r"^---\n(.*?)\n---", text, re.DOTALL)
    if not match:
        return {}
    result: dict[str, str] = {}
    for line in match.group(1).splitlines():
        if ":" in line:
            key, _, val = line.partition(":")
            result[key.strip()] = val.strip()
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Check pending job application follow-ups.")
    parser.add_argument("--all", action="store_true", help="Show all pending applications regardless of follow-up date")
    parser.add_argument("--upcoming", type=int, default=0, metavar="N", help="Also show applications due within N calendar days")
    args = parser.parse_args()

    today = date.today()
    lookahead = today + timedelta(days=args.upcoming) if args.upcoming else today

    if not APPS_DIR.exists():
        print("No applications directory found at vault/applications/.")
        return 0

    overdue: list[dict] = []
    upcoming: list[dict] = []
    pending_no_date: list[dict] = []

    for path in sorted(APPS_DIR.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        fm = parse_frontmatter(text)

        if fm.get("outcome", "pending").strip().lower() != "pending":
            continue

        company = fm.get("company", "Unknown")
        role = fm.get("role", "Unknown")
        applied = fm.get("date", "")
        source = fm.get("job_source", "").strip()
        followup_str = fm.get("follow_up_date", "").strip()

        entry = {
            "company": company,
            "role": role,
            "applied": applied,
            "source": source,
            "follow_up_date": followup_str,
            "file": path.name,
        }

        if args.all and not followup_str:
            pending_no_date.append(entry)
            continue

        if not followup_str:
            continue

        try:
            followup_date = date.fromisoformat(followup_str)
        except ValueError:
            pending_no_date.append(entry)
            continue

        if followup_date <= today:
            overdue.append(entry)
        elif args.upcoming and followup_date <= lookahead:
            upcoming.append(entry)
        elif args.all:
            upcoming.append(entry)

    total = len(overdue) + len(upcoming) + len(pending_no_date)

    if total == 0:
        print(f"[{today}] No follow-ups due. Keep applying!")
        return 0

    print(f"\n{'='*60}")
    print(f"  JOB APPLICATION FOLLOW-UP DIGEST  |  {today}")
    print(f"{'='*60}\n")

    if overdue:
        print(f"FOLLOW UP NOW ({len(overdue)})")
        print("-" * 40)
        for e in overdue:
            source_tag = f"  [{e['source']}]" if e['source'] else ""
            print(f"  {e['company']} -- {e['role']}")
            print(f"    Applied: {e['applied']}{source_tag}")
            print(f"    Due:     {e['follow_up_date']}  (OVERDUE)")
            print()

    if upcoming:
        label = "COMING UP SOON" if args.upcoming else "ALL PENDING"
        print(f"{label} ({len(upcoming)})")
        print("-" * 40)
        for e in upcoming:
            source_tag = f"  [{e['source']}]" if e['source'] else ""
            print(f"  {e['company']} -- {e['role']}")
            print(f"    Applied: {e['applied']}{source_tag}")
            print(f"    Due:     {e['follow_up_date']}")
            print()

    if pending_no_date:
        print(f"PENDING (no follow-up date) ({len(pending_no_date)})")
        print("-" * 40)
        for e in pending_no_date:
            source_tag = f"  [{e['source']}]" if e['source'] else ""
            print(f"  {e['company']} -- {e['role']}")
            print(f"    Applied: {e['applied']}{source_tag}")
            print()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
