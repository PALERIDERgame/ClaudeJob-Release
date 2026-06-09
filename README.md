# Resume Tailor Release Kit

A privacy-safe starter repo for tailoring a master resume to pasted job descriptions and producing ATS-friendly `.docx` resumes.

This release fork intentionally does not include any real resume, contact information, past applications, cover letters, generated outputs, or private vault history. It includes only reusable tooling, generic instructions, and fictional sample fixtures.

## What it does

- Validates structured tailoring JSON before document generation.
- Builds a simple ATS-safe Word resume from that JSON.
- Optionally records local application follow-up notes in a private vault folder.
- Keeps private working data ignored by default.

## Setup

For the complete walkthrough, including Obsidian vault setup, see `SETUP-GUIDE.md`.

1. Install Python dependencies:

   ```powershell
   python -m pip install python-docx
   ```

2. Add your own resume source as `context/master-resume.docx`.
3. Generate local private context:

   ```powershell
   python tools/refresh_master_extract.py
   ```

4. Copy or adapt `context/resume_tailoring_template.json` for each job.
5. Validate and build:

   ```powershell
   python tools/validate_resume_json.py qa/your_resume.json --fix-dashes
   python tools/build_resume.py qa/your_resume.json
   ```

Generated resumes are written to `outputs/`, which is ignored by git. The `vault/` folder can be opened directly in Obsidian for local application tracking.

## Privacy model

The following are ignored so they do not accidentally ship in future commits:

- `context/master-resume.docx`
- `context/master-resume-extract.md`
- `context/tech-projects.md`
- `outputs/`
- generated QA JSON and render files
- generated vault application notes, raw job descriptions, sessions, and wiki notes

Use the `.example.md` files in `context/` as structure references only.
