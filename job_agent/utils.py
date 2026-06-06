"""Shared helpers used across all platform modules."""

import csv
import random
import time
from datetime import datetime
from pathlib import Path

from playwright.sync_api import Page

LOG_FILE = Path(__file__).parent / "logs" / "applications_log.csv"


def init_log() -> None:
    LOG_FILE.parent.mkdir(exist_ok=True)
    if not LOG_FILE.exists():
        with LOG_FILE.open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["timestamp", "platform", "job_title", "company", "url", "status", "note"])


def log_application(platform: str, job_title: str, company: str, url: str, status: str, note: str = "") -> None:
    init_log()
    with LOG_FILE.open("a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([datetime.now().isoformat(timespec="seconds"), platform, job_title, company, url, status, note])


def human_delay(min_sec: float = 1.0, max_sec: float = 3.0) -> None:
    time.sleep(random.uniform(min_sec, max_sec))


def safe_click(page: Page, selector: str, timeout: int = 5000) -> bool:
    try:
        page.locator(selector).first.click(timeout=timeout)
        return True
    except Exception:
        return False


def safe_fill(page: Page, selector: str, value: str, timeout: int = 5000) -> bool:
    try:
        loc = page.locator(selector).first
        loc.fill("", timeout=timeout)
        loc.fill(value, timeout=timeout)
        return True
    except Exception:
        return False


def find_value_for_label(label_text: str, personal: dict, profile_summary: str, ai_model: str) -> tuple[str, float]:
    """
    Try simple keyword matching first (fast & free).
    Fall back to AI if no match.
    Returns (answer, confidence).
    """
    from ai_answer import answer_question

    lt = label_text.lower()
    direct_map = {
        "first name": personal.get("full_name", "").split(" ")[0],
        "last name": " ".join(personal.get("full_name", "").split(" ")[1:]) or personal.get("full_name", ""),
        "full name": personal.get("full_name", ""),
        "name": personal.get("full_name", ""),
        "email": personal.get("email", ""),
        "phone": personal.get("phone", ""),
        "mobile": personal.get("phone", ""),
        "location": personal.get("current_location", ""),
        "city": personal.get("current_location", "").split(",")[0],
        "linkedin": personal.get("linkedin_url", ""),
        "github": personal.get("github_url", ""),
        "portfolio": personal.get("portfolio_url", ""),
        "website": personal.get("portfolio_url", ""),
    }
    for key, val in direct_map.items():
        if key in lt and val:
            return val, 1.0

    # AI fallback
    result = answer_question(label_text, profile_summary, personal, model=ai_model)
    return result["answer"], result["confidence"]
