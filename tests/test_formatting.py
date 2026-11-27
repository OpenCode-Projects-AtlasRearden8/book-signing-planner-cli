from __future__ import annotations

from datetime import date, time
from decimal import Decimal

from book_signing_planner.formatting import (
    format_date_long,
    format_date_short,
    format_money,
    format_time_12,
    money_number,
    percent_number,
)


def test_format_money_handles_negative_values_and_currencies() -> None:
    assert format_money(Decimal("1234.5"), "USD") == "$1,234.50"
    assert format_money(Decimal("-12.5"), "USD") == "-$12.50"
    assert format_money(Decimal("-12.5"), "EUR") == "-EUR 12.50"
    assert format_money(Decimal(0), "USD") == "$0.00"


def test_time_and_date_formatting() -> None:
    assert format_time_12(time(0, 5)) == "12:05 AM"
    assert format_time_12(time(12, 0)) == "12:00 PM"
    assert format_time_12(time(23, 59)) == "11:59 PM"
    assert format_date_long(date(2027, 3, 13)) == "Saturday, March 13, 2027"
    assert format_date_short(date(2027, 3, 13)) == "Mar 13, 2027"


def test_number_helpers_round_for_output() -> None:
    assert money_number(Decimal("1.005")) == 1.01
    assert percent_number(Decimal("0.769")) == 76.9
