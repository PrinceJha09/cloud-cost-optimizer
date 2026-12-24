"""Formats the results as an HTML dashboard: one file that works offline.

Text from the LLM or the user always goes through escape(), so that characters
such as < and & are shown as text instead of being read as HTML.
"""

import math
from html import escape
from pathlib import Path
from typing import Any

CSS_FILE = Path(__file__).with_name("html_report.css")
JS_FILE = Path(__file__).with_name("html_report.js")

# The donut shows the most expensive services in their own color and puts the
# rest together as "Other", because more colors are hard to tell apart.
OWN_COLORS = 7
OTHER = OWN_COLORS + 1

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
<script>
{js}</script>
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
    colors = _service_colors(report["analysis"]["service_costs"])
    sections = [
        _header(profile, billing),
        _kpi_cards(report),
        '<div class="charts">',
        _service_donut(report["analysis"], colors),
        _budget_chart(report),
        _savings_chart(recommendations, colors),
        "</div>",
        _recommendations(recommendations, colors),
        _billing_table(billing),
    ]
    return PAGE.format(
        title=escape(profile["name"]),
        css=CSS_FILE.read_text(encoding="utf-8"),
        js=JS_FILE.read_text(encoding="utf-8"),
        content="\n".join(sections),
    )


def _service_colors(service_costs: dict[str, float]) -> dict[str, int]:
    """Give each service a color number, 1 for the most expensive one."""
    names = sorted(service_costs, key=lambda name: service_costs[name], reverse=True)
    return {name: min(position, OTHER) for position, name in enumerate(names, start=1)}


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


def _service_donut(analysis: dict[str, Any], colors: dict[str, int]) -> str:
    """A donut chart. html_report.js shows details on hover and filters on click."""
    total = analysis["total_monthly_cost"]
    slices: dict[int, float] = {}
    for name, cost in analysis["service_costs"].items():
        slices[colors[name]] = slices.get(colors[name], 0) + cost
    names = {color: name for name, color in colors.items() if color != OTHER}
    names[OTHER] = "Other services"

    paths = legend = ""
    start = 0.0
    for color, cost in sorted(slices.items()):
        name = escape(names[color])
        share = cost / total if total else 0
        data = (
            f'data-color="{color}" data-name="{name}" data-cost="{_inr(cost)}" '
            f'data-share="{share:.1%}"'
        )
        paths += f'<path class="slice color-{color}" {data} d="{_arc(start, share)}"></path>\n'
        is_high = names[color] in analysis["high_cost_services"]
        marker = " <small>High cost</small>" if is_high else ""
        legend += (
            f'<button type="button" class="legend color-{color}" {data} aria-pressed="false">'
            f'<span class="dot"></span><span>{name}{marker}</span>'
            f'<span class="value">{_inr(cost)}</span>'
            f'<span class="value muted">{share:.1%}</span></button>\n'
        )
        start += share
    return _chart(
        "Monthly cost by service",
        f"""<div class="donut-layout">
<div class="donut">
<svg viewBox="-100 -100 200 200" aria-hidden="true">
{paths}</svg>
<div class="donut-center">
<span class="muted" id="center-name">Total</span>
<strong id="center-cost">{_inr(total)}</strong>
<span class="muted" id="center-share">per month</span>
</div>
</div>
<div>
{legend}</div>
</div>
<p class="muted">Click a service to see only its recommendations.</p>""",
    )


def _arc(start: float, share: float) -> str:
    """SVG path of one donut slice. start and share are parts of a full circle."""
    radius = 80
    end = start + max(share - 0.004, 0.001)  # Leave a small gap before the next slice.
    points = []
    for position in (start, end):
        angle = 2 * math.pi * position - math.pi / 2  # Start at the top.
        points.append(f"{radius * math.cos(angle):.3f} {radius * math.sin(angle):.3f}")
    large = 1 if share > 0.5 else 0
    return f"M {points[0]} A {radius} {radius} 0 {large} 1 {points[1]}"


