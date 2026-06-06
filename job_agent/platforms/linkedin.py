"""
LinkedIn Easy Apply automation.

Strategy:
  1. Open LinkedIn job search with filters from config.
  2. Iterate visible job cards. Skip if not "Easy Apply".
  3. Click Easy Apply -> walk through multi-step modal.
  4. For every field encountered, ask AI for an answer (or use direct map).
  5. Upload resume when prompted.
  6. Submit (unless dry_run).
"""

from __future__ import annotations

import sys
from pathlib import Path
from urllib.parse import quote_plus

from playwright.sync_api import Page, TimeoutError as PWTimeout

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from utils import find_value_for_label, human_delay, log_application


PLATFORM = "linkedin"


def _build_search_url(title: str, location: str, date_posted: str, remote_only: bool) -> str:
    date_map = {"Past 24 hours": "r86400", "Past Week": "r604800", "Past Month": "r2592000", "Any": ""}
    base = "https://www.linkedin.com/jobs/search/"
    params = [
        f"keywords={quote_plus(title)}",
        f"location={quote_plus(location)}",
        "f_AL=true",   # Easy Apply filter
    ]
    if date_map.get(date_posted):
        params.append(f"f_TPR={date_map[date_posted]}")
    if remote_only:
        params.append("f_WT=2")
    return base + "?" + "&".join(params)


def _fill_easy_apply_modal(page: Page, config: dict, resume_path: Path) -> tuple[bool, str]:
    """
    Walk through multi-step Easy Apply modal.
    Returns (submitted, note).
    """
    personal = config["personal"]
    summary = config["ai_profile_summary"]
    ai_model = config["openai"]["model"]
    skip_unsure = config["behavior"]["skip_if_question_unanswerable"]
    dry_run = config["behavior"]["dry_run"]

    max_steps = 8  # safety
    for step in range(max_steps):
        human_delay(1.0, 2.0)

        # Resume upload
        upload_inputs = page.locator("input[type='file']").all()
        for inp in upload_inputs:
            try:
                inp.set_input_files(str(resume_path))
                human_delay(1.5, 2.5)
            except Exception:
                pass

        # Find every form field in the modal
        modal = page.locator("div.jobs-easy-apply-modal, div[data-test-modal]").first

        # Text inputs (excluding hidden)
        text_inputs = modal.locator("input[type='text'], input[type='email'], input[type='tel'], input[type='number']").all()
        for inp in text_inputs:
            try:
                if not inp.is_visible():
                    continue
                if inp.input_value().strip():
                    continue  # already filled
                # Find associated label
                label_el = inp.evaluate("(el) => { const id = el.id; if (id) { const l = document.querySelector(`label[for='${id}']`); if (l) return l.innerText; } const par = el.closest('label, div'); return par ? par.innerText : ''; }")
                label = (label_el or "").strip()[:200]
                if not label:
                    continue
                ans, conf = find_value_for_label(label, personal, summary, ai_model)
                if conf < 0.5:
                    if skip_unsure:
                        return False, f"low-confidence on: {label}"
                    continue
                inp.fill(ans)
            except Exception:
                continue

        # Textareas
        textareas = modal.locator("textarea").all()
        for ta in textareas:
            try:
                if not ta.is_visible() or ta.input_value().strip():
                    continue
                label_el = ta.evaluate("(el) => { const id = el.id; if (id) { const l = document.querySelector(`label[for='${id}']`); if (l) return l.innerText; } const par = el.closest('label, div'); return par ? par.innerText : ''; }")
                label = (label_el or "").strip()[:200]
                ans, conf = find_value_for_label(label, personal, summary, ai_model)
                if conf < 0.5 and skip_unsure:
                    return False, f"low-confidence on: {label}"
                ta.fill(ans)
            except Exception:
                continue

        # Radios / Yes-No / Dropdowns
        selects = modal.locator("select").all()
        for sel in selects:
            try:
                if not sel.is_visible():
                    continue
                if sel.input_value() and sel.input_value() != "Select an option":
                    continue
                opts = sel.locator("option").all_text_contents()
                opts = [o for o in opts if o and "select" not in o.lower()]
                label_el = sel.evaluate("(el) => { const id = el.id; if (id) { const l = document.querySelector(`label[for='${id}']`); if (l) return l.innerText; } return ''; }")
                label = (label_el or "").strip()[:200]
                from ai_answer import answer_question
                result = answer_question(label, summary, personal, options=opts, model=ai_model)
                if result["confidence"] < 0.5 and skip_unsure:
                    return False, f"low-confidence dropdown: {label}"
                # Pick best matching option
                target = result["answer"].lower()
                for opt in opts:
                    if target and target in opt.lower():
                        sel.select_option(label=opt)
                        break
            except Exception:
                continue

        # Click Next / Review / Submit
        submit_btn = modal.locator("button:has-text('Submit application')").first
        review_btn = modal.locator("button:has-text('Review')").first
        next_btn = modal.locator("button:has-text('Next'), button:has-text('Continue')").first

        if submit_btn.is_visible():
            if dry_run:
                return True, "DRY RUN — would have submitted"
            submit_btn.click()
            human_delay(2.0, 3.5)
            return True, "submitted"
        if review_btn.is_visible():
            review_btn.click()
            continue
        if next_btn.is_visible():
            next_btn.click()
            continue
        return False, "no next/submit button found"

    return False, "exceeded max steps"


