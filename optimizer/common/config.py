"""Settings read from the .env file, and the file locations based on them."""

import os
from pathlib import Path

from dotenv import load_dotenv

from .errors import OptimizerError

BASE_DIR = Path(__file__).resolve().parent.parent.parent
PLACEHOLDER_KEY = "your_api_key_here"

load_dotenv(BASE_DIR / ".env")


def _get(name: str, default: str = "") -> str:
    return os.getenv(name, "").strip() or default


def _get_number(name: str, default: str) -> float:
    value = _get(name, default)
    try:
        return float(value)
    except ValueError as error:
        raise OptimizerError(f"{name} in .env must be a number, not {value!r}.") from error


# A relative DATA_DIR is placed inside the project folder.
DATA_DIR = BASE_DIR / Path(_get("DATA_DIR", "data")).expanduser()

DESCRIPTION_FILE = DATA_DIR / "project_description.txt"
PROFILE_FILE = DATA_DIR / "project_profile.json"
BILLING_FILE = DATA_DIR / "mock_billing.json"
REPORT_FILE = DATA_DIR / "cost_optimization_report.json"


def get_base_url() -> str:
    return _get("LLM_BASE_URL", "https://api.groq.com/openai/v1")


def get_api_key() -> str:
    key = _get("LLM_API_KEY")
    if not key or key == PLACEHOLDER_KEY:
        raise OptimizerError(
            "LLM_API_KEY is not set. Copy .env.example to .env and add your API key."
        )
    return key


def get_model() -> str:
    return _get("LLM_MODEL", "openai/gpt-oss-20b")


def get_reasoning_effort() -> str:
    """Return the reasoning effort, or an empty string to leave it out."""
    return _get("LLM_REASONING_EFFORT")


def get_timeout() -> float:
    return _get_number("LLM_TIMEOUT_SECONDS", "20")


def get_temperature() -> float:
    return _get_number("LLM_TEMPERATURE", "0.1")
