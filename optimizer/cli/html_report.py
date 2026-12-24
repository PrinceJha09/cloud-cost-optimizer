"""Formats the results as an HTML dashboard: one file that works offline.

Text from the LLM or the user always goes through escape(), so that characters
such as < and & are shown as text instead of being read as HTML.
"""

from html import escape
from pathlib import Path
from typing import Any

CSS_FILE = Path(__file__).with_name("html_report.css")

PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} - Cloud Cost Report</title>
<style>
{css}</style>
</head>
<body>
<main>
{content}
</main>
</body>
</html>
"""


def format_html(
    report: dict[str, Any], profile: dict[str, Any], billing: list[dict[str, Any]]
) -> str:
    """Return the complete dashboard page."""
    # Each recommendation keeps the number it has in the text report.
    recommendations = sorted(
        enumerate(report["recommendations"], start=1),
        key=lambda pair: pair[1]["potential_savings"],
        reverse=True,
    )
    sections = [
        _header(profile, billing),
        _kpi_cards(report),
        '<div class="charts">',
        _budget_chart(report),
        _service_chart(report["analysis"]),
        _savings_chart(recommendations),
        "</div>",
        _recommendations(recommendations),
        _billing_table(billing),
    ]
    return PAGE.format(
        title=escape(profile["name"]),
        css=CSS_FILE.read_text(encoding="utf-8"),
        content="\n".join(sections),
    )


def _header(profile: dict[str, Any], billing: list[dict[str, Any]]) -> str:
    stack = "".join(
        f"<li>{escape(role)}: <strong>{escape(name)}</strong></li>"
        for role, name in profile["tech_stack"].items()
    )
    return f"""<header>
<p class="muted">Cloud cost report for {escape(billing[0]["month"])}</p>
<h1>{escape(profile["name"])}</h1>
<p>{escape(profile["description"])}</p>
<ul class="tags">{stack}</ul>
<p class="muted">The bill is a synthetic example, and the savings are AI estimates.</p>
</header>"""


def _kpi_cards(report: dict[str, Any]) -> str:
    analysis, summary = report["analysis"], report["summary"]
    if analysis["is_over_budget"]:
        status = '<span class="status over">&#9650; Over budget</span>'
    else:
        status = '<span class="status within">&#10003; Within budget</span>'
    count = summary["recommendations_count"]
    high_impact = summary["high_impact_recommendations"]
    cards = [
        ("Total monthly cost", _inr(analysis["total_monthly_cost"]), status),
        ("Monthly budget", _inr(analysis["budget"]), _variance(analysis["budget_variance"])),
        (
            "Potential savings",
            _inr(summary["total_potential_savings"]),
            f"{summary['savings_percentage']}% of the total cost",
        ),
        ("Recommendations", str(count), f"{high_impact} with high impact"),
    ]
    items = "".join(
        f'<div class="card"><p class="muted">{label}</p>'
        f'<p class="number">{value}</p><p class="muted">{note}</p></div>\n'
        for label, value, note in cards
    )
    return f'<section class="kpis" aria-label="Key figures">\n{items}</section>'


def _variance(variance: float) -> str:
    if variance == 0:
        return "Cost is equal to the budget"
    return f"Cost is {_inr(abs(variance))} {'above' if variance > 0 else 'below'} it"


def _budget_chart(report: dict[str, Any]) -> str:
    """Compare the cost now and after all savings with the budget line."""
    analysis = report["analysis"]
    total, budget = analysis["total_monthly_cost"], analysis["budget"]
    after = total - report["summary"]["total_potential_savings"]
    largest = max(total, budget)
    line = f'<span class="limit" style="left:{_percent(budget, largest)}%"></span>'
    rows = _bar("Now", total, largest, line) + _bar("After all savings", after, largest, line)
    note = f'<p class="muted"><span class="limit-key"></span>Monthly budget: {_inr(budget)}</p>'
    if after <= budget:
        result = f"{_inr(round(budget - after, 2))} below the budget"
    else:
        result = f"still {_inr(round(after - budget, 2))} above the budget"
    note += f"<p>With every saving applied, the cost would be {result}.</p>"
    return _chart("Cost compared with the budget", rows + note)


def _service_chart(analysis: dict[str, Any]) -> str:
    costs = sorted(analysis["service_costs"].items(), key=lambda pair: pair[1], reverse=True)
    rows = ""
    for name, cost in costs:
        marker = " <small>High cost</small>" if name in analysis["high_cost_services"] else ""
        rows += _bar(escape(name) + marker, cost, costs[0][1])
    return _chart("Monthly cost by service", rows)


def _savings_chart(recommendations: list[tuple[int, dict[str, Any]]]) -> str:
    largest = recommendations[0][1]["potential_savings"]
    rows = "".join(
        _bar(
            f'<a href="#recommendation-{number}">{number}. {escape(item["title"])}</a>',
            item["potential_savings"],
            largest,
        )
        for number, item in recommendations
    )
    note = (
        '<p class="muted">Savings for the same service can overlap, so these can add up to '
        "more than the total above.</p>"
    )
    return _chart("Monthly savings by recommendation", rows + note, "wide")


def _chart(title: str, content: str, extra_class: str = "") -> str:
    return f'<section class="card {extra_class}">\n<h2>{title}</h2>\n{content}\n</section>'


def _bar(label: str, value: float, largest: float, extra: str = "") -> str:
    """One row of a bar chart. The label and extra must already be HTML."""
    return (
        f'<div class="row"><span>{label}</span>'
        f'<span class="track"><span class="bar" style="width:{_percent(value, largest)}%"></span>'
        f'{extra}</span><span class="value">{_inr(value)}</span></div>\n'
    )


def _recommendations(recommendations: list[tuple[int, dict[str, Any]]]) -> str:
    cards = "\n".join(_recommendation(number, item) for number, item in recommendations)
    return f"""<section>