def run(page: Page, config: dict, resume_path: Path) -> int:
    """Run LinkedIn job applications. Returns number of applications submitted."""
    settings = config["platforms"]["linkedin"]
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

            url = _build_search_url(title, location, search["date_posted"], search["remote_only"])
            print(f"\n[linkedin] Searching: {title} @ {location}")
            page.goto(url, wait_until="domcontentloaded")
            human_delay(3.0, 5.0)

            # Are we logged in?
            if "login" in page.url or "authwall" in page.url:
                print("[linkedin] NOT LOGGED IN in Brave. Please log in once and rerun.")
                return submitted

            # Scroll to load more cards
            for _ in range(3):
                page.mouse.wheel(0, 1500)
                human_delay(1.0, 1.8)

            job_cards = page.locator("div.job-card-container, li.jobs-search-results__list-item").all()
            print(f"[linkedin] Found {len(job_cards)} cards")

            for card in job_cards:
                if submitted >= max_apps:
                    break
                try:
                    card.scroll_into_view_if_needed()
                    card.click()
                    human_delay(2.0, 3.5)

                    # Job details panel
                    title_el = page.locator("h1, h2.t-24, .job-details-jobs-unified-top-card__job-title").first
                    company_el = page.locator(".job-details-jobs-unified-top-card__company-name").first
                    job_title = (title_el.inner_text() if title_el.count() else "Unknown")[:100]
                    company = (company_el.inner_text() if company_el.count() else "Unknown")[:100]
                    job_url = page.url

                    easy_btn = page.locator("button.jobs-apply-button:has-text('Easy Apply')").first
                    if not easy_btn.count() or not easy_btn.is_visible():
                        log_application(PLATFORM, job_title, company, job_url, "skipped", "not Easy Apply")
                        continue

                    easy_btn.click()
                    human_delay(2.0, 3.0)

                    ok, note = _fill_easy_apply_modal(page, config, resume_path)
                    status = "applied" if ok else "skipped"
                    log_application(PLATFORM, job_title, company, job_url, status, note)
                    print(f"  -> {status} | {job_title} @ {company} | {note}")

                    if ok:
                        submitted += 1

                    # Close any leftover modal
                    try:
                        page.keyboard.press("Escape")
                        human_delay(0.5, 1.0)
                        discard = page.locator("button:has-text('Discard')").first
                        if discard.is_visible():
                            discard.click()
                    except Exception:
                        pass

                    human_delay(behavior["min_delay_between_jobs_sec"], behavior["max_delay_between_jobs_sec"])

                except PWTimeout:
                    continue
                except Exception as e:
                    print(f"  -> error: {e}")
                    continue

    print(f"\n[linkedin] Done. Submitted: {submitted}")
    return submitted
