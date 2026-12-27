"""Tests for step 3: the checks on the LLM's recommendations."""

import pytest

from optimizer.common.errors import OptimizerError
from optimizer.steps.cost_analyzer import build_report

PROFILE = {"name": "Food Delivery App", "budget_inr_per_month": 800}
BILLING = [{"service": "VM", "cost_inr": 600}, {"service": "Database", "cost_inr": 400}]


def make_items(count):
    """Build valid recommendations. The first one is the open-source option."""
    items = [
        {
            "title": f"Recommendation {number}",
            "service": "VM",
            "current_cost": 600,
            "potential_savings": 50,
            "recommendation_type": "optimization",
            "description": "Reduce the cost of the servers.",
            "implementation_effort": "low",
            "risk_level": "medium",
            "steps": ["Check the usage", "Change the size"],
            "cloud_providers": ["AWS", "Azure", "GCP"],
        }
        for number in range(count)
    ]
    items[0]["recommendation_type"] = "open_source"
    return items


def get_recommendations(llm, items):
    """Run step 3 with these recommendations as the LLM's reply."""
    llm.will_reply({"recommendations": items})
    return build_report(PROFILE, BILLING)["recommendations"]


@pytest.mark.parametrize("count", [6, 10])
def test_6_to_10_recommendations_are_accepted(llm, count):
    items = make_items(count)
    assert get_recommendations(llm, items) == items


@pytest.mark.parametrize("count", [5, 11])
def test_too_few_or_too_many_recommendations_are_rejected(llm, count):
    with pytest.raises(OptimizerError, match=f"expected 6-10 usable recommendations, got {count}"):
        get_recommendations(llm, make_items(count))


@pytest.mark.parametrize("missing", ["AWS", "Azure", "GCP"])
def test_all_three_cloud_providers_are_required(llm, missing):
    items = make_items(8)
    for item in items:
        item["cloud_providers"].remove(missing)
    with pytest.raises(OptimizerError, match="do not cover AWS, Azure and GCP"):
        get_recommendations(llm, items)


def test_google_cloud_counts_as_gcp(llm):
    items = make_items(8)
    for item in items:
        item["cloud_providers"] = ["AWS", "Azure", "Google Cloud"]
    assert len(get_recommendations(llm, items)) == 8


def test_an_open_source_or_free_tier_option_is_required(llm):
    items = make_items(8)
    items[0]["recommendation_type"] = "free_tier"
    assert len(get_recommendations(llm, items)) == 8

    items[0]["recommendation_type"] = "optimization"
    with pytest.raises(OptimizerError, match="no open-source or free-tier"):
        get_recommendations(llm, items)


@pytest.mark.parametrize(
    "field, value",
    [
        ("service", "Service that is not on the bill"),
        ("potential_savings", 601),  # More than the 600 that VM costs.
        ("potential_savings", "50"),
        ("risk_level", "unknown"),
        ("recommendation_type", "magic"),
        ("steps", []),
    ],
)
def test_unusable_recommendations_are_left_out(llm, field, value):
    items = make_items(8)
    items[7][field] = value
    assert get_recommendations(llm, items) == items[:7]


def test_current_cost_comes_from_the_bill(llm):
    items = make_items(8)
    items[0]["current_cost"] = 9999
    assert get_recommendations(llm, items)[0]["current_cost"] == 600


def test_missing_list_gives_a_clear_error(llm):
    llm.will_reply({"answer": "Use smaller servers."})
    with pytest.raises(OptimizerError, match="no list of recommendations"):
        build_report(PROFILE, BILLING)
