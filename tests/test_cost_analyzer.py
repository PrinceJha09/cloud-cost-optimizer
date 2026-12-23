"""Tests for the cost calculations. They need no API key and make no LLM calls."""

import pytest

from optimizer.steps.cost_analyzer import analyze_costs, summarize


def bill(*costs):
    """Build billing records from (service, cost) pairs."""
    return [{"service": service, "cost_inr": cost} for service, cost in costs]


def saving(service, amount):
    """Build a recommendation with only the fields that summarize() uses."""
    return {"service": service, "potential_savings": amount}


@pytest.fixture
def analysis():
    """A bill of 1000 INR: VM 600, Database 300, Storage 100."""
    return analyze_costs(800, bill(("VM", 400), ("VM", 200), ("Database", 300), ("Storage", 100)))


def test_costs_are_added_up_per_service(analysis):
    assert analysis["service_costs"] == {"VM": 600, "Database": 300, "Storage": 100}
    assert analysis["total_monthly_cost"] == 1000


@pytest.mark.parametrize(
    "budget, variance, is_over",
    [(800, 200, True), (1000, 0, False), (1500, -500, False)],
)
def test_total_is_compared_with_budget(budget, variance, is_over):
    result = analyze_costs(budget, bill(("VM", 1000)))
    assert result["budget_variance"] == variance
    assert result["is_over_budget"] is is_over


def test_high_cost_means_more_than_25_percent():
    result = analyze_costs(1000, bill(("VM", 500), ("Database", 250), ("Storage", 250)))
    assert result["high_cost_services"] == {"VM": 500}


def test_costs_are_rounded_to_two_decimals():
    result = analyze_costs(1, bill(("VM", 0.1), ("VM", 0.2)))
    assert result["total_monthly_cost"] == 0.3


def test_savings_below_the_cap_are_added_up(analysis):
    summary = summarize(analysis, [saving("VM", 100), saving("VM", 200), saving("Storage", 50)])
    assert summary["total_potential_savings"] == 350
    assert summary["savings_percentage"] == 35
    assert summary["recommendations_count"] == 3


def test_savings_are_capped_at_the_cost_of_each_service(analysis):
    # Storage costs 100, so 80 + 70 counts as 100. VM is below its cap.
    summary = summarize(
        analysis, [saving("Storage", 80), saving("Storage", 70), saving("VM", 200)]
    )
    assert summary["total_potential_savings"] == 300
    assert summary["savings_percentage"] == 30


def test_high_impact_recommendations_are_counted(analysis):
    summary = summarize(analysis, [saving("VM", 300), saving("Database", 250)])
    assert summary["high_impact_recommendations"] == 1