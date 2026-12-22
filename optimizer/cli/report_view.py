"""Formats the report as plain text for the screen and for export."""

from typing import Any

LINE = "=" * 70


def format_report(report: dict[str, Any]) -> str:
    return "\n".join([format_summary(report), "", format_recommendations(report)])


def format_summary(report: dict[str, Any]) -> str:
    analysis, summary = report["analysis"], report["summary"]
    status = "OVER BUDGET" if analysis["is_over_budget"] else "WITHIN BUDGET"
    lines = [
        LINE,
        f"COST SUMMARY: {report['project_name']}",
        LINE,
        f"Total monthly cost : {_inr(analysis['total_monthly_cost'])}",
        f"Monthly budget     : {_inr(analysis['budget'])}",
        f"Budget variance    : {_inr(analysis['budget_variance'])} ({status})",
        f"Potential savings  : {_inr(summary['total_potential_savings'])}"
        + f" ({summary['savings_percentage']}%)",
        "",
        "Cost by service:",
    ]
    costs = sorted(analysis["service_costs"].items(), key=lambda x: x[1], reverse=True)
    for name, cost in costs:
        marker = "  <- high cost" if name in analysis["high_cost_services"] else ""
        lines.append(f"  {name:<35} {_inr(cost):>16}{marker}")
    return "\n".join(lines)


def format_recommendations(report: dict[str, Any]) -> str:
    lines = [LINE, f"RECOMMENDATIONS ({len(report['recommendations'])})", LINE]
    for number, item in enumerate(report["recommendations"], start=1):
        lines += [
            f"{number}. {item['title']}",
            f"   Service   : {item['service']} (now {_inr(item['current_cost'])})",
            f"   Savings   : {_inr(item['potential_savings'])} per month",
            f"   Type      : {item['recommendation_type']}",
            f"   Effort    : {item['implementation_effort']}",
            f"   Risk      : {item['risk_level']}",
            f"   Providers : {', '.join(item['cloud_providers'])}",
            f"   {item['description']}",
            "   Steps:",
            *(f"     - {step}" for step in item["steps"]),
            "",
        ]
    return "\n".join(lines)


def _inr(amount: float) -> str:
    return f"INR {amount:,.2f}"
