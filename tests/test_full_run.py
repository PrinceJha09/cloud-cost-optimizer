"""Tests for the full run: from the menu to the three JSON files.

The fake LLM replies with the files in samples/.
"""

import json
from datetime import date
from pathlib import Path

import pytest

from optimizer.cli import menu
from optimizer.common import config

SAMPLES = Path(__file__).resolve().parent.parent / "samples"
FILES = {
    "DESCRIPTION_FILE": "project_description.txt",
    "PROFILE_FILE": "project_profile.json",
    "BILLING_FILE": "mock_billing.json",
    "REPORT_FILE": "cost_optimization_report.json",
}


def load(folder, name):
    return json.loads((folder / name).read_text(encoding="utf-8"))


@pytest.fixture
def data_dir(monkeypatch, tmp_path):
    """Use a temporary folder, so that the tests never touch your own data."""
    for setting, name in FILES.items():
        monkeypatch.setattr(config, setting, tmp_path / name)
    return tmp_path


@pytest.fixture
def replies():
    """The three LLM replies. The bill must be for the current month."""
    billing = load(SAMPLES, "mock_billing.json")
    for record in billing:
        record["month"] = date.today().strftime("%Y-%m")
    report = load(SAMPLES, "cost_optimization_report.json")
    return [
        load(SAMPLES, "project_profile.json"),
        {"records": billing},
        {"recommendations": report["recommendations"]},
    ]


def use_menu(monkeypatch, *answers):
    """Start the program and type these answers."""
    typed = iter(answers)
    monkeypatch.setattr("builtins.input", lambda *_: next(typed))
    menu.main()


def test_description_becomes_three_json_files(monkeypatch, capsys, llm, data_dir, replies):
    llm.will_reply(*replies)
    use_menu(monkeypatch, "1", "Food delivery app", "Budget: ₹50,000", "END", "2", "3", "5")

    profile, bill, recommendations = replies
    description = (data_dir / "project_description.txt").read_text(encoding="utf-8")
    assert description == "Food delivery app\nBudget: ₹50,000\n"
    assert load(data_dir, "project_profile.json") == profile
    assert load(data_dir, "mock_billing.json") == bill["records"]

    report = load(data_dir, "cost_optimization_report.json")
    total = sum(record["cost_inr"] for record in bill["records"])
    assert report["project_name"] == profile["name"]
    assert report["analysis"]["total_monthly_cost"] == pytest.approx(total)
    assert report["recommendations"] == recommendations["recommendations"]
    assert report["summary"]["recommendations_count"] == len(report["recommendations"])

    # Option 3 showed every recommendation on the screen.
    screen = capsys.readouterr().out
    assert "ERROR" not in screen
    assert all(item["title"] in screen for item in report["recommendations"])


def test_each_step_uses_the_result_of_the_previous_one(monkeypatch, llm, data_dir, replies):
    llm.will_reply(*replies)
    use_menu(monkeypatch, "1", "Food delivery app", "END", "2", "5")

    assert len(llm.prompts) == 3
    assert "Food delivery app" in llm.prompts[0]
    assert replies[0]["description"] in llm.prompts[1]
    services = {record["service"] for record in replies[1]["records"]}
    assert all(service in llm.prompts[2] for service in services)


def test_invalid_reply_shows_an_error_and_keeps_no_old_report(
    monkeypatch, capsys, llm, data_dir, replies
):
    llm.will_reply(*replies, "This is not JSON")
    use_menu(monkeypatch, "1", "Food delivery app", "END", "2", "2", "5")

    screen = capsys.readouterr().out
    assert "ERROR: The LLM did not return valid JSON" in screen
    assert screen.endswith("Goodbye!\n")  # The menu kept working after the error.
    assert [file.name for file in data_dir.iterdir()] == ["project_description.txt"]


def test_analysis_without_a_description_asks_for_one(monkeypatch, capsys, llm, data_dir):
    use_menu(monkeypatch, "2", "5")
    assert "No project description yet. Choose option 1 first." in capsys.readouterr().out
    assert llm.prompts == []
