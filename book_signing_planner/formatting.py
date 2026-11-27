"""Small, dependency-free formatting helpers."""

from __future__ import annotations

from datetime import date, time
from decimal import ROUND_HALF_UP, Decimal

MONTHS = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)

WEEKDAYS = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
)


def format_date_long(value: date) -> str:
    return f"{WEEKDAYS[value.weekday()]}, {MONTHS[value.month - 1]} {value.day}, {value.year}"


def format_date_short(value: date) -> str:
    return f"{MONTHS[value.month - 1][:3]} {value.day}, {value.year}"


def format_time_12(value: time) -> str:
    hour = value.hour % 12 or 12
    suffix = "AM" if value.hour < 12 else "PM"
    return f"{hour}:{value.minute:02d} {suffix}"


def format_time_24(value: time) -> str:
    return f"{value.hour:02d}:{value.minute:02d}"


def format_money(value: Decimal, currency: str = "USD") -> str:
    rounded = value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    sign = "-" if rounded < 0 else ""
    amount = abs(rounded)
    if currency == "USD":
        return f"{sign}${amount:,.2f}"
    return f"{sign}{currency} {amount:,.2f}"


def money_number(value: Decimal) -> float:
    return float(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def percent_number(value: Decimal) -> float:
    return float((value * 100).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
