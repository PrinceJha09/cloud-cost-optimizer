"""Tests for the HTML dashboard. They use the files in samples/ and make no LLM calls."""

import json
from pathlib import Path

import pytest

from optimizer.cli import menu
from optimizer.cli.html_report import format_html
from optimizer.common import config

SAMPLES = Path(__file__).resolve().parent.parent / "samples"


def load(name):
    return json.loads((SAMPLES / name).read_text(encoding="utf-8"))


@pytest.fixture
def report():
    return load("cost_optimization_report.json")


@pytest.fixture
def profile():
    return load("project_profile.json")


@pytest.fixture
def billing():
    return load("mock_billing.json")


def test_key_figures_are_shown(report, profile, billing):
    page = format_html(report, profile, billing)
    for text in ("₹54,300", "₹50,000", "₹24,500", "Over budget", "Cost is ₹4,300 above it"):
        assert text in page
    # 54,300 - 24,500 = 29,800, which is 20,200 below 50,000.
    for text in ("₹29,800", "₹20,200 below the budget"):
        assert text in page


def test_every_service_recommendation_and_record_is_shown(report, profile, billing):
    page = format_html(report, profile, billing)
    assert all(name in page for name in report["analysis"]["service_costs"])
    assert page.count("<article") == len(report["recommendations"])
    assert page.count("<tr><td>") == len(billing)


def test_a_bill_below_the_budget_is_within_budget(report, profile, billing):
    report["analysis"].update(budget=60000, budget_variance=-5700, is_over_budget=False)
    page = format_html(report, profile, billing)
    assert "Within budget" in page
    assert "Cost is ₹5,700 below it" in page


def test_text_is_escaped(report, profile, billing):
    profile["name"] = "<script>alert(1)</script>"
    report["recommendations"][0]["title"] = "<b>Cheaper & faster</b>"
    page = format_html(report, profile, billing)
    assert "<script>alert" not in page
    assert "&lt;b&gt;Cheaper &amp; faster&lt;/b&gt;" in page


def test_only_the_most_expensive_services_get_their_own_slice(report, profile, billing):
    costs = {f"Service {number}": 1000 - number for number in range(10)}
    report["analysis"]["service_costs"].update(costs)
    page = format_html(report, profile, billing)
    assert page.count("<path") == 8
    assert "Other services" in page


def test_menu_exports_the_dashboard(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "PROFILE_FILE", SAMPLES / "project_profile.json")
    monkeypatch.setattr(config, "BILLING_FILE", SAMPLES / "mock_billing.json")
    monkeypatch.setattr(config, "REPORT_FILE", SAMPLES / "cost_optimization_report.json")
    target = tmp_path / "dashboard.html"
    monkeypatch.setattr("builtins.input", lambda _: str(target))
    menu.export_report()
    assert target.read_text(encoding="utf-8").startswith("<!DOCTYPE html>")
