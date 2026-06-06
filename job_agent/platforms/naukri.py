"""
Naukri.com automation — "Apply" button flow.

Naukri shows two kinds of apply buttons:
  - "Apply"        → in-site quick apply (we handle this)
  - "Company site" → external redirect (we skip)
"""

from __future__ import annotations

import sys
from pathlib import Path
from urllib.parse import quote_plus

from playwright.sync_api import Page, TimeoutError as PWTimeout

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from utils import find_value_for_label, human_delay, log_application


PLATFORM = "naukri"


def _build_search_url(title: str, location: str, experience_level: str) -> str:
    # Naukri experience expects a number (years)
    exp_map = {"Fresher": "0", "1-3 years": "2", "3-5 years": "4", "5-10 years": "7"}
    exp = exp_map.get(experience_level, "")
    title_slug = title.lower().replace(" ", "-")
    loc_slug = location.lower().replace(" ", "-")
    url = f"https://www.naukri.com/{title_slug}-jobs-in-{loc_slug}"
    if exp:
        url += f"?experience={exp}"
    return url


def _handle_chatbot_questions(page: Page, config: dict) -> tuple[bool, str]:
    """
    After clicking Apply, Naukri sometimes opens a chatbot with extra Qs.
    Answer each question using AI.
    """
    personal = config["personal"]
    summary = config["ai_profile_summary"]
    ai_model = config["openai"]["model"]
    skip_unsure = config["behavior"]["skip_if_question_unanswerable"]

    for _ in range(15):  # max 15 questions
        human_delay(1.5, 2.5)
        chatbot = page.locator("div.chatbot_DrawerContentWrapper, div.chatbot_Drawer").first
        if not chatbot.count() or not chatbot.is_visible():
            return True, "no chatbot / already applied"

        # Last bot message = current question
        msgs = chatbot.locator("li.botMsg, div.botMsg").all_text_contents()
        if not msgs:
            return True, "no more questions"
        question = msgs[-1].strip()[:300]

        # Check for options (chips)
        chips = chatbot.locator("div.ssrc__radio-btn, div.chatbot_Chip, div.chip").all()
        chip_texts = []
        for c in chips:
            try:
                if c.is_visible():
                    chip_texts.append(c.inner_text().strip())
            except Exception:
                pass

        from ai_answer import answer_question
        result = answer_question(question, summary, personal, options=chip_texts or None, model=ai_model)
        if result["confidence"] < 0.5 and skip_unsure:
            return False, f"low-confidence Naukri Q: {question}"

        if chip_texts:
            target = result["answer"].lower()
            clicked = False
            for c in chips:
                try:
                    if target and target in c.inner_text().lower():
                        c.click()
                        clicked = True
                        break
                except Exception:
                    continue
            if not clicked and chips:
                # fallback: pick first
                chips[0].click()
        else:
            # text input
            inp = chatbot.locator("textarea, input[type='text']").last
            if inp.count():
                inp.fill(result["answer"])
                send = chatbot.locator("div.sendMsg, button.send, div.send").first
                if send.count():
                    send.click()
                else:
                    inp.press("Enter")

        human_delay(1.5, 2.5)

    return True, "chatbot done"


def run(page: Page, config: dict, resume_path: Path) -> int:
    settings = config["platforms"]["naukri"]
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

            url = _build_search_url(title, location, search["experience_level"])
            print(f"\n[naukri] Searching: {title} @ {location}")
            page.goto(url, wait_until="domcontentloaded")
            human_delay(3.0, 5.0)

            if "login" in page.url:
                print("[naukri] NOT LOGGED IN in Brave. Please log in once and rerun.")
                return submitted

            for _ in range(3):
                page.mouse.wheel(0, 1500)
                human_delay(1.0, 1.5)

            cards = page.locator("div.srp-jobtuple-wrapper, article.jobTuple").all()
            print(f"[naukri] Found {len(cards)} cards")

            for card in cards:
                if submitted >= max_apps:
                    break
                try:
                    title_el = card.locator("a.title").first
                    company_el = card.locator("a.comp-name, span.comp-name").first
                    if not title_el.count():
                        continue
                    job_title = title_el.inner_text().strip()[:100]
                    company = company_el.inner_text().strip()[:100] if company_el.count() else "Unknown"
                    job_url = title_el.get_attribute("href") or ""

                    with page.context.expect_page() as new_page_info:
                        title_el.click()
                    detail = new_page_info.value
                    detail.wait_for_load_state("domcontentloaded")
                    human_delay(2.0, 3.5)

                    apply_btn = detail.locator("button#apply-button, button:has-text('Apply')").first
                    if not apply_btn.count() or not apply_btn.is_visible():
                        log_application(PLATFORM, job_title, company, job_url, "skipped", "no apply button")
                        detail.close()
                        continue

                    btn_text = apply_btn.inner_text().lower()
                    if "company site" in btn_text or "register" in btn_text:
                        log_application(PLATFORM, job_title, company, job_url, "skipped", "external apply")
                        detail.close()
                        continue

                    if behavior["dry_run"]:
                        log_application(PLATFORM, job_title, company, job_url, "dry-run", "would apply")
                        submitted += 1
                        detail.close()
                        continue

                    apply_btn.click()
                    human_delay(2.0, 3.0)

                    ok, note = _handle_chatbot_questions(detail, config)
                    status = "applied" if ok else "skipped"
                    log_application(PLATFORM, job_title, company, job_url, status, note)
                    print(f"  -> {status} | {job_title} @ {company} | {note}")
                    if ok:
                        submitted += 1

                    detail.close()
                    human_delay(behavior["min_delay_between_jobs_sec"], behavior["max_delay_between_jobs_sec"])

                except PWTimeout:
                    continue
                except Exception as e:
                    print(f"  -> error: {e}")
                    continue

    print(f"\n[naukri] Done. Submitted: {submitted}")
    return submitted
