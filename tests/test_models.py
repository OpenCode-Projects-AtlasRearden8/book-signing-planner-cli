from __future__ import annotations

import copy

import pytest

from book_signing_planner.models import ConfigError, Event, event_from_document


def test_example_config_loads(event: Event) -> None:
    assert event.title == "Cedar Creek AI Night"
    assert event.kind == "hybrid"
    assert len(event.books) == 2
    assert event.books[0].available == 52
    assert event.duration_minutes == 90


def test_document_requires_schema_version_one(raw_document: dict) -> None:
    raw_document["schema_version"] = 2
    with pytest.raises(ConfigError, match="schema_version"):
        event_from_document(raw_document)


def test_rejects_unknown_keys(raw_event: dict) -> None:
    raw_event["venue"]["bad_key"] = True
    with pytest.raises(ConfigError, match="unknown key"):
        Event.from_dict(raw_event)


def test_rejects_bad_event_kind(raw_event: dict) -> None:
    raw_event["kind"] = "party"
    with pytest.raises(ConfigError, match="kind must be one of"):
        Event.from_dict(raw_event)


def test_rejects_end_before_start(raw_event: dict) -> None:
    raw_event["end_time"] = "17:00"
    with pytest.raises(ConfigError, match="end_time must be later"):
        Event.from_dict(raw_event)


def test_rejects_expected_sales_above_available(raw_event: dict) -> None:
    raw_event["books"][0]["expected_sales"] = 53
    with pytest.raises(ConfigError, match="expected_sales cannot exceed"):
        Event.from_dict(raw_event)


def test_rejects_copies_to_bring_below_expected_sales(raw_event: dict) -> None:
    raw_event["books"][0]["expected_sales"] = 10
    raw_event["books"][0]["copies_to_bring"] = 8
    with pytest.raises(ConfigError, match="cannot be less than expected_sales"):
        Event.from_dict(raw_event)


def test_rejects_duplicate_titles(raw_event: dict) -> None:
    raw_event["books"][1]["title"] = raw_event["books"][0]["title"].lower()
    with pytest.raises(ConfigError, match="duplicate title"):
        Event.from_dict(raw_event)


def test_accepts_provided_sales_and_stock_override(raw_event: dict) -> None:
    raw_event["books"][0]["expected_sales"] = 12
    raw_event["books"][0]["copies_to_bring"] = 15
    event = Event.from_dict(copy.deepcopy(raw_event))
    assert event.books[0].expected_sales == 12
    assert event.books[0].copies_to_bring == 15


def test_rejects_invalid_currency(raw_event: dict) -> None:
    raw_event["budget"]["currency"] = "dollars"
    with pytest.raises(ConfigError, match="three-letter currency"):
        Event.from_dict(raw_event)


def test_rejects_fractional_schema_version(raw_document: dict) -> None:
    raw_document["schema_version"] = 1.0
    with pytest.raises(ConfigError, match="schema_version"):
        event_from_document(raw_document)


def test_rejects_time_with_seconds(raw_event: dict) -> None:
    raw_event["start_time"] = "18:30:45"
    with pytest.raises(ConfigError, match="HH:MM"):
        Event.from_dict(raw_event)


def test_rejects_copies_to_bring_above_available(raw_event: dict) -> None:
    raw_event["books"][0]["copies_to_bring"] = 53
    with pytest.raises(ConfigError, match="cannot exceed available stock"):
        Event.from_dict(raw_event)
