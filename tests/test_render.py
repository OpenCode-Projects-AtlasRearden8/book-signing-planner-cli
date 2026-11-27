from __future__ import annotations

import json
from dataclasses import replace
from decimal import Decimal

from book_signing_planner.models import Event
from book_signing_planner.planner import build_plan
from book_signing_planner.render import render_json, render_markdown


def test_markdown_contains_required_sections(event: Event) -> None:
    markdown = render_markdown(build_plan(event))
    for heading in (
        "## At a glance",
        "## Watch list",
        "## Stock and sales estimate",
        "## Budget and break-even",
        "## Travel plan",
        "## Timeline",
        "## Venue checklist",
        "## Packing list",
        "## Promotion",
        "## Follow-up tasks",
        "## Assumptions and limits",
    ):
        assert heading in markdown
    assert "- [ ] Confirm the venue, date, and load-in time in writing." in markdown
    assert "$384.81" in markdown
    assert "$141.77" in markdown
    assert "| Basis |" in markdown
    assert "| Estimated |" in markdown
    assert "Cedar Creek Community Library" in markdown
    assert "No AI draft requested" in markdown


def test_markdown_includes_generated_promo(event: Event) -> None:
    markdown = render_markdown(
        build_plan(event, promo_text="## Join us\n\nA friendly AI night.")
    )
    assert "## Join us" in markdown
    assert "No AI draft requested" not in markdown


def test_markdown_escapes_pipe_characters(event: Event) -> None:
    book = event.books[0]
    updated = type(book)(
        title="AI | Plain English",
        price=book.price,
        copies_owned=book.copies_owned,
        unit_cost=book.unit_cost,
        reserve=book.reserve,
        expected_sales=2,
    )
    event = type(event)(
        title=event.title,
        kind=event.kind,
        date=event.date,
        start_time=event.start_time,
        end_time=event.end_time,
        venue=event.venue,
        travel=event.travel,
        books=(updated, event.books[1]),
        budget=event.budget,
        sales=event.sales,
        promotion=event.promotion,
        follow_up=event.follow_up,
        cash_float=event.cash_float,
    )
    markdown = render_markdown(build_plan(event))
    assert "AI \\| Plain English" in markdown


def test_json_is_valid_and_machine_readable(event: Event) -> None:
    payload = json.loads(render_json(build_plan(event)))
    assert payload["schema_version"] == 1
    assert payload["event"]["title"] == "Cedar Creek AI Night"
    assert payload["event"]["date"] == "2027-03-13"
    assert payload["summary"]["copies_to_bring"] == 25
    assert payload["stock"][0]["title"] == "The Massive AI Manual"
    assert isinstance(payload["summary"]["projected_revenue"], float)
    assert payload["summary"]["break_even_revenue"] == 141.77
    assert payload["budget"]["break_even_revenue"] == 141.77
    assert payload["venue_checklist"][0]["phase"] == "Before the event"


def test_markdown_puts_minus_before_currency(event: Event) -> None:
    event = replace(event, budget=replace(event.budget, other=Decimal(5000)))
    markdown = render_markdown(build_plan(event))
    assert "-$" in markdown
    assert "$-" not in markdown