<h2>Recommendations, largest saving first</h2>
<div class="recommendations">
{cards}
</div>
</section>"""


def _recommendation(number: int, item: dict[str, Any]) -> str:
    steps = "".join(f"<li>{escape(step)}</li>" for step in item["steps"])
    return f"""<article class="card" id="recommendation-{number}">
<h3>{number}. {escape(item["title"])}</h3>
<p><strong>Save {_inr(item["potential_savings"])}</strong> per month on {escape(item["service"])},
which costs {_inr(item["current_cost"])} now.</p>
<ul class="tags">
<li>{escape(item["recommendation_type"].replace("_", " ").capitalize())}</li>
<li>Effort: <strong>{escape(item["implementation_effort"])}</strong></li>
<li>Risk: <strong>{escape(item["risk_level"])}</strong></li>
<li>{escape(", ".join(item["cloud_providers"]))}</li>
</ul>
<p>{escape(item["description"])}</p>
<ol>{steps}</ol>
</article>"""


def _billing_table(billing: list[dict[str, Any]]) -> str:
    rows = "\n".join(
        f"<tr><td>{escape(record['service'])}</td><td>{escape(record['desc'])}</td>"
        f"<td>{escape(record['category'])}</td><td>{escape(record['region'])}</td>"
        f'<td class="value">{record["usage_quantity"]:,} {escape(record["unit"])}</td>'
        f'<td class="value">{_inr(record["cost_inr"])}</td></tr>'
        for record in sorted(billing, key=lambda record: record["cost_inr"], reverse=True)
    )
    return f"""<details class="card">
<summary>Show all {len(billing)} billing records</summary>
<div class="scroll">
<table>
<thead><tr><th>Service</th><th>Purpose</th><th>Category</th><th>Region</th>
<th class="value">Usage</th><th class="value">Cost</th></tr></thead>
<tbody>
{rows}
</tbody>
</table>
</div>
</details>"""


def _percent(value: float, largest: float) -> float:
    """Length of a bar as a percentage of the longest one."""
    return round(value / largest * 100, 2) if largest else 0


def _inr(amount: float) -> str:
    """Format as rupees, without decimals for whole amounts."""
    return f"₹{amount:,.2f}".removesuffix(".00")
