# Resume Tailor Release Kit Setup Guide

## Folder Structure

```text
Resume-Tailor-Release/
  AGENTS.md
  CLAUDE.md
  README.md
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

## First Run

1. Add your resume as `context/master-resume.docx`.
2. Run `python tools/refresh_master_extract.py`.
3. Paste a job description into your coding or cowork agent.
4. Review the generated `.docx` in `outputs/` before using it.

## Smoke Test

```powershell
python tools/validate_resume_json.py qa/fixtures/fast_resume_sample.json --fix-dashes
python tools/build_resume.py qa/fixtures/fast_resume_sample.json
python tools/update_vault.py qa/fixtures/fast_resume_sample.json --dry-run
```
