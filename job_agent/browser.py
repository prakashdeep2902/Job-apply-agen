"""
Brave browser launcher — reuses your existing Brave profile so all
your logins (LinkedIn, Naukri, Wellfound, etc.) are already active.

IMPORTANT: Close Brave completely before running the agent, otherwise
the profile is locked and Playwright cannot attach to it.
"""

import os
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright, BrowserContext


def get_brave_paths_windows() -> tuple[str, str]:
    """Return (executable_path, user_data_dir) for Brave on Windows."""
    local_appdata = os.environ.get("LOCALAPPDATA", "")
    program_files = os.environ.get("PROGRAMFILES", r"C:\Program Files")
    program_files_x86 = os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)")

    # Possible Brave executable locations
    exe_candidates = [
        Path(program_files) / "BraveSoftware" / "Brave-Browser" / "Application" / "brave.exe",
        Path(program_files_x86) / "BraveSoftware" / "Brave-Browser" / "Application" / "brave.exe",
        Path(local_appdata) / "BraveSoftware" / "Brave-Browser" / "Application" / "brave.exe",
    ]
    exe = next((str(p) for p in exe_candidates if p.exists()), None)
    if not exe:
        raise FileNotFoundError(
            "Brave browser executable not found. Install Brave or update the path in browser.py"
        )

    # Brave user data directory (contains all your logins)
    user_data_dir = Path(local_appdata) / "BraveSoftware" / "Brave-Browser" / "User Data"
    if not user_data_dir.exists():
        raise FileNotFoundError(f"Brave user data directory not found: {user_data_dir}")

    return exe, str(user_data_dir)


def launch_brave(headless: bool = False, slow_mo_ms: int = 500) -> tuple[BrowserContext, object]:
    """
    Launch Brave with your existing profile.
    Returns (context, playwright_instance) — caller must close both.
    """
    exe, user_data_dir = get_brave_paths_windows()

    print(f"[browser] Launching Brave from: {exe}")
    print(f"[browser] Using profile:        {user_data_dir}")
    print("[browser] If this fails: close ALL Brave windows first.\n")

    pw = sync_playwright().start()
    context = pw.chromium.launch_persistent_context(
        user_data_dir=user_data_dir,
        executable_path=exe,
        headless=headless,
        slow_mo=slow_mo_ms,
        viewport={"width": 1366, "height": 820},
        args=[
            "--disable-blink-features=AutomationControlled",
            "--no-first-run",
            "--no-default-browser-check",
        ],
        ignore_default_args=["--enable-automation"],
    )
    return context, pw


if __name__ == "__main__":
    # Quick test — opens Brave and visits Google
    ctx, pw = launch_brave()
    page = ctx.new_page()
    page.goto("https://www.google.com")
    input("Press Enter to close...")
    ctx.close()
    pw.stop()
