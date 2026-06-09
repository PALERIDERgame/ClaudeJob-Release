# Resume Tailor Release Kit Setup Guide

This guide walks through setting up the release kit from a fresh clone. The repo is intentionally privacy-safe: it ships with sample data only, and your real resume, generated resumes, job descriptions, and Obsidian vault notes are ignored by git.

## Prerequisites

- Python 3.10 or newer.
- `python-docx` for reading and writing Word files.
- Obsidian, if you want the application-tracking vault experience.
- A coding or cowork agent that can read the project instructions in `AGENTS.md` or `CLAUDE.md`.

Install the Python dependency:

```powershell
python -m pip install python-docx
```

## Folder Structure

```text
Resume-Tailor-Release/
  AGENTS.md                         agent instructions
  CLAUDE.md                         same workflow for Claude-style projects
  README.md                         short project overview
  SETUP-GUIDE.md                    this file
  context/
    master-resume-extract.example.md
    tech-projects.example.md
    resume_tailoring_template.json
    style-guide.md
    tailoring-rules.md
  qa/
    fixtures/fast_resume_sample.json
  resume-tailor/
    SKILL.md
  tools/
    build_resume.py
    build_skill_package.py
    check_followups.py
    queue_vault_update.py
    refresh_master_extract.py
    update_outcome.py
    update_vault.py
    validate_resume_json.py
  vault/
    README.md
```

## Step 1: Add Your Private Resume Source

Put your real master resume here:

```text
context/master-resume.docx
```

Then create the private markdown extract used by the tailoring workflow:

```powershell
python tools/refresh_master_extract.py
```

This creates:

```text
context/master-resume-extract.md
```

Both files are ignored by git. Do not commit them.

If you have technical, data, automation, product, AI, or software projects, copy the example file and replace it with your own private content:

```powershell
Copy-Item context/tech-projects.example.md context/tech-projects.md
```

`context/tech-projects.md` is also ignored by git.

## Step 2: Set Up Obsidian as the Vault

The `vault/` folder is meant to be opened as an Obsidian vault. The Python tools write ordinary Markdown files there, and Obsidian gives you a searchable UI for applications, raw job descriptions, session notes, follow-ups, and reusable tailoring notes.

1. Install Obsidian from https://obsidian.md.
2. Open Obsidian.
3. Choose **Open folder as vault**.
4. Select this repo's `vault/` folder.
5. Give it a name such as `Resume Tailor`.

No Obsidian plugins are required. You can keep Obsidian running while the agent works, but the tools do not need Obsidian APIs. They write Markdown files directly into `vault/`, and Obsidian notices them automatically.

The release repo tracks only placeholder `.gitkeep` files and `vault/README.md`. Generated vault notes are ignored by git:

- `vault/applications/*.md`
- `vault/raw/job-descriptions/*.md`
- `vault/sessions/*.md`
- `vault/wiki/**/*.md`
- `vault/index.md`

## Step 3: Connect the Agent

Use this folder as the agent's working directory.

For Codex-style projects, the agent should read `AGENTS.md`.

For Claude-style projects, point project instructions at `CLAUDE.md` or paste the contents of `CLAUDE.md` into the project instructions.

The expected workflow is:

1. Paste a full job description.
2. The agent reads `context/master-resume-extract.md`.
3. The agent creates temporary job-description and tailoring JSON files under `qa/`.
4. The agent validates the JSON.
5. The agent builds a `.docx` resume under `outputs/`.
6. The agent optionally queues the vault update.

## Step 4: Run a Smoke Test

Run the bundled fictional fixture:

```powershell
python tools/validate_resume_json.py qa/fixtures/fast_resume_sample.json --fix-dashes
python tools/build_resume.py qa/fixtures/fast_resume_sample.json
python tools/update_vault.py qa/fixtures/fast_resume_sample.json --dry-run
```

Expected results:

- validation prints `OK`
- builder creates `outputs/Resume_ExampleCompany_OperationsCoordinator.docx`
- vault dry run prints planned writes without changing the vault

The generated `.docx` in `outputs/` is ignored by git.

## Step 5: Day-to-Day Use

1. Keep Obsidian open to the `vault/` folder if you want to watch application notes appear.
2. Paste the full job description into the agent.
3. Review the generated resume in `outputs/`.
4. Submit the resume only after reviewing it yourself.
5. Use Obsidian to browse application records and follow-up notes.

To check pending follow-ups:

```powershell
python tools/check_followups.py
```

To update an application outcome:

```powershell
python tools/update_outcome.py "Example Company" rejected
```

Valid outcomes are `rejected`, `interviewed`, `offer`, `withdrawn`, and `ghosted`.

## Privacy Checklist Before Publishing

Before pushing your own fork publicly, run:

```powershell
git status --short
git ls-files
git grep -n -i "your name"
```

Confirm these private files are not tracked:

- `context/master-resume.docx`
- `context/master-resume-extract.md`
- `context/tech-projects.md`
- files in `outputs/`
- generated files in `qa/`
- generated files in `vault/`

## Updating the Skill Package

If you change `resume-tailor/SKILL.md`, rebuild the installable skill archive:

```powershell
python tools/build_skill_package.py
```

This updates `resume-tailor.skill`.
