"""The menu-driven command line interface."""

import sys
from pathlib import Path

from ..common import config, storage
from ..common.errors import OptimizerError
from ..steps import pipeline
from .html_report import format_html
from .report_view import format_report, format_summary

MENU = """
=== AI-Powered Cloud Cost Optimizer ===
1. Enter a new project description
2. Run Complete Cost Analysis
3. View Recommendations
4. Export Report
5. Exit"""


def enter_description() -> None:
    print("Describe your project: what it does, the tech stack and the monthly budget.")
    print("You can use several lines. Type END on its own line when you are done.")
    lines = []
    while True:
        try:
            line = input("> ")
        except EOFError:
            break
        if line.strip().upper() == "END":
            break
        lines.append(line)
    description = "\n".join(lines).strip()
    if not description:
        print("Nothing was entered, so nothing was saved.")
        return
    pipeline.save_description(description)
    print(f"Saved to {config.DESCRIPTION_FILE}")


def run_analysis() -> None:
    print("This makes at least three LLM calls and can take a few minutes.")
    report = pipeline.run_pipeline()
    print()
    print(format_summary(report))
    print("\nChoose option 3 to view the recommendations.")


def view_recommendations() -> None:
    print(format_report(pipeline.load_report()))


def export_report() -> None:
    """Save the report as an HTML dashboard, readable text or JSON data."""
    report = pipeline.load_report()
    default = config.DATA_DIR / "cost_optimization_report.html"
    print("Enter a file path ending in .html, .txt or .json.")
    answer = input(f"Path [{default}]: ").strip().strip('"')
    path = Path(answer).expanduser() if answer else default
    file_type = path.suffix.lower()
    if file_type == ".html":
        profile = storage.read_json(config.PROFILE_FILE)
        billing = storage.read_json(config.BILLING_FILE)
        storage.write_text(path, format_html(report, profile, billing))
    elif file_type == ".txt":
        storage.write_text(path, format_report(report))
    elif file_type == ".json":
        storage.write_json(path, report)
    else:
        raise OptimizerError("The file name must end in .html, .txt or .json.")
    print(f"Report exported to {path.resolve()}")


ACTIONS = {
    "1": enter_description,
    "2": run_analysis,
    "3": view_recommendations,
    "4": export_report,
}


def main() -> None:
    # Some Windows consoles cannot show every character (for example the rupee
    # sign). Print a "?" instead of crashing.
    sys.stdout.reconfigure(errors="replace")
    try:
        while True:
            print(MENU)
            choice = input("Choose an option (1-5): ").strip()
            if choice == "5":
                break
            action = ACTIONS.get(choice)
            if action is None:
                print("Please enter a number from 1 to 5.")
                continue
            print()
            try:
                action()
            except OptimizerError as error:
                print(f"\nERROR: {error}")
    except (KeyboardInterrupt, EOFError):
        print()
    print("Goodbye!")