def _budget_chart(report: dict[str, Any]) -> str:
    """Compare the cost now and after savings. html_report.js updates it."""
    analysis = report["analysis"]
    total, budget = analysis["total_monthly_cost"], analysis["budget"]
    after = round(total - report["summary"]["total_potential_savings"], 2)
    count = len(report["recommendations"])
    largest = max(total, budget)
    line = f'<span class="limit" style="left:{_percent(budget, largest)}%"></span>'
    difference = f"{_inr(abs(budget - after))} {'below' if after <= budget else 'above'} the budget"
    return _chart(
        "Cost after savings",
        f"""<div id="budget" data-total="{total}" data-budget="{budget}">
<p class="number" id="after-cost">{_inr(after)}</p>
<p><strong id="after-difference">{difference}</strong>
<span class="muted" id="after-count">with {count} of {count} savings applied</span></p>
{_bar("Now", total, largest, line)}<div id="after-row">
{_bar("After savings", after, largest, line)}</div>
<p class="muted"><span class="limit-key"></span>Monthly budget: {_inr(budget)}</p>
</div>""",
    )


def _savings_chart(
    recommendations: list[tuple[int, dict[str, Any]]], colors: dict[str, int]
) -> str:
    """Bars with a checkbox each, to try out which savings to apply."""
    largest = recommendations[0][1]["potential_savings"]
    rows = ""
    for number, item in recommendations:
        title = escape(item["title"])
        checkbox = (
            f'<input type="checkbox" checked autocomplete="off" aria-label="Apply {title}" '
            f'data-service="{escape(item["service"])}" data-cost="{item["current_cost"]}" '
            f'data-saving="{item["potential_savings"]}" data-risk="{item["risk_level"]}"> '
        )
        link = f'<a href="#recommendation-{number}">{number}. {title}</a>'
        bar = _bar(checkbox + link, item["potential_savings"], largest)
        rows += f'<div class="saving color-{colors[item["service"]]}">{bar}</div>\n'
    return _chart(
        "Choose which savings to apply",
        f"""<p class="controls">
<button type="button" data-select="all">Select all</button>
<button type="button" data-select="low">Low risk only</button>
<button type="button" data-select="none">Clear</button>
</p>
{rows}<p class="muted">Bar colors match the services above. Savings for one service count up to
its full cost at most.</p>""",
        "wide",
    )


def _chart(title: str, content: str, extra_class: str = "") -> str:
    return f'<section class="card {extra_class}">\n<h2>{title}</h2>\n{content}\n</section>'


def _bar(label: str, value: float, largest: float, extra: str = "") -> str:
    """One row of a bar chart. The label and extra must already be HTML."""
    return (
        f'<div class="row"><span>{label}</span>'
        f'<span class="track"><span class="bar" style="width:{_percent(value, largest)}%"></span>'
        f'{extra}</span><span class="value">{_inr(value)}</span></div>\n'
    )


def _recommendations(
    recommendations: list[tuple[int, dict[str, Any]]], colors: dict[str, int]
) -> str:
    cards = "\n".join(
        _recommendation(number, item, colors[item["service"]]) for number, item in recommendations
    )
    return f"""<section>
<h2>Recommendations, largest saving first</h2>
<p id="filter" hidden><span id="filter-text"></span>
<button type="button" id="show-all">Show all</button></p>
<div class="recommendations">
{cards}
</div>
</section>"""


def _recommendation(number: int, item: dict[str, Any], color: int) -> str:
    steps = "".join(f"<li>{escape(step)}</li>" for step in item["steps"])
    return f"""<article id="recommendation-{number}" class="card color-{color}" data-color="{color}">
<h3>{number}. {escape(item["title"])}</h3>
<p><strong>Save {_inr(item["potential_savings"])}</strong> per month on
<span class="dot"></span> {escape(item["service"])},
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
