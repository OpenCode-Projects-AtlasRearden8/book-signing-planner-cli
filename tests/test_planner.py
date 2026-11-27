from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from decimal import Decimal

from book_signing_planner.models import Event
from book_signing_planner.planner import build_plan, to_jsonable


def test_stock_budget_and_break_even(event: Event) -> None:
    plan = build_plan(event)
    summary = plan["summary"]
    assert summary["copies_to_bring"] == 25
    assert summary["projected_units_sold"] == 19
    assert summary["projected_revenue"] == Decimal("384.81")
    assert summary["fixed_event_costs"] == Decimal("97.50")
    assert summary["projected_net"] == Decimal("188.21")
    assert summary["break_even_units"] == 7
    assert summary["break_even_revenue"] == Decimal("141.77")
    assert summary["cash_to_prepare"] == Decimal("287.50")

    first, second = plan["stock"]
    assert first["expected_sales"] == 10
    assert first["copies_to_bring"] == 13
    assert first["expected_source"] == "estimated"
    assert first["projected_margin"] == Decimal("185.90")
    assert second["expected_sales"] == 9
    assert second["copies_to_bring"] == 12
    assert plan["budget"]["stock_cost"] == Decimal("130.00")
    assert plan["budget"]["projected_gross_profit"] == Decimal("285.71")
    assert plan["budget"]["break_even_revenue"] == Decimal("141.77")


def test_provided_sales_are_used(event: Event) -> None:
    books = (
        replace(event.books[0], expected_sales=12),
        replace(event.books[1], expected_sales=7),
    )
    event = replace(event, books=books)
    plan = build_plan(event)
    assert [row["expected_source"] for row in plan["stock"]] == ["provided", "provided"]
    assert [row["expected_sales"] for row in plan["stock"]] == [12, 7]
    assert [row["copies_to_bring"] for row in plan["stock"]] == [15, 10]
    assert any(
        "2 title(s) came from the config" in note for note in plan["assumptions"]
    )


def test_all_provided_sales_set_target_to_provided_total(event: Event) -> None:
    books = (
        replace(event.books[0], expected_sales=5),
        replace(event.books[1], expected_sales=5),
    )
    event = replace(event, books=books)
    plan = build_plan(event)
    assert any("plan target is 10 units" in note for note in plan["assumptions"])


def test_copies_to_bring_override(event: Event) -> None:
    override = replace(event.books[0], expected_sales=5, copies_to_bring=8)
    event = replace(event, books=(override, event.books[1]))
    plan = build_plan(event)
    assert plan["stock"][0]["copies_to_bring"] == 8


def test_checklist_timeline_packing_and_follow_up(event: Event) -> None:
    plan = build_plan(event)
    checklist_text = " ".join(
        task for phase in plan["venue_checklist"] for task in phase["tasks"]
    )
    assert "Reserve or rent a six-foot table" in checklist_text
    assert "Confirm whether the venue has a microphone" in checklist_text
    reading_items = next(
        group["items"] for group in plan["packing"] if group["category"] == "Reading"
    )
    assert "microphone" in " ".join(reading_items).lower()

    timeline = plan["timeline"]
    assert timeline[0]["label"] == "6 weeks before"
    assert timeline[-2]["label"] == "7 days after"
    event_day = next(item for item in timeline if item["label"] == "Event day")
    assert any("Leave Home office at 4:20 PM" in task for task in event_day["tasks"])

    packing_text = " ".join(
        item for category in plan["packing"] for item in category["items"]
    )
    assert "13 copies of The Massive AI Manual" in packing_text
    assert "Cash float of $60.00" in packing_text

    follow_up_text = " ".join(
        task for group in plan["follow_up"] for task in group["tasks"]
    )
    assert (
        "Ask the library whether a spring beginner-AI workshop date is open."
        in follow_up_text
    )
    assert "Enter income and expenses in bookkeeping." in follow_up_text


def test_reading_event_does_not_add_signing_desk(raw_event: dict) -> None:
    raw_event["kind"] = "reading"
    event = Event.from_dict(raw_event)
    plan = build_plan(event)
    categories = [group["category"] for group in plan["packing"]]
    assert "Reading" in categories
    assert "Signing desk" not in categories


