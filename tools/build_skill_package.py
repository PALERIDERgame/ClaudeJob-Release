"""Build the installable resume-tailor.skill archive with portable zip paths."""

from __future__ import annotations

from pathlib import Path
import zipfile


ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "resume-tailor"
OUTPUT = ROOT / "resume-tailor.skill"


def main() -> int:
    files = sorted(path for path in SKILL_DIR.rglob("*") if path.is_file())
    if not files:
        raise SystemExit(f"no files found under {SKILL_DIR}")

    with zipfile.ZipFile(OUTPUT, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("resume-tailor/", b"")
        for path in files:
            archive.write(path, path.relative_to(ROOT).as_posix())

    print(f"built {OUTPUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
