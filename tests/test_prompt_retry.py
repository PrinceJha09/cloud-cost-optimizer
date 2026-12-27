"""Tests for asking the LLM again, with stricter instructions, after an unusable reply."""

from types import SimpleNamespace

import pytest

from optimizer.common.errors import InvalidReplyError, OptimizerError
from optimizer.llm import llm_client
from optimizer.steps.billing_generator import generate_billing
from optimizer.steps.cost_analyzer import build_report
from optimizer.steps.profile_extractor import extract_profile

PROFILE = {
    "name": "Food Delivery App",
    "budget_inr_per_month": 50000,
    "description": "A food delivery app.",
    "tech_stack": {"backend": "Node.js"},
    "non_functional_requirements": [],
}
STRICTER = "Your previous reply was rejected"

real_send = llm_client._send  # Saved before the fake LLM replaces it.


@pytest.fixture(autouse=True)
def two_retries(monkeypatch, llm):
    monkeypatch.setattr(llm_client, "MAX_RETRIES", 2)


def test_good_reply_is_not_retried(llm):
    llm.will_reply(PROFILE)
    assert extract_profile("Food delivery app") == PROFILE
    assert len(llm.prompts) == 1
    assert STRICTER not in llm.prompts[0]


def test_retry_repeats_the_prompt_with_the_problem_and_stricter_rules(llm, capsys):
    llm.will_reply("Sure! Here is your profile.", PROFILE)
    assert extract_profile("Food delivery app") == PROFILE

    first, second = llm.prompts
    assert second.startswith(first)
    assert STRICTER in second
    assert "did not return valid JSON" in second
    assert "Retrying with stricter instructions (1 of 2)" in capsys.readouterr().out


def test_each_retry_names_only_the_latest_problem(llm):
    llm.will_reply("not JSON", {**PROFILE, "name": ""}, PROFILE)
    assert extract_profile("Food delivery app") == PROFILE
    assert "the profile has no name" in llm.prompts[2]
    assert "did not return valid JSON" not in llm.prompts[2]


def test_last_error_is_shown_after_two_retries(llm):
    llm.will_reply("not JSON", "not JSON", {**PROFILE, "name": ""})
    with pytest.raises(OptimizerError, match="the profile has no name"):
        extract_profile("Food delivery app")
    assert len(llm.prompts) == 3


def test_missing_budget_is_not_retried(llm):
    llm.will_reply({**PROFILE, "budget_inr_per_month": None})
    with pytest.raises(OptimizerError, match="No monthly budget was found"):
        extract_profile("Food delivery app")
    assert len(llm.prompts) == 1


def test_failed_request_is_not_retried(monkeypatch):
    calls = []

    def fail(prompt):
        calls.append(prompt)
        raise OptimizerError("The LLM request failed (401).")

    monkeypatch.setattr(llm_client, "_send", fail)
    with pytest.raises(OptimizerError, match="401"):
        extract_profile("Food delivery app")
    assert len(calls) == 1


def test_bill_that_fails_its_check_is_retried(llm):
    llm.will_reply({"records": []}, {"records": []}, {"records": []})
    with pytest.raises(OptimizerError, match="expected 12-20 billing records, got 0"):
        generate_billing(PROFILE)
    assert "expected 12-20 billing records, got 0" in llm.prompts[1]


def test_recommendations_that_fail_their_check_are_retried(llm):
    good = {
        "title": "Use smaller servers",
        "service": "VM",
        "potential_savings": 50,
        "recommendation_type": "free_tier",
        "description": "Reduce the cost of the servers.",
        "implementation_effort": "low",
        "risk_level": "low",
        "steps": ["Change the size"],
        "cloud_providers": ["AWS", "Azure", "GCP"],
    }
    llm.will_reply({"recommendations": [good] * 5}, {"recommendations": [good] * 6})
    report = build_report(PROFILE, [{"service": "VM", "cost_inr": 600}])
    assert len(report["recommendations"]) == 6
    assert "expected 6-10 usable recommendations, got 5" in llm.prompts[1]


@pytest.mark.parametrize(
    "choices, message",
    [
        ([], "empty response"),
        ([SimpleNamespace(finish_reason="length", message=None)], "cut off"),
    ],
)
def test_empty_and_cut_off_replies_can_be_retried(monkeypatch, choices, message):
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    response = SimpleNamespace(choices=choices)
    monkeypatch.setattr(llm_client, "_call", lambda *_: response)
    with pytest.raises(InvalidReplyError, match=message):
        real_send("Any prompt")
