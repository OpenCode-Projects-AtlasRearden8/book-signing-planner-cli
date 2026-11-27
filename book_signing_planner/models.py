"""Validated configuration objects for the book event planner."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date, time
from decimal import Decimal, InvalidOperation
from typing import Any


class ConfigError(ValueError):
    """Raised when an event configuration is missing or invalid."""


def _mapping(value: Any, path: str) -> Mapping[str, Any]:
    if not isinstance(value, dict):
        raise ConfigError(f"{path} must be a JSON object")
    return value


def _check_keys(data: Mapping[str, Any], allowed: Iterable[str], path: str) -> None:
    unknown = sorted(set(data) - set(allowed))
    if unknown:
        raise ConfigError(f"{path} has unknown key(s): {', '.join(unknown)}")


def _required(data: Mapping[str, Any], key: str, path: str) -> Any:
    if key not in data:
        raise ConfigError(f"{path}.{key} is required")
    return data[key]


def _string(value: Any, path: str, *, allow_empty: bool = False) -> str:
    if not isinstance(value, str):
        raise ConfigError(f"{path} must be a string")
    text = value.strip()
    if not text and not allow_empty:
        raise ConfigError(f"{path} cannot be empty")
    return text


def _integer(
    value: Any, path: str, *, minimum: int | None = None, maximum: int | None = None
) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ConfigError(f"{path} must be a whole number")
    if minimum is not None and value < minimum:
        raise ConfigError(f"{path} must be at least {minimum}")
    if maximum is not None and value > maximum:
        raise ConfigError(f"{path} must be at most {maximum}")
    return value


def _decimal(value: Any, path: str, *, minimum: Decimal | None = None) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise ConfigError(f"{path} must be a number")
    try:
        number = Decimal(str(value))
    except InvalidOperation as exc:
        raise ConfigError(f"{path} must be a number") from exc
    if not number.is_finite():
        raise ConfigError(f"{path} must be a finite number")
    if minimum is not None and number < minimum:
        raise ConfigError(f"{path} must be at least {minimum}")
    return number


def _boolean(value: Any, path: str) -> bool:
    if not isinstance(value, bool):
        raise ConfigError(f"{path} must be true or false")
    return value


def _date(value: Any, path: str) -> date:
    text = _string(value, path)
    try:
        return date.fromisoformat(text)
    except ValueError as exc:
        raise ConfigError(f"{path} must be an ISO date such as 2026-12-12") from exc


def _time(value: Any, path: str) -> time:
    text = _string(value, path)
    try:
        parsed = time.fromisoformat(text)
    except ValueError as exc:
        raise ConfigError(f"{path} must be a 24-hour time such as 18:30") from exc
    if parsed.tzinfo is not None:
        raise ConfigError(f"{path} must be a local time without a timezone suffix")
    if parsed.second or parsed.microsecond:
        raise ConfigError(f"{path} must use HH:MM without seconds")
    return parsed


def _string_list(value: Any, path: str) -> tuple[str, ...]:
    if not isinstance(value, list):
        raise ConfigError(f"{path} must be an array of strings")
    items = tuple(_string(item, f"{path}[{index}]") for index, item in enumerate(value))
    return items


def _currency(value: Any, path: str) -> str:
    text = _string(value, path).upper()
    if not re.fullmatch(r"[A-Z]{3}", text):
        raise ConfigError(f"{path} must be a three-letter currency code such as USD")
    return text


@dataclass(frozen=True)
class Book:
    title: str
    price: Decimal
    copies_owned: int
    unit_cost: Decimal
    reserve: int = 0
    expected_sales: int | None = None
    copies_to_bring: int | None = None

    @property
    def available(self) -> int:
        return self.copies_owned - self.reserve

    @classmethod
    def from_dict(cls, data: Any, path: str) -> Book:
        data = _mapping(data, path)
        _check_keys(
            data,
            (
                "title",
                "price",
                "copies_owned",
                "unit_cost",
                "reserve",
                "expected_sales",
                "copies_to_bring",
            ),
            path,
        )
        title = _string(_required(data, "title", path), f"{path}.title")
        price = _decimal(
            _required(data, "price", path), f"{path}.price", minimum=Decimal("0.01")
        )
        copies_owned = _integer(
            _required(data, "copies_owned", path), f"{path}.copies_owned", minimum=0
        )
        unit_cost = _decimal(
            _required(data, "unit_cost", path), f"{path}.unit_cost", minimum=Decimal(0)
        )
        reserve = _integer(data.get("reserve", 0), f"{path}.reserve", minimum=0)
        if reserve > copies_owned:
            raise ConfigError(f"{path}.reserve cannot exceed copies_owned")
        expected_sales = None
        if "expected_sales" in data:
            expected_sales = _integer(
                data["expected_sales"], f"{path}.expected_sales", minimum=0
            )
            if expected_sales > copies_owned - reserve:
                raise ConfigError(
                    f"{path}.expected_sales cannot exceed available stock after reserve"
                )
        copies_to_bring = None
        if "copies_to_bring" in data:
            copies_to_bring = _integer(
                data["copies_to_bring"], f"{path}.copies_to_bring", minimum=0
            )
            if copies_to_bring > copies_owned - reserve:
                raise ConfigError(
                    f"{path}.copies_to_bring cannot exceed available stock after reserve"
                )
            if expected_sales is not None and copies_to_bring < expected_sales:
                raise ConfigError(
                    f"{path}.copies_to_bring cannot be less than expected_sales"
                )
        return cls(
            title=title,
            price=price,
            copies_owned=copies_owned,
            unit_cost=unit_cost,
            reserve=reserve,
            expected_sales=expected_sales,
            copies_to_bring=copies_to_bring,
        )


@dataclass(frozen=True)
class Venue:
    name: str
    address: str
    expected_attendance: int
    contact: str = ""
    contact_email: str = ""
    setup_minutes: int = 45
    teardown_minutes: int = 30
    provides_table: bool = False
    provides_chairs: bool = False
    provides_microphone: bool = False
    notes: str = ""

    @classmethod
    def from_dict(cls, data: Any, path: str) -> Venue:
        data = _mapping(data, path)
        _check_keys(
            data,
            (
                "name",
                "address",
                "expected_attendance",
                "contact",
                "contact_email",
                "setup_minutes",
                "teardown_minutes",
                "provides_table",
                "provides_chairs",
                "provides_microphone",
                "notes",
            ),
            path,
        )
        name = _string(_required(data, "name", path), f"{path}.name")
        address = _string(_required(data, "address", path), f"{path}.address")
        expected_attendance = _integer(
            _required(data, "expected_attendance", path),
            f"{path}.expected_attendance",
            minimum=1,
        )
        contact = _string(data.get("contact", ""), f"{path}.contact", allow_empty=True)
        contact_email = _string(
            data.get("contact_email", ""), f"{path}.contact_email", allow_empty=True
        )
        if contact_email and not re.fullmatch(
            r"[^@\s]+@[^@\s]+\.[^@\s]+", contact_email
        ):
            raise ConfigError(f"{path}.contact_email must look like name@example.com")
        setup_minutes = _integer(
            data.get("setup_minutes", 45),
            f"{path}.setup_minutes",
            minimum=0,
            maximum=480,
        )
        teardown_minutes = _integer(
            data.get("teardown_minutes", 30),
            f"{path}.teardown_minutes",
            minimum=0,
            maximum=480,
        )
        provides_table = _boolean(
            data.get("provides_table", False), f"{path}.provides_table"
        )
        provides_chairs = _boolean(
            data.get("provides_chairs", False), f"{path}.provides_chairs"
        )
        provides_microphone = _boolean(
            data.get("provides_microphone", False), f"{path}.provides_microphone"
        )
        notes = _string(data.get("notes", ""), f"{path}.notes", allow_empty=True)
        return cls(
            name=name,
            address=address,
            expected_attendance=expected_attendance,
            contact=contact,
            contact_email=contact_email,
            setup_minutes=setup_minutes,
            teardown_minutes=teardown_minutes,
            provides_table=provides_table,
            provides_chairs=provides_chairs,
            provides_microphone=provides_microphone,
            notes=notes,
        )


@dataclass(frozen=True)
class Travel:
    origin: str
    distance_miles: Decimal
    drive_minutes: int
    buffer_minutes: int = 20
    parking_cost: Decimal = Decimal(0)
    tolls: Decimal = Decimal(0)
    fuel_cost: Decimal = Decimal(0)

    @property
    def total_cost(self) -> Decimal:
        return self.parking_cost + self.tolls + self.fuel_cost

    @classmethod
    def from_dict(cls, data: Any, path: str) -> Travel:
        data = _mapping(data, path)
        _check_keys(
            data,
            (
                "origin",
                "distance_miles",
                "drive_minutes",
                "buffer_minutes",
                "parking_cost",
                "tolls",
                "fuel_cost",
            ),
            path,
        )
        origin = _string(_required(data, "origin", path), f"{path}.origin")
        distance_miles = _decimal(
            _required(data, "distance_miles", path),
            f"{path}.distance_miles",
            minimum=Decimal(0),
        )
        drive_minutes = _integer(
            _required(data, "drive_minutes", path), f"{path}.drive_minutes", minimum=0
        )
        buffer_minutes = _integer(
            data.get("buffer_minutes", 20),
            f"{path}.buffer_minutes",
            minimum=0,
            maximum=240,
        )
        parking_cost = _decimal(
            data.get("parking_cost", 0), f"{path}.parking_cost", minimum=Decimal(0)
        )
        tolls = _decimal(data.get("tolls", 0), f"{path}.tolls", minimum=Decimal(0))
        fuel_cost = _decimal(
            data.get("fuel_cost", 0), f"{path}.fuel_cost", minimum=Decimal(0)
        )
        return cls(
            origin=origin,
            distance_miles=distance_miles,
            drive_minutes=drive_minutes,
            buffer_minutes=buffer_minutes,
            parking_cost=parking_cost,
            tolls=tolls,
            fuel_cost=fuel_cost,
        )


@dataclass(frozen=True)
class Budget:
    currency: str = "USD"
    printing: Decimal = Decimal(0)
    refreshments: Decimal = Decimal(0)
    giveaways: Decimal = Decimal(0)
    table_rental: Decimal = Decimal(0)
    other: Decimal = Decimal(0)

    @property
    def total(self) -> Decimal:
        return (
            self.printing
            + self.refreshments
            + self.giveaways
            + self.table_rental
            + self.other
        )

    @classmethod
    def from_dict(cls, data: Any, path: str) -> Budget:
        data = _mapping(data, path)
        _check_keys(
            data,
            (
                "currency",
                "printing",
                "refreshments",
                "giveaways",
                "table_rental",
                "other",
            ),
            path,
        )
        currency = _currency(data.get("currency", "USD"), f"{path}.currency")
        values = {}
        for key in ("printing", "refreshments", "giveaways", "table_rental", "other"):
            values[key] = _decimal(
                data.get(key, 0), f"{path}.{key}", minimum=Decimal(0)
            )
        return cls(currency=currency, **values)


@dataclass(frozen=True)
class SalesAssumptions:
    attendee_purchase_rate: Decimal = Decimal("0.55")
    average_books_per_buyer: Decimal = Decimal("1.0")

    @classmethod
    def from_dict(cls, data: Any, path: str) -> SalesAssumptions:
        data = _mapping(data, path)
        _check_keys(data, ("attendee_purchase_rate", "average_books_per_buyer"), path)
        rate = _decimal(
            data.get("attendee_purchase_rate", 0.55),
            f"{path}.attendee_purchase_rate",
            minimum=Decimal(0),
        )
        if rate > 1:
            raise ConfigError(f"{path}.attendee_purchase_rate must be between 0 and 1")
        average = _decimal(
            data.get("average_books_per_buyer", 1.0),
            f"{path}.average_books_per_buyer",
            minimum=Decimal("0.01"),
        )
        if average > 5:
            raise ConfigError(f"{path}.average_books_per_buyer must be 5 or less")
        return cls(attendee_purchase_rate=rate, average_books_per_buyer=average)


@dataclass(frozen=True)
class Promotion:
    audience: str = ""
    tone: str = ""
    channels: tuple[str, ...] = ()
    key_points: tuple[str, ...] = ()
    links: tuple[str, ...] = ()
    hashtags: tuple[str, ...] = ()

    @classmethod
    def from_dict(cls, data: Any, path: str) -> Promotion:
        data = _mapping(data, path)
        _check_keys(
            data,
            ("audience", "tone", "channels", "key_points", "links", "hashtags"),
            path,
        )
        audience = _string(
            data.get("audience", ""), f"{path}.audience", allow_empty=True
        )
        tone = _string(data.get("tone", ""), f"{path}.tone", allow_empty=True)
        channels = _string_list(data.get("channels", []), f"{path}.channels")
        key_points = _string_list(data.get("key_points", []), f"{path}.key_points")
        links = _string_list(data.get("links", []), f"{path}.links")
        hashtags = _string_list(data.get("hashtags", []), f"{path}.hashtags")
        return cls(
            audience=audience,
            tone=tone,
            channels=channels,
            key_points=key_points,
            links=links,
            hashtags=hashtags,
        )


@dataclass(frozen=True)
class FollowUp:
    thank_you_days: int = 2
    review_days: int = 7
    custom_tasks: tuple[str, ...] = ()

    @classmethod
    def from_dict(cls, data: Any, path: str) -> FollowUp:
        data = _mapping(data, path)
        _check_keys(data, ("thank_you_days", "review_days", "custom_tasks"), path)
        thank_you_days = _integer(
            data.get("thank_you_days", 2),
            f"{path}.thank_you_days",
            minimum=0,
            maximum=90,
        )
        review_days = _integer(
            data.get("review_days", 7), f"{path}.review_days", minimum=0, maximum=180
        )
        custom_tasks = _string_list(
            data.get("custom_tasks", []), f"{path}.custom_tasks"
        )
        return cls(
            thank_you_days=thank_you_days,
            review_days=review_days,
            custom_tasks=custom_tasks,
        )


@dataclass(frozen=True)
class Event:
    title: str
    kind: str
    date: date
    start_time: time
    end_time: time
    venue: Venue
    travel: Travel
    books: tuple[Book, ...]
    budget: Budget = Budget()
    sales: SalesAssumptions = SalesAssumptions()
    promotion: Promotion = Promotion()
    follow_up: FollowUp = FollowUp()
    cash_float: Decimal = Decimal(50)

    @property
    def duration_minutes(self) -> int:
        start = self.start_time.hour * 60 + self.start_time.minute
        end = self.end_time.hour * 60 + self.end_time.minute
        return end - start

    @classmethod
    def from_dict(cls, data: Any, path: str = "event") -> Event:
        data = _mapping(data, path)
        _check_keys(
            data,
            (
                "title",
                "kind",
                "date",
                "start_time",
                "end_time",
                "venue",
                "travel",
                "budget",
                "books",
                "sales",
                "promotion",
                "follow_up",
                "cash_float",
            ),
            path,
        )
        title = _string(_required(data, "title", path), f"{path}.title")
        kind = _string(_required(data, "kind", path), f"{path}.kind").lower()
        if kind not in {"signing", "reading", "hybrid"}:
            raise ConfigError(f"{path}.kind must be one of: signing, reading, hybrid")
        event_date = _date(_required(data, "date", path), f"{path}.date")
        start_time = _time(_required(data, "start_time", path), f"{path}.start_time")
        end_time = _time(_required(data, "end_time", path), f"{path}.end_time")
        if end_time <= start_time:
            raise ConfigError(f"{path}.end_time must be later than start_time")
        venue = Venue.from_dict(_required(data, "venue", path), f"{path}.venue")
        travel = Travel.from_dict(_required(data, "travel", path), f"{path}.travel")
        raw_books = _required(data, "books", path)
        if not isinstance(raw_books, list) or not raw_books:
            raise ConfigError(f"{path}.books must be a non-empty array")
        books = tuple(
            Book.from_dict(item, f"{path}.books[{index}]")
            for index, item in enumerate(raw_books)
        )
        seen_titles = set()
        for book in books:
            key = book.title.casefold()
            if key in seen_titles:
                raise ConfigError(
                    f"{path}.books contains duplicate title: {book.title}"
                )
            seen_titles.add(key)
        budget = Budget.from_dict(data.get("budget", {}), f"{path}.budget")
        sales = SalesAssumptions.from_dict(data.get("sales", {}), f"{path}.sales")
        promotion = Promotion.from_dict(data.get("promotion", {}), f"{path}.promotion")
        follow_up = FollowUp.from_dict(data.get("follow_up", {}), f"{path}.follow_up")
        cash_float = _decimal(
            data.get("cash_float", 50), f"{path}.cash_float", minimum=Decimal(0)
        )
        return cls(
            title=title,
            kind=kind,
            date=event_date,
            start_time=start_time,
            end_time=end_time,
            venue=venue,
            travel=travel,
            books=books,
            budget=budget,
            sales=sales,
            promotion=promotion,
            follow_up=follow_up,
            cash_float=cash_float,
        )


def event_from_document(document: Any) -> Event:
    """Load an Event from the top-level JSON document shape."""
    document = _mapping(document, "document")
    _check_keys(document, ("schema_version", "event"), "document")
    version = document.get("schema_version", 1)
    if isinstance(version, bool) or not isinstance(version, int) or version != 1:
        raise ConfigError("document.schema_version must be 1")
    return Event.from_dict(_required(document, "event", "document"), "event")
