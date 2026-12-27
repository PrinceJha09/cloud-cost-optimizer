"""Step 2: generate one month of realistic synthetic billing for the project."""

import json
from datetime import date
from typing import Any

from ..llm.checks import is_number, is_text, require
from ..llm.llm_client import ask_for_json

MIN_RECORDS = 12
MAX_RECORDS = 20

# What the LLM is asked for: records per category and the typical cost of one
# record as a share of the budget. LLMs add up long lists badly, so a cost per
# record works better than a total. Together these come to 115% of the budget.
CATEGORY_PLAN = {
    "compute": (4, 0.12),
    "database": (3, 0.10),
    "storage": (3, 0.05),
    "networking": (3, 0.05),
    "monitoring": (2, 0.035),
}

TEXT_FIELDS = (
    "month",
    "category",
    "service",
    "resource_id",
    "region",
    "usage_type",
    "unit",
    "desc",
)

# The bill may be under or over budget, but must stay on the same scale as it.
MIN_BUDGET_RATIO = 0.5
MAX_BUDGET_RATIO = 2.0

PROMPT = """Generate a synthetic cloud bill for one month of the project below.

Project profile:
{profile}

Return one JSON object with a single field "records": an array of {count} objects. Each of them has exactly these fields:
- "month": always "{month}"
- "category": one of "compute", "database", "storage", "networking", "monitoring"
- "service": cloud service name
- "resource_id": realistic resource identifier based on this project's name
- "region": cloud region
- "usage_type": what is being billed, for example "Linux on-demand instance"
- "usage_quantity": realistic number, for example 720 hours for a server that is always on
- "unit": unit of usage_quantity, for example "hours" or "GB"
- "cost_inr": cost in Indian rupees, as a plain number
- "desc": short description of the resource's purpose in this project

Rules:
- Write these records:
{plan}
- Every record is a different resource with its own purpose, usage_quantity and cost. Do not repeat a record with only a new number. Think of an API server, a background worker, a primary database, a read replica, backups, image files, data transfer, logs and alerts.
- Use the same service name for all records of the same service.
- {provider_rule}
- The records must fit the project's tech stack.
- The monthly budget is {budget} INR. Keep the costs within the ranges above so that the bill stays realistic for this budget.
"""

# Keeps the bill cloud-agnostic: a provider is used only if the project has one.
PROVIDER_RULE = 'The project is hosted on "{hosting}". Use the real service names of that provider.'
GENERIC_RULE = (
    "The project names no cloud provider, so do not use AWS, Azure or GCP product names. "
    'Use generic service names such as "Virtual Machines", "Managed PostgreSQL", '
    '"Object Storage", "Load Balancer" and "Uptime Monitoring".'
)


def generate_billing(profile: dict[str, Any]) -> list[dict[str, Any]]:
    """Ask the LLM for the billing records and check them."""
    budget = profile["budget_inr_per_month"]
    month = date.today().strftime("%Y-%m")
    hosting = profile["tech_stack"].get("hosting")
    prompt = PROMPT.format(
        provider_rule=PROVIDER_RULE.format(hosting=hosting) if hosting else GENERIC_RULE,
        profile=json.dumps(profile, indent=2, ensure_ascii=False),
        month=month,
        budget=budget,
        count=sum(count for count, _ in CATEGORY_PLAN.values()),
        plan="\n".join(
            f"  - {count} {category} records costing "
            f"{round(budget * share * 0.6)} to {round(budget * share * 1.4)} INR each"
            for category, (count, share) in CATEGORY_PLAN.items()
        ),
    )
    return ask_for_json(
        prompt, lambda reply: _check_billing(reply.get("records"), month, budget)
    )


def _check_billing(records: Any, month: str, budget: float) -> list[dict[str, Any]]:
    require(isinstance(records, list), "there is no list of billing records.")
    require(
        MIN_RECORDS <= len(records) <= MAX_RECORDS,
        f"expected {MIN_RECORDS}-{MAX_RECORDS} billing records, got {len(records)}.",
    )
    for number, record in enumerate(records, start=1):
        where = f"billing record {number}"
        require(isinstance(record, dict), f"{where} is not a JSON object.")
        for field in TEXT_FIELDS:
            require(is_text(record.get(field)), f"{where} has no valid {field}.")
        for field in ("usage_quantity", "cost_inr"):
            require(is_number(record.get(field)), f"{where} has no valid {field}.")
        require(record["month"] == month, f"{where} is not for month {month}.")

    missing = set(CATEGORY_PLAN) - {record["category"] for record in records}
    require(not missing, f"no billing records for: {', '.join(sorted(missing))}.")

    total = sum(record["cost_inr"] for record in records)
    require(
        budget * MIN_BUDGET_RATIO <= total <= budget * MAX_BUDGET_RATIO,
        f"the bill of {total:,.0f} INR is unrealistic for a {budget:,.0f} INR budget.",
    )

    return records
