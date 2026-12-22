"""Runs the three steps in order and saves the result of each one."""

from typing import Any

from ..common import config, storage
from ..common.errors import OptimizerError
from .billing_generator import generate_billing
from .cost_analyzer import build_report
from .profile_extractor import extract_profile


def save_description(text: str) -> None:
    """Save a new description and remove the results of the previous one."""
    storage.write_text(config.DESCRIPTION_FILE, text + "\n")
    clear_results()


def clear_results() -> None:
    """Delete generated files so that old and new results are never mixed."""
    for path in (config.PROFILE_FILE, config.BILLING_FILE, config.REPORT_FILE):
        try:
            path.unlink(missing_ok=True)
        except OSError as error:
            raise OptimizerError(f"Could not remove old {path.name}: {error}") from error


def run_pipeline() -> dict[str, Any]:
    """Description -> profile -> billing -> report."""
    if not config.DESCRIPTION_FILE.exists():
        raise OptimizerError("No project description yet. Choose option 1 first.")
    description = storage.read_text(config.DESCRIPTION_FILE).strip()
    clear_results()

    print("[1/3] Extracting the project profile...")
    storage.write_json(config.PROFILE_FILE, extract_profile(description))
    print(f"      Saved {config.PROFILE_FILE.name}")

    print("[2/3] Generating synthetic billing...")
    profile = storage.read_json(config.PROFILE_FILE)
    storage.write_json(config.BILLING_FILE, generate_billing(profile))
    print(f"      Saved {config.BILLING_FILE.name}")

    print("[3/3] Analyzing costs and getting recommendations...")
    billing = storage.read_json(config.BILLING_FILE)
    report = build_report(profile, billing)
    storage.write_json(config.REPORT_FILE, report)
    print(f"      Saved {config.REPORT_FILE.name}")
    return report


def load_report() -> dict[str, Any]:
    if not config.REPORT_FILE.exists():
        raise OptimizerError("No report yet. Choose option 2 first.")
    return storage.read_json(config.REPORT_FILE)
