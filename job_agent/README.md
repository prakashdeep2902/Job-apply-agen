# Auto Job Applying Agent

A Python agent that uses your existing **Brave browser profile** to auto-apply to jobs on **LinkedIn**, **Naukri**, and **Wellfound**.  
Custom form questions are answered by **OpenAI** using a free-text profile summary you write.

> ⚠️ **Disclaimer**: LinkedIn / Naukri / Wellfound prohibit automation in their Terms of Service. Use at your own risk, slowly, and in moderation. Accounts can be flagged or banned. This tool is provided as an educational learning project.

---

## ✨ Features

- 🦁 **Uses your Brave profile** – no logins needed, all your sessions are reused
- 🤖 **AI-powered form filler** – any custom question is answered from your profile summary
- 📄 **Resume upload** – just drop your PDF in the `resume/` folder
- ⚙️ **Single YAML config** – job titles, locations, experience, limits, all in one place
- 📊 **CSV log** – every application is recorded in `logs/applications_log.csv`
- 🛡️ **Dry-run mode** – preview without actually submitting
- 🐢 **Human-like delays** – random pauses to look natural

---

## 🛠️ Setup (Windows)

### 1. Install Python 3.10+

Download from https://www.python.org/downloads/ and make sure to check **"Add Python to PATH"**.

### 2. Install dependencies

Open PowerShell or Command Prompt in this folder and run:

```bash
pip install -r requirements.txt
playwright install chromium
```

> We use Playwright's Chromium engine only as a driver, but we point it at your installed **Brave** binary so your Brave profile (with all logins) is used.

### 3. Add your OpenAI API key

1. Copy `.env.example` → rename to `.env`
2. Open `.env` and paste your key:
   ```
   OPENAI_API_KEY=sk-proj-xxxxxxxxxxxx
   ```
3. Get a key from: https://platform.openai.com/api-keys

### 4. Drop your resume

Put your resume PDF inside the `resume/` folder, e.g. `resume/my_resume.pdf`.  
Then update `config.yaml`:
```yaml
resume:
  file_path: "resume/my_resume.pdf"
```

### 5. Fill out `config.yaml`

Open `config.yaml` in any text editor and customize:
- Your personal info (name, email, phone, location, links)
- Job titles, locations, experience level
- Per-platform max applications
- Your **AI profile summary** (a free-text paragraph — the AI uses this to answer form questions)

Example summary:
```yaml
ai_profile_summary: |
  Full stack developer currently working at a product company.
  3+ years experience with React and Node.js.
  5 years experience with Python (Django, FastAPI).
  Current CTC: 10 LPA. Expected CTC: 16 LPA. Notice period: 30 days.
```

### 6. Log into the three platforms in Brave (one-time)

Open Brave manually and log into:
- https://www.linkedin.com
- https://www.naukri.com
- https://wellfound.com

Check **"Keep me signed in"**. The agent will reuse these sessions.

---

## ▶️ Run

**Close all Brave windows first**, then:

```bash
python main.py
```

The agent will:
1. Launch Brave with your profile
2. Search each platform with your filters
3. Apply to matching jobs (Easy Apply / in-site only)
4. Use AI to answer custom questions
5. Skip jobs with questions it can't confidently answer (configurable)
6. Log everything to `logs/applications_log.csv`

---

## 📁 Folder structure

```
job_agent/
├── main.py                       # entry point
├── browser.py                    # Brave launcher (persistent profile)
├── ai_answer.py                  # OpenAI answer engine
├── utils.py                      # logging + field helpers
├── config.yaml                   # YOUR config — edit this
├── .env.example                  # rename to .env, add OPENAI_API_KEY
├── requirements.txt
├── resume/
│   └── my_resume.pdf             # drop your resume here
├── logs/
│   └── applications_log.csv      # auto-generated history
└── platforms/
    ├── linkedin.py
    ├── naukri.py
    └── wellfound.py
```

---

## 🧠 How the AI answer engine works

For every form field the agent encounters, it:

1. **Checks a direct map first** (name → your name, email → your email, etc.) — instant & free.
2. **Falls back to OpenAI** for everything else, passing:
   - The question text
   - Your `ai_profile_summary` from `config.yaml`
   - Available dropdown options (if any)
3. Receives a JSON response: `{ "answer": "...", "confidence": 0.0–1.0 }`
4. If confidence < 0.5 → skips the job (you can change this in `behavior.skip_if_question_unanswerable`).

This means **the more detailed your `ai_profile_summary`, the better the answers**.

---

## 🐛 Troubleshooting

| Problem | Fix |
|---|---|
| `Brave is already running` | Close ALL Brave windows (check system tray) and try again. |
| `Not logged in` | Open Brave manually, log into the platform, check "Keep me signed in", retry. |
| Resume upload fails | Make sure the file is a real `.pdf` and path in `config.yaml` is correct. |
| AI keeps skipping jobs | Make your `ai_profile_summary` more detailed (CTC, notice, years per skill). |
| Selector errors | Platform UIs change; open an issue / update the selectors in `platforms/*.py`. |

---

## ⚙️ Tweaks

- **Preview without submitting**: set `behavior.dry_run: true` in `config.yaml`
- **Apply more jobs**: increase `platforms.*.max_applications`
- **Faster (riskier)**: lower `behavior.slow_mo_ms` and the delay ranges
- **Use a smarter model**: change `openai.model` to `gpt-4o` or `gpt-4.1` (more expensive, better answers)

---

## 📌 Notes

- Built for **Brave on Windows**. For Chrome / Edge / macOS / Linux, edit `get_brave_paths_windows()` in `browser.py`.
- Selectors on LinkedIn / Naukri / Wellfound change frequently. If something breaks, run with the browser visible (`headless: false`) and update the selector inside the relevant `platforms/*.py` file.
- Always **review the CSV log** after each run to verify what was actually applied to.
