"""Tests for step 2: the synthetic bill."""

from datetime import date

import pytest

from optimizer.common.errors import OptimizerError
from optimizer.steps.billing_generator import generate_billing

CATEGORIES = ("compute", "database", "storage", "networking", "monitoring")


@pytest.fixture
def profile():
    return {
        "name": "Food Delivery App",
        "budget_inr_per_month": 50000,
        "description": "A food delivery app.",
        "tech_stack": {"backend": "Node.js"},
        "non_functional_requirements": [],
    }


def make_records(count, categories=CATEGORIES, total=50000):
    """Build a valid bill that takes turns through the categories."""
    return [
        {
            "month": date.today().strftime("%Y-%m"),
            "category": categories[number % len(categories)],
            "service": "Example Service",
            "resource_id": f"resource-{number}",
            "region": "ap-south-1",
            "usage_type": "On-demand",
            "usage_quantity": 720,
            "unit": "hours",
            "cost_inr": total / count,
            "desc": "Example resource",
        }
        for number in range(count)
    ]


@pytest.mark.parametrize("count", [12, 20])
def test_bill_with_12_to_20_records_is_accepted(llm, profile, count):
    records = make_records(count)
    llm.will_reply({"records": records})
    assert generate_billing(profile) == records


@pytest.mark.parametrize("count", [11, 21])
def test_too_few_or_too_many_records_are_rejected(llm, profile, count):
    llm.will_reply({"records": make_records(count)})
    with pytest.raises(OptimizerError, match=f"expected 12-20 billing records, got {count}"):
        generate_billing(profile)


@pytest.mark.parametrize("missing", CATEGORIES)
def test_every_category_is_required(llm, profile, missing):
    others = [category for category in CATEGORIES if category != missing]
    llm.will_reply({"records": make_records(15, others)})
    with pytest.raises(OptimizerError, match=f"no billing records for: {missing}"):
        generate_billing(profile)


@pytest.mark.parametrize(
    "field, value, message",
    [
        ("region", "", "no valid region"),
        ("cost_inr", "900", "no valid cost_inr"),
        ("usage_quantity", -1, "no valid usage_quantity"),
        ("month", "2020-01", "not for month"),
    ],
)
def test_wrong_field_is_rejected(llm, profile, field, value, message):
    records = make_records(15)
    records[2][field] = value
    llm.will_reply({"records": records})
    with pytest.raises(OptimizerError, match=f"billing record 3 .*{message}"):
        generate_billing(profile)


@pytest.mark.parametrize("total", [20000, 110000])
def test_bill_must_fit_the_budget(llm, profile, total):
    # The total may be between half and double the budget of 50,000.
    llm.will_reply({"records": make_records(15, total=total)})
    with pytest.raises(OptimizerError, match="unrealistic"):
        generate_billing(profile)


def test_provider_names_are_used_only_if_the_project_has_a_provider(llm, profile):
    bill = {"records": make_records(15)}
    llm.will_reply(bill, bill)
    generate_billing(profile)
    assert "do not use AWS, Azure or GCP product names" in llm.prompts[0]

    profile["tech_stack"]["hosting"] = "Azure"
    generate_billing(profile)
    assert 'The project is hosted on "Azure"' in llm.prompts[1]
