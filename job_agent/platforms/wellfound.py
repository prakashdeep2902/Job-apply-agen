"""
Wellfound (AngelList Talent) automation.

Wellfound's apply flow is a single modal with:
  - Optional "Note to founders" (we generate with AI)
  - A few short text questions (we answer with AI)
"""

from __future__ import annotations

import sys
from pathlib import Path
from urllib.parse import quote_plus

from playwright.sync_api import Page, TimeoutError as PWTimeout

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from utils import find_value_for_label, human_delay, log_application


PLATFORM = "wellfound"


def _build_search_url(title: str, location: str, remote_only: bool) -> str:
    q = quote_plus(title)
    url = f"https://wellfound.com/jobs?role={q}"
    if location and not remote_only:
        url += f"&location={quote_plus(location)}"
    if remote_only:
        url += "&remote=true"
    return url


def _fill_apply_modal(page: Page, config: dict, job_title: str, company: str) -> tuple[bool, str]:
    personal = config["personal"]
    summary = config["ai_profile_summary"]
    ai_model = config["openai"]["model"]
    skip_unsure = config["behavior"]["skip_if_question_unanswerable"]
    dry_run = config["behavior"]["dry_run"]

    human_delay(2.0, 3.0)
    modal = page.locator("div[role='dialog'], div.styles_modal__container").first
    if not modal.count():
        return False, "apply modal did not open"

    # Generate "Note to founders"
    note_area = modal.locator("textarea").first
    if note_area.count() and note_area.is_visible():
        from ai_answer import answer_question
        q = f"Write a short, friendly 3-sentence note to the founders for the role '{job_title}' at '{company}'. Be specific and authentic, based on the candidate's profile."
        res = answer_question(q, summary, personal, model=ai_model)
        if res["answer"]:
            note_area.fill(res["answer"])

    # Any other text inputs / questions
    inputs = modal.locator("input[type='text'], input[type='email'], input[type='tel'], input[type='number']").all()
    for inp in inputs:
        try:
            if not inp.is_visible() or inp.input_value().strip():
                continue
            label_el = inp.evaluate("(el) => { const id = el.id; if (id) { const l = document.querySelector(`label[for='${id}']`); if (l) return l.innerText; } const par = el.closest('label, div'); return par ? par.innerText : ''; }")
            label = (label_el or "").strip()[:200]
            if not label:
                continue
            ans, conf = find_value_for_label(label, personal, summary, ai_model)
            if conf < 0.5 and skip_unsure:
                return False, f"low-confidence: {label}"
            inp.fill(ans)
        except Exception:
            continue

    submit_btn = modal.locator("button:has-text('Send'), button:has-text('Submit application'), button[type='submit']").first
    if not submit_btn.count():
        return False, "no submit button"

    if dry_run:
        return True, "DRY RUN — would have submitted"

    submit_btn.click()
    human_delay(2.5, 4.0)
    return True, "submitted"


def run(page: Page, config: dict, resume_path: Path) -> int:
    settings = config["platforms"]["wellfound"]
    if not settings["enabled"]:
        return 0

    search = config["search"]
    max_apps = settings["max_applications"]
    behavior = config["behavior"]
    submitted = 0

    for title in search["job_titles"]:
        if submitted >= max_apps:
            break
        for location in search["locations"]:
            if submitted >= max_apps:
                break

            url = _build_search_url(title, location, search["remote_only"])
            print(f"\n[wellfound] Searching: {title} @ {location}")
            page.goto(url, wait_until="domcontentloaded")
            human_delay(3.0, 5.0)

            if "login" in page.url or "sign-in" in page.url:
                print("[wellfound] NOT LOGGED IN in Brave. Please log in once and rerun.")
                return submitted

            for _ in range(4):
                page.mouse.wheel(0, 1500)
                human_delay(1.0, 1.5)

            cards = page.locator("div[data-test='JobSearchCard'], div.styles_component__job").all()
            print(f"[wellfound] Found {len(cards)} cards")

            for card in cards:
                if submitted >= max_apps:
                    break
                try:
                    title_el = card.locator("a[href*='/jobs/']").first
                    if not title_el.count():
                        continue
                    job_title = (title_el.inner_text() or "").strip()[:100]
                    company_el = card.locator("h3, a[href*='/company/']").first
                    company = (company_el.inner_text() if company_el.count() else "Unknown")[:100]
                    href = title_el.get_attribute("href") or ""
                    job_url = href if href.startswith("http") else f"https://wellfound.com{href}"

                    apply_btn = card.locator("button:has-text('Apply')").first
                    if not apply_btn.count() or not apply_btn.is_visible():
                        # Open job detail page and try there
                        title_el.click()
                        human_delay(2.0, 3.0)
                        apply_btn = page.locator("button:has-text('Apply')").first

                    if not apply_btn.count() or not apply_btn.is_visible():
                        log_application(PLATFORM, job_title, company, job_url, "skipped", "no apply button")
                        continue

                    apply_btn.click()
                    ok, note = _fill_apply_modal(page, config, job_title, company)
                    status = "applied" if ok else "skipped"
                    log_application(PLATFORM, job_title, company, job_url, status, note)
                    print(f"  -> {status} | {job_title} @ {company} | {note}")
                    if ok:
                        submitted += 1

                    # close modal
                    try:
                        page.keyboard.press("Escape")
                    except Exception:
                        pass

                    human_delay(behavior["min_delay_between_jobs_sec"], behavior["max_delay_between_jobs_sec"])

                except PWTimeout:
                    continue
                except Exception as e:
                    print(f"  -> error: {e}")
                    continue

    print(f"\n[wellfound] Done. Submitted: {submitted}")
    return submitted
