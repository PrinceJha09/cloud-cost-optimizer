"""Step 3: compare the bill with the budget and get savings recommendations.

The totals are calculated in Python so they always match the billing data.
The recommendations come from the LLM.
"""

import json
from typing import Any

from ..llm.checks import is_number, is_text, is_text_list, require
from ..llm.llm_client import ask_for_json

MIN_RECOMMENDATIONS = 6
MAX_RECOMMENDATIONS = 10
TYPES = (
    "open_source",
    "free_tier",
    "alternative_provider",
    "optimization",
    "right_sizing",
    "cost_effective_storage",
)
LEVELS = ("low", "medium", "high")

# A service is "high cost", and a recommendation "high impact", when it covers
# more than this share of the total monthly cost.
HIGH_SHARE = 0.25

PROMPT = """Recommend ways to reduce the cloud cost of the project below.

Project profile:
{profile}

Monthly cost per service in INR:
{service_costs}

Budget: {budget} INR per month. Current total: {total} INR per month.

Return one JSON object with a single field "recommendations": an array of 8 objects. Each of them has exactly these fields:
- "title": short title
- "service": one of the service names listed above, spelled exactly the same
- "current_cost": the cost of that service listed above
- "potential_savings": realistic monthly saving in INR, always less than current_cost
- "recommendation_type": one of {types}
- "description": one or two specific sentences about this project
- "implementation_effort": "low", "medium" or "high"
- "risk_level": "low", "medium" or "high"
- "steps": array of 3 short, concrete steps
- "cloud_providers": array of the providers the recommendation applies to, for example ["AWS", "Azure", "GCP"] or ["Open Source"]

Rules:
- Cover several different services and give the expensive ones priority.
- Be multi-cloud: across all recommendations, include AWS, Azure and GCP options.
- Include at least one "open_source" or "free_tier" recommendation that replaces a paid service with a free alternative.
- Several recommendations may be about the same service, but do not repeat the same one.
"""


def build_report(profile: dict[str, Any], billing: list[dict[str, Any]]) -> dict[str, Any]:
    """Return the complete cost optimization report."""
    analysis = analyze_costs(profile["budget_inr_per_month"], billing)
    recommendations = _get_recommendations(profile, analysis)
    return {
        "project_name": profile["name"],
        "analysis": analysis,
        "recommendations": recommendations,
        "summary": summarize(analysis, recommendations),
    }


def analyze_costs(budget: float, billing: list[dict[str, Any]]) -> dict[str, Any]:
    """Add up the bill per service and compare the total with the budget."""
    service_costs: dict[str, float] = {}
    for record in billing:
        service = record["service"]
        service_costs[service] = service_costs.get(service, 0) + record["cost_inr"]
    service_costs = {name: round(cost, 2) for name, cost in service_costs.items()}
    total = round(sum(service_costs.values()), 2)
    return {
        "total_monthly_cost": total,
        "budget": budget,
        "budget_variance": round(total - budget, 2),
        "service_costs": service_costs,
        "high_cost_services": {
            name: cost for name, cost in service_costs.items() if cost > total * HIGH_SHARE
        },
        "is_over_budget": total > budget,
    }


def summarize(analysis: dict[str, Any], recommendations: list[dict[str, Any]]) -> dict[str, Any]:
    """Add up the savings, without counting more for a service than it costs."""
    total_cost = analysis["total_monthly_cost"]
    savings = sum(_savings_per_service(analysis["service_costs"], recommendations).values())
    return {
        "total_potential_savings": round(savings, 2),
        "savings_percentage": round(savings / total_cost * 100, 2),
        "recommendations_count": len(recommendations),
        "high_impact_recommendations": sum(
            r["potential_savings"] > total_cost * HIGH_SHARE for r in recommendations
        ),
    }


def _savings_per_service(
    service_costs: dict[str, float], recommendations: list[dict[str, Any]]
) -> dict[str, float]:
    """Add up the savings of each service, capped at the cost of that service."""
    savings: dict[str, float] = {}
    for item in recommendations:
        service = item["service"]
        savings[service] = savings.get(service, 0) + item["potential_savings"]
    return {name: min(amount, service_costs[name]) for name, amount in savings.items()}

def _get_recommendations(
    profile: dict[str, Any], analysis: dict[str, Any]
) -> list[dict[str, Any]]:
    prompt = PROMPT.format(
        profile=json.dumps(profile, indent=2, ensure_ascii=False),
        service_costs=json.dumps(analysis["service_costs"], indent=2, ensure_ascii=False),
        budget=analysis["budget"],
        total=analysis["total_monthly_cost"],
        types=", ".join(f'"{name}"' for name in TYPES),
    )
    return ask_for_json(
        prompt, lambda reply: _read_recommendations(reply, analysis["service_costs"])
    )


def _read_recommendations(
    reply: dict[str, Any], service_costs: dict[str, float]
) -> list[dict[str, Any]]:
    """Return the usable recommendations from the reply and check them."""
    items = reply.get("recommendations")
    require(isinstance(items, list), "there is no list of recommendations.")
    recommendations = [
        # Use the exact cost from the bill instead of the LLM's copy of it.
        {**item, "current_cost": service_costs[item["service"]]}
        for item in items
        if _is_usable(item, service_costs)
    ]
    _check_recommendations(recommendations, len(items))
    return recommendations


def _is_usable(item: Any, service_costs: dict[str, float]) -> bool:
    """True if a recommendation is complete and does not contradict the bill."""
    if not isinstance(item, dict) or not is_text(item.get("service")):
        return False
    savings = item.get("potential_savings")
    return (
        item["service"] in service_costs
        and is_number(savings)
        and savings <= service_costs[item["service"]]
        and is_text(item.get("title"))
        and is_text(item.get("description"))
        and item.get("recommendation_type") in TYPES
        and item.get("implementation_effort") in LEVELS
        and item.get("risk_level") in LEVELS
        and bool(item.get("steps"))
        and is_text_list(item["steps"])
        and bool(item.get("cloud_providers"))
        and is_text_list(item["cloud_providers"])
    )


def _check_recommendations(items: list[dict[str, Any]], received: int) -> None:
    """Check the usable recommendations as a group."""
    require(
        MIN_RECOMMENDATIONS <= len(items) <= MAX_RECOMMENDATIONS,
        f"expected {MIN_RECOMMENDATIONS}-{MAX_RECOMMENDATIONS} usable recommendations, "
        f"got {len(items)} (out of {received} received).",
    )
    providers = {name.strip().lower() for item in items for name in item["cloud_providers"]}
    require(
        {"aws", "azure"} <= providers and bool(providers & {"gcp", "google cloud"}),
        "the recommendations do not cover AWS, Azure and GCP.",
    )
    require(
        any(i["recommendation_type"] in ("open_source", "free_tier") for i in items),
        "there is no open-source or free-tier recommendation.",
    )
