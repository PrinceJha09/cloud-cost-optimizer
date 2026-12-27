"""Tests for step 1: the project profile."""

import json

import pytest

from optimizer.common.errors import OptimizerError
from optimizer.steps.profile_extractor import extract_profile


@pytest.fixture
def profile():
    """A valid profile, as the LLM should return it."""
    return {
        "name": "Food Delivery App",
        "budget_inr_per_month": 50000,
        "description": "A food delivery app for 10,000 users per month.",
        "tech_stack": {"backend": "Node.js", "database": "PostgreSQL"},
        "non_functional_requirements": ["Scalability"],
    }


def test_valid_profile_is_returned(llm, profile):
    llm.will_reply(profile)
    assert extract_profile("Food delivery app, Budget: 50,000 INR") == profile
    assert "Food delivery app, Budget: 50,000 INR" in llm.prompts[0]


def test_json_in_a_code_block_is_accepted(llm, profile):
    llm.will_reply(f"```json\n{json.dumps(profile)}\n```")
    assert extract_profile("Food delivery app") == profile


def test_empty_technologies_are_removed(llm, profile):
    profile["tech_stack"]["proxy"] = None
    llm.will_reply(profile)
    assert extract_profile("Food delivery app")["tech_stack"] == {
        "backend": "Node.js",
        "database": "PostgreSQL",
    }


def test_missing_budget_gives_a_clear_error(llm, profile):
    profile["budget_inr_per_month"] = None
    llm.will_reply(profile)
    with pytest.raises(OptimizerError, match="No monthly budget was found"):
        extract_profile("Food delivery app")


@pytest.mark.parametrize(
    "reply, message",
    [
        ("Sure! Here is your profile.", "did not return valid JSON"),
        ('{"name": "Food Del', "did not return valid JSON"),
        ("", "did not return valid JSON"),
        ("[]", "did not return a JSON object"),
    ],
)
def test_reply_that_is_not_a_json_object_gives_a_clear_error(llm, reply, message):
    llm.will_reply(reply)
    with pytest.raises(OptimizerError, match=message):
        extract_profile("Food delivery app")


@pytest.mark.parametrize(
    "field, value, message",
    [
        ("budget_inr_per_month", "50,000", "budget is not a positive number"),
        ("budget_inr_per_month", 0, "budget is not a positive number"),
        ("name", "", "no name"),
        ("description", None, "no description"),
        ("tech_stack", ["Node.js"], "tech_stack is not an object"),
        ("non_functional_requirements", "Scalability", "must be a list"),
    ],
)
def test_wrong_field_gives_a_clear_error(llm, profile, field, value, message):
    profile[field] = value
    llm.will_reply(profile)
    with pytest.raises(OptimizerError, match=message):
        extract_profile("Food delivery app")
