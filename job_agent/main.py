"""
Auto Job Applying Agent — main entry point.

Run:    python main.py
Config: edit config.yaml
Resume: drop your PDF into  resume/  and update the path in config.yaml
"""

import sys
from pathlib import Path

import yaml
from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel

from browser import launch_brave
from platforms import linkedin, naukri, wellfound

console = Console()


def load_config(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def main() -> int:
    load_dotenv()

    root = Path(__file__).resolve().parent
    config_path = root / "config.yaml"
    if not config_path.exists():
        console.print("[red]config.yaml not found. Copy config.yaml.example.[/red]")
        return 1
    config = load_config(config_path)

    resume_path = root / config["resume"]["file_path"]
    if not resume_path.exists():
        console.print(
            f"[red]Resume not found at {resume_path}.[/red]\n"
            "Drop your PDF into the resume/ folder and update config.yaml."
        )
        return 1

    console.print(
        Panel.fit(
            "[bold cyan]Auto Job Applying Agent[/bold cyan]\n"
            f"Job titles: {', '.join(config['search']['job_titles'])}\n"
            f"Locations: {', '.join(config['search']['locations'])}\n"
            f"Experience: {config['search']['experience_level']}\n"
            f"Dry run: {config['behavior']['dry_run']}\n"
            f"Resume: {resume_path.name}",
            title="Configuration",
            border_style="cyan",
        )
    )

    console.print("\n[yellow]IMPORTANT:[/yellow] Make sure all Brave windows are closed before continuing.")
    input("Press Enter to launch Brave and start applying... ")

    headless = config["behavior"]["headless"]
    slow_mo = config["behavior"]["slow_mo_ms"]
    ctx, pw = launch_brave(headless=headless, slow_mo_ms=slow_mo)

    total = 0
    try:
        page = ctx.new_page()

        if config["platforms"]["linkedin"]["enabled"]:
            console.print("\n[bold blue]=== LinkedIn ===[/bold blue]")
            total += linkedin.run(page, config, resume_path)

        if config["platforms"]["naukri"]["enabled"]:
            console.print("\n[bold blue]=== Naukri ===[/bold blue]")
            total += naukri.run(page, config, resume_path)

        if config["platforms"]["wellfound"]["enabled"]:
            console.print("\n[bold blue]=== Wellfound ===[/bold blue]")
            total += wellfound.run(page, config, resume_path)

    except KeyboardInterrupt:
        console.print("\n[yellow]Interrupted by user.[/yellow]")
    except Exception as e:
        console.print(f"\n[red]Fatal error: {e}[/red]")
    finally:
        console.print(f"\n[bold green]Total applications submitted: {total}[/bold green]")
        console.print("[dim]Log saved to logs/applications_log.csv[/dim]")
        console.print("Press Enter to close the browser...")
        try:
            input()
        except EOFError:
            pass
        ctx.close()
        pw.stop()

    return 0


if __name__ == "__main__":
    sys.exit(main())
