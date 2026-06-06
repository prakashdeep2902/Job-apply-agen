# Auto Job Applying Agent — PRD

## Problem Statement
User wants a Python CLI agent that:
- Uses default browser (Brave on Windows) with already-logged-in sessions
- Auto-applies to jobs on LinkedIn, Naukri, Wellfound
- Reads a YAML config (job title, location, experience, etc.)
- Uses OpenAI (user's own key) to answer custom application questions from a free-text profile summary
- Lets user drop their resume PDF in an asset folder

## Architecture
- Local Python 3.10+ script (NOT an Emergent web app)
- Playwright Chromium driver pointed at user's Brave executable + Brave user-data-dir → reuses all logged-in sessions
- OpenAI Python SDK for answering form questions (JSON-mode, confidence-scored)
- YAML config + .env for secrets

## Tech Stack
- Python, Playwright (sync), OpenAI SDK, PyYAML, python-dotenv, Rich

## Tasks Done (Jan 2026)
- ✅ Project skeleton at /app/job_agent
- ✅ Brave persistent-context launcher (Windows paths)
- ✅ OpenAI question-answering module with confidence threshold
- ✅ LinkedIn Easy Apply automation (multi-step modal)
- ✅ Naukri apply + chatbot Q&A automation
- ✅ Wellfound apply modal automation (note to founders + Qs)
- ✅ CSV application logger
- ✅ Dry-run mode, human-like delays
- ✅ README with full Windows setup instructions

## Backlog
- P1: Browser support for Chrome / Edge / macOS / Linux (currently Windows+Brave only)
- P1: Resume parsing to auto-populate profile summary
- P2: Headless cron-mode + email summary report
- P2: De-duplicate already-applied jobs across runs
- P2: Per-job cover-letter generation (currently only Wellfound has it)

## Notes
- This is a desktop CLI tool — runs on user's local machine, not in Emergent cloud
- Cannot be e2e tested by Emergent testing agent (requires Brave + logged-in user accounts)
- Validated only at the syntax / AST level here