def test_zero_sales_and_negative_net_are_flagged(raw_event: dict) -> None:
    raw_event["sales"]["attendee_purchase_rate"] = 0
    event = Event.from_dict(raw_event)
    plan = build_plan(event)
    assert plan["summary"]["projected_units_sold"] == 0
    assert plan["summary"]["copies_to_bring"] == 0
    assert plan["summary"]["break_even_units"] is None
    assert plan["summary"]["break_even_revenue"] is None
    assert any("Projected sales are zero" in note for note in plan["risk_notes"])


def test_long_drive_and_return_after_midnight_are_flagged(raw_event: dict) -> None:
    raw_event["travel"]["drive_minutes"] = 150
    raw_event["start_time"] = "20:00"
    raw_event["end_time"] = "22:00"
    event = Event.from_dict(raw_event)
    plan = build_plan(event)
    notes = " ".join(plan["risk_notes"])
    assert "two hours or more" in notes
    assert "after midnight" in notes


def test_jsonable_converts_dates_and_money(event: Event) -> None:
    payload = to_jsonable(build_plan(event))
    assert payload["event"]["date"] == "2027-03-13"
    assert payload["event"]["start_time"] == "18:30"
    assert payload["summary"]["projected_net"] == 188.21
    assert payload["travel_plan"]["departure"] == "2027-03-13T16:20"


def test_pack_override_caps_estimated_sales(raw_event: dict) -> None:
    raw_event["books"][0]["copies_to_bring"] = 5
    event = Event.from_dict(raw_event)
    plan = build_plan(event)
    first = plan["stock"][0]
    assert first["expected_sales"] == 5
    assert first["expected_capped"] is True
    assert any("expected sales were capped at 5" in note for note in plan["risk_notes"])


def test_estimated_sales_redistribute_after_stock_cap(raw_event: dict) -> None:
    raw_event["venue"]["expected_attendance"] = 100
    raw_event["sales"] = {
        "attendee_purchase_rate": 0.55,
        "average_books_per_buyer": 1,
    }
    raw_event["books"][0]["copies_owned"] = 10
    raw_event["books"][0]["reserve"] = 0
    raw_event["books"][1]["copies_owned"] = 100
    raw_event["books"][1]["reserve"] = 0
    event = Event.from_dict(raw_event)
    plan = build_plan(event)
    assert [row["expected_sales"] for row in plan["stock"]] == [10, 45]
    assert [row["copies_to_bring"] for row in plan["stock"]] == [10, 57]
    assert plan["summary"]["projected_units_sold"] == 55


def test_long_review_window_updates_follow_up_label(raw_event: dict) -> None:
    raw_event["follow_up"]["review_days"] = 30
    event = Event.from_dict(raw_event)
    plan = build_plan(event)
    assert "37 days after" in [group["label"] for group in plan["follow_up"]]
    assert "37 days after" in [item["label"] for item in plan["timeline"]]
    assert "Two-week follow-up" not in [group["label"] for group in plan["follow_up"]]


def test_signing_event_omits_reading_gear(raw_event: dict) -> None:
    raw_event["kind"] = "signing"
    event = Event.from_dict(raw_event)
    plan = build_plan(event)
    categories = [group["category"] for group in plan["packing"]]
    assert "Signing desk" in categories
    assert "Reading" not in categories


def test_negative_net_is_flagged(raw_event: dict) -> None:
    raw_event["budget"]["other"] = 5000
    event = Event.from_dict(raw_event)
    plan = build_plan(event)
    assert plan["summary"]["projected_net"] < 0
    assert any("Projected net is negative" in note for note in plan["risk_notes"])


def test_previous_day_departure_is_flagged(raw_event: dict) -> None:
    raw_event["start_time"] = "08:00"
    raw_event["end_time"] = "09:00"
    raw_event["travel"]["drive_minutes"] = 600
    event = Event.from_dict(raw_event)
    plan = build_plan(event)
    assert plan["travel_plan"]["departure"].date() == event.date - timedelta(days=1)
    assert any("previous day" in note for note in plan["risk_notes"])
