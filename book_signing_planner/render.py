"""Render plans as Markdown or JSON."""

from __future__ import annotations

import json
from datetime import date, datetime
from typing import Any

from .formatting import (
    format_date_long,
    format_date_short,
    format_money,
    format_time_12,
)
from .planner import to_jsonable


def _money(value: Any, currency: str) -> str:
    return format_money(value, currency)


def _cell(value: Any) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def _date_label(value: date) -> str:
    return format_date_long(value)


def _datetime_label(value: datetime) -> str:
    return f"{format_date_short(value)} at {format_time_12(value.time())}"


def _tasks(tasks: list[str]) -> list[str]:
    return [f"- [ ] {task}" for task in tasks]


def _section(title: str, lines: list[str]) -> list[str]:
    return [f"## {title}", "", *lines, ""]


def render_markdown(plan: dict[str, Any]) -> str:
    event = plan["event"]
    summary = plan["summary"]
    budget = plan["budget"]
    currency = budget["currency"]
    lines: list[str] = []

    lines.extend(
        [
            f"# Book event plan: {event['title']}",
            "",
            (
                f"**{event['kind_label']}** · {_date_label(event['date'])} · "
                f"{format_time_12(event['start_time'])}–{format_time_12(event['end_time'])}"
            ),
            "",
            f"**Venue:** {event['venue']['name']}, {event['venue']['address']}",
        ]
    )
    if event["venue"]["contact"]:
        lines.append(f"**Venue contact:** {event['venue']['contact']}")
    if event["venue"]["notes"]:
        lines.extend(["", f"> **Venue note:** {event['venue']['notes']}"])
    lines.append("")

    lines.extend(
        _section(
            "At a glance",
            [
                "| Metric | Value |",
                "| --- | ---: |",
                f"| Expected attendance | {summary['expected_attendance']} |",
                f"| Copies to bring | {summary['copies_to_bring']} |",
                f"| Projected copies sold | {summary['projected_units_sold']} |",
                f"| Projected revenue | {_money(summary['projected_revenue'], currency)} |",
                f"| Fixed event costs | {_money(summary['fixed_event_costs'], currency)} |",
                f"| Projected net | {_money(summary['projected_net'], currency)} |",
                f"| Break-even copies | {summary['break_even_units'] if summary['break_even_units'] is not None else 'Not reachable at this mix'} |",
                f"| Break-even revenue | {_money(summary['break_even_revenue'], currency) if summary['break_even_revenue'] is not None else 'Not reachable at this mix'} |",
                f"| Cash to prepare | {_money(summary['cash_to_prepare'], currency)} |",
            ],
        )
    )

    risk_lines = [f"- {note}" for note in plan["risk_notes"]]
    if not risk_lines:
        risk_lines = [
            "- No automatic risks flagged. Recheck venue rules, stock, and payment setup before announcing."
        ]
    lines.extend(_section("Watch list", risk_lines))

    stock_lines = [
        "Available copies are owned minus reserve. Basis shows whether expected sales came from the event file or the estimate.",
        "",
        "| Title | Price | Available | Expected | Basis | Bring | Revenue | Margin |",
        "| --- | ---: | ---: | ---: | --- | ---: | ---: | ---: |",
    ]
    for row in plan["stock"]:
        basis = "Config" if row["expected_source"] == "provided" else "Estimated"
        stock_lines.append(
            f"| {_cell(row['title'])} | {_money(row['price'], currency)} | {row['available']} | "
            f"{row['expected_sales']} | {basis} | {row['copies_to_bring']} | "
            f"{_money(row['projected_revenue'], currency)} | {_money(row['projected_margin'], currency)} |"
        )
    stock_lines.append(
        f"| **Total** | | | **{summary['projected_units_sold']}** | | **{summary['copies_to_bring']}** | "
        f"**{_money(budget['projected_revenue'], currency)}** | "
        f"**{_money(budget['projected_gross_profit'], currency)}** |"
    )
    lines.extend(_section("Stock and sales estimate", stock_lines))

    budget_lines = [
        "| Line item | Category | Amount |",
        "| --- | --- | ---: |",
    ]
    for item in budget["line_items"]:
        budget_lines.append(
            f"| {_cell(item['label'])} | {_cell(item['category'])} | {_money(item['amount'], currency)} |"
        )
    budget_lines.extend(
        [
            f"| **Fixed event costs** | | **{_money(budget['fixed_event_costs'], currency)}** |",
            f"| Stock investment ({summary['copies_to_bring']} copies) | Inventory | {_money(budget['stock_cost'], currency)} |",
            f"| Cash float | Cash | {_money(budget['cash_float'], currency)} |",
            f"| **Total cash to prepare** | | **{_money(budget['total_cash_to_prepare'], currency)}** |",
            "",
            "| Projection | Amount |",
            "| --- | ---: |",
            f"| Projected revenue | {_money(budget['projected_revenue'], currency)} |",
            f"| Projected book cost | {_money(budget['projected_book_cost'], currency)} |",
            f"| Projected gross profit | {_money(budget['projected_gross_profit'], currency)} |",
            f"| Fixed event costs | {_money(budget['fixed_event_costs'], currency)} |",
            f"| Projected net | {_money(budget['projected_net'], currency)} |",
            f"| Break-even copies | {budget['break_even_units'] if budget['break_even_units'] is not None else 'Not reachable at this mix'} |",
        ]
    )
    lines.extend(_section("Budget and break-even", budget_lines))

    travel = plan["travel_plan"]
    travel_lines = [
        "| Travel detail | Plan |",
        "| --- | --- |",
        f"| From | {_cell(travel['origin'])} |",
        f"| To | {_cell(travel['destination'])} |",
        f"| Round trip | {travel['round_trip_miles']:g} miles |",
        f"| Drive each way | {travel['drive_minutes_each_way']} minutes plus {travel['buffer_minutes']} minute buffer |",
        f"| Leave | {_datetime_label(travel['departure'])} |",
        f"| Arrive and set up | {_datetime_label(travel['arrival'])} |",
        f"| Event | {format_time_12(event['start_time'])}–{format_time_12(event['end_time'])} |",
        f"| Leave venue | {_datetime_label(travel['return_departure'])} |",
        f"| Home estimate | {_datetime_label(travel['home_arrival'])} |",
        f"| Travel cost | {_money(travel['travel_cost'], currency)} |",
    ]
    if travel["notes"]:
        travel_lines.extend(["", *[f"- {note}" for note in travel["notes"]]])
    lines.extend(_section("Travel plan", travel_lines))

    timeline_lines: list[str] = []
    for milestone in plan["timeline"]:
        timeline_lines.extend(
            [f"### {_date_label(milestone['date'])} · {milestone['label']}", ""]
        )
        timeline_lines.extend(_tasks(milestone["tasks"]))
        timeline_lines.append("")
    lines.extend(_section("Timeline", timeline_lines))

    checklist_lines: list[str] = []
    for phase in plan["venue_checklist"]:
        checklist_lines.extend([f"### {phase['phase']}", ""])
        checklist_lines.extend(_tasks(phase["tasks"]))
        checklist_lines.append("")
    lines.extend(_section("Venue checklist", checklist_lines))

    packing_lines: list[str] = []
    for category in plan["packing"]:
        packing_lines.extend([f"### {category['category']}", ""])
        packing_lines.extend(_tasks(category["items"]))
        packing_lines.append("")
    lines.extend(_section("Packing list", packing_lines))

    promotion = plan["promotion"]
    promo_lines: list[str] = []
    if promotion["audience"]:
        promo_lines.append(f"- **Audience:** {promotion['audience']}")
    if promotion["tone"]:
        promo_lines.append(f"- **Tone:** {promotion['tone']}")
    if promotion["channels"]:
        promo_lines.append(f"- **Channels:** {', '.join(promotion['channels'])}")
    if promotion["links"]:
        promo_lines.append(f"- **Links:** {', '.join(promotion['links'])}")
    if promotion["hashtags"]:
        promo_lines.append(f"- **Hashtags:** {' '.join(promotion['hashtags'])}")
    if promotion["key_points"]:
        promo_lines.extend(["", "### Key points", ""])
        promo_lines.extend(f"- {point}" for point in promotion["key_points"])
    promo_lines.extend(["", "### Draft promo copy", ""])
    if promotion["draft"]:
        promo_lines.append(promotion["draft"].strip())
    else:
        promo_lines.append(
            "No AI draft requested. Run `book-signing-planner plan <config> --promo` "
            "to draft copy with a local OpenAI-compatible model."
        )
    lines.extend(_section("Promotion", promo_lines))

    follow_lines: list[str] = []
    for milestone in plan["follow_up"]:
        follow_lines.extend(
            [f"### {_date_label(milestone['date'])} · {milestone['label']}", ""]
        )
        follow_lines.extend(_tasks(milestone["tasks"]))
        follow_lines.append("")
    lines.extend(_section("Follow-up tasks", follow_lines))

    assumption_lines = [f"- {item}" for item in plan["assumptions"]]
    lines.extend(_section("Assumptions and limits", assumption_lines))

    lines.extend(
        [
            "---",
            "",
            (
                "Generated by `book-signing-planner`. Estimates only; verify venue rules, taxes, "
                "payment processing, and travel conditions before the event."
            ),
            "",
        ]
    )
    return "\n".join(lines)


def render_json(plan: dict[str, Any]) -> str:
    return json.dumps(to_jsonable(plan), indent=2, ensure_ascii=False) + "\n"
