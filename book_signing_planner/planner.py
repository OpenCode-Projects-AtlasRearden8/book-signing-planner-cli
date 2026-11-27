"""Build a complete, deterministic event plan from a validated Event."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal
from typing import Any

from .formatting import format_money, format_time_12, money_number, percent_number
from .models import Book, Event

KIND_LABELS = {
    "signing": "Book signing",
    "reading": "Author reading",
    "hybrid": "Reading and signing",
}


def _round_units(value: Decimal) -> int:
    return int(value.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _ceil_units(value: Decimal) -> int:
    return int(value.to_integral_value(rounding=ROUND_CEILING))


def _add_days(day: date, offset: int) -> date:
    return day + timedelta(days=offset)


def _format_rate(value: Decimal) -> str:
    return f"{float(value * 100):g}%"


def _allocate_missing(
    remaining: int, missing: list[int], books: list[Book]
) -> dict[int, int]:
    """Split a target across estimated titles without exceeding available stock."""
    allocations = {index: 0 for index in missing}
    capacities = {index: books[index].available for index in missing}
    active = [index for index in missing if capacities[index] > 0]
    while remaining > 0 and active:
        base, extra = divmod(remaining, len(active))
        if base == 0:
            for index in active[:remaining]:
                allocations[index] += 1
            break
        for position, index in enumerate(active):
            share = base + (1 if position < extra else 0)
            capacity_left = capacities[index] - allocations[index]
            give = min(share, capacity_left)
            if give:
                allocations[index] += give
                remaining -= give
        active = [index for index in active if allocations[index] < capacities[index]]
    return allocations


def _expected_sales(event: Event) -> tuple[dict[int, int], int, int, int]:
    books = list(event.books)
    provided = {
        index: book.expected_sales
        for index, book in enumerate(books)
        if book.expected_sales is not None
    }
    missing = [index for index, book in enumerate(books) if book.expected_sales is None]
    attendance_target = _round_units(
        Decimal(event.venue.expected_attendance)
        * event.sales.attendee_purchase_rate
        * event.sales.average_books_per_buyer
    )
    allocations = {
        index: value for index, value in provided.items() if value is not None
    }
    provided_total = sum(allocations.values())
    target = max(attendance_target, provided_total) if missing else provided_total
    remaining = max(0, target - provided_total)
    if missing:
        allocations.update(_allocate_missing(remaining, missing, books))
    return allocations, target, len(provided), len(missing)


def _stock_rows(event: Event) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    allocations, target, provided_count, missing_count = _expected_sales(event)
    rows: list[dict[str, Any]] = []
    total_bring = 0
    total_expected = 0
    stock_cost = Decimal(0)
    retail_value = Decimal(0)
    projected_revenue = Decimal(0)
    projected_book_cost = Decimal(0)

    for index, book in enumerate(event.books):
        expected = allocations[index]
        if book.copies_to_bring is not None:
            bring = book.copies_to_bring
        elif expected == 0:
            bring = 0
        else:
            buffer = max(3, _ceil_units(Decimal(expected) * Decimal("0.25")))
            bring = min(book.available, expected + buffer)

        expected_capped = expected > bring
        if expected_capped:
            expected = bring

        row_stock_cost = book.unit_cost * bring
        row_retail_value = book.price * bring
        row_revenue = book.price * expected
        row_book_cost = book.unit_cost * expected
        row_margin = row_revenue - row_book_cost
        sell_through = Decimal(expected) / Decimal(bring) if bring else Decimal(0)

        rows.append(
            {
                "title": book.title,
                "price": book.price,
                "copies_owned": book.copies_owned,
                "reserve": book.reserve,
                "available": book.available,
                "expected_sales": expected,
                "expected_source": "provided"
                if book.expected_sales is not None
                else "estimated",
                "expected_capped": expected_capped,
                "copies_to_bring": bring,
                "sell_through_percent": percent_number(sell_through),
                "stock_cost": row_stock_cost,
                "retail_value": row_retail_value,
                "projected_revenue": row_revenue,
                "projected_book_cost": row_book_cost,
                "projected_margin": row_margin,
            }
        )
        total_bring += bring
        total_expected += expected
        stock_cost += row_stock_cost
        retail_value += row_retail_value
        projected_revenue += row_revenue
        projected_book_cost += row_book_cost

    totals = {
        "target_units": target,
        "provided_title_count": provided_count,
        "estimated_title_count": missing_count,
        "copies_to_bring": total_bring,
        "projected_units_sold": total_expected,
        "stock_cost": stock_cost,
        "retail_value": retail_value,
        "projected_revenue": projected_revenue,
        "projected_book_cost": projected_book_cost,
        "projected_gross_profit": projected_revenue - projected_book_cost,
    }
    return rows, totals


def _travel_plan(event: Event) -> dict[str, Any]:
    start_dt = datetime.combine(event.date, event.start_time)
    end_dt = datetime.combine(event.date, event.end_time)
    setup_start = start_dt - timedelta(minutes=event.venue.setup_minutes)
    departure = setup_start - timedelta(
        minutes=event.travel.drive_minutes + event.travel.buffer_minutes
    )
    return_departure = end_dt + timedelta(minutes=event.venue.teardown_minutes)
    home_arrival = return_departure + timedelta(minutes=event.travel.drive_minutes)

    notes: list[str] = []
    if departure.date() != event.date:
        notes.append(
            "Departure falls on the previous day; book an overnight stay or adjust the schedule."
        )
    if home_arrival.date() != event.date:
        notes.append(
            "The return trip is expected to arrive after midnight; plan for fatigue."
        )
    if event.travel.drive_minutes >= 120:
        notes.append(
            "The drive is two hours or more each way; add a rest break and a backup driver if possible."
        )

    return {
        "origin": event.travel.origin,
        "destination": f"{event.venue.name}, {event.venue.address}",
        "distance_miles": event.travel.distance_miles,
        "round_trip_miles": event.travel.distance_miles * 2,
        "drive_minutes_each_way": event.travel.drive_minutes,
        "buffer_minutes": event.travel.buffer_minutes,
        "departure": departure,
        "arrival": setup_start,
        "setup_start": setup_start,
        "event_start": start_dt,
        "event_end": end_dt,
        "return_departure": return_departure,
        "home_arrival": home_arrival,
        "parking_cost": event.travel.parking_cost,
        "tolls": event.travel.tolls,
        "fuel_cost": event.travel.fuel_cost,
        "travel_cost": event.travel.total_cost,
        "notes": notes,
    }


def _venue_checklist(event: Event, travel: dict[str, Any]) -> list[dict[str, Any]]:
    venue = event.venue
    before = [
        "Confirm the date, event time, and load-in window in writing.",
        (
            f"Confirm load-in at {format_time_12(travel['arrival'].time())} and load-out by "
            f"{format_time_12(travel['return_departure'].time())}."
        ),
        f"Confirm capacity and a comfortable layout for {venue.expected_attendance} attendees.",
        "Confirm that book sales are allowed and whether the venue collects a commission.",
        "Confirm sales-tax handling and whether a resale or consignment form is required.",
        "Confirm accessibility, restrooms, water, and a quiet place to sign.",
        "Confirm Wi-Fi or cell coverage for card payments.",
        "Confirm where signs may go and which tape or fasteners are allowed.",
        "Confirm parking, loading-zone access, and any after-hours entry instructions.",
        "Send the venue a short event blurb and confirm its newsletter or calendar deadline.",
    ]
    if venue.provides_table:
        before.append("Confirm the venue's table size and location.")
    else:
        before.append(
            "Reserve or rent a six-foot table; the venue does not provide one."
        )
    if venue.provides_chairs:
        before.append("Confirm the chair count and whether extra chairs are available.")
    else:
        before.append("Bring two folding chairs; the venue does not provide them.")
    if event.kind in {"reading", "hybrid"}:
        if venue.provides_microphone:
            before.append("Confirm and test the venue microphone and speaker.")
        else:
            before.append(
                "Confirm whether the venue has a microphone; if not, bring a portable speaker."
            )
    if event.kind in {"signing", "hybrid"}:
        before.append("Confirm the signing table location and space for a queue.")
    if venue.expected_attendance >= 50:
        before.append(
            f"Agree on a queue and overflow plan for {venue.expected_attendance}+ attendees."
        )
    if event.budget.refreshments > 0:
        before.append("Confirm food and drink rules and who supplies serving utensils.")
    if venue.contact:
        before.append(f"Confirm a day-of phone number for {venue.contact}.")
    else:
        before.append("Get a day-of contact name and phone number.")
    if venue.contact_email:
        before.append(
            f"Email final questions to {venue.contact_email} at least one week before the event."
        )

    day_of = [
        f"Arrive at {format_time_12(travel['arrival'].time())} and check in with venue staff.",
        f"Set up books, signage, and the payment station by {format_time_12(event.start_time)}.",
        "Test the card reader and count the cash float before doors open.",
        "Place clear price signs and a visible 'signed copies' sign.",
        "Post a short 'we are here' update only if the venue permits it.",
        "Keep the signing line moving and restock the display after each rush.",
        "Take three to five photos only with permission.",
        f"Pack up by {format_time_12(travel['return_departure'].time())} and leave the space clean.",
        "Thank venue staff and confirm any sales report or invoice.",
    ]
    after = [
        "Send the venue a thank-you note within two days.",
        "Confirm any commission, donation, or invoice.",
        "Ask whether the venue would host a future reading or workshop.",
        "Record attendance, sales, and one thing the venue did well.",
    ]
    return [
        {"phase": "Before the event", "tasks": before},
        {"phase": "Day of the event", "tasks": day_of},
        {"phase": "After the event", "tasks": after},
    ]


def _timeline(
    event: Event, travel: dict[str, Any], totals: dict[str, Any]
) -> list[dict[str, Any]]:
    channels = (
        ", ".join(event.promotion.channels)
        if event.promotion.channels
        else "your promotion channels"
    )
    stock_line = (
        f"Reserve stock: {totals['copies_to_bring']} copies across "
        f"{len(event.books)} title{'s' if len(event.books) != 1 else ''}."
    )
    milestones: list[tuple[int, str, list[str]]] = [
        (
            -42,
            "6 weeks before",
            [
                "Confirm the venue, date, and load-in time in writing.",
                stock_line,
                "Choose an RSVP or headcount method.",
                "Add the event to your website, calendar, and author profiles.",
            ],
        ),
        (
            -28,
            "4 weeks before",
            [
                f"Send the announcement to {channels}.",
                "Print price signs, bookmarks, and a receipt book.",
                f"Set aside a cash float of {format_money(event.cash_float, event.budget.currency)}.",
                "Confirm the card reader and a backup payment method.",
            ],
        ),
        (
            -14,
            "2 weeks before",
            [
                "Confirm expected attendance with the venue.",
                "Count stock and set aside reserve copies.",
                "Map the route, parking, and loading access.",
                "Send the venue a reminder and final promo details.",
            ],
        ),
        (
            -7,
            "1 week before",
            [
                "Send a reminder to your email list and social channels.",
                "Print this checklist and the day-of contact sheet.",
                "Charge the card reader, phone, and backup battery.",
                "Pack signing pens, receipt book, and giveaways.",
            ],
        ),
        (
            -2,
            "2 days before",
            [
                f"Check weather and traffic for the {format_time_12(travel['departure'].time())} departure.",
                "Prepare small bills for the cash float.",
                "Stage boxes by title and label the reserve copies.",
                "Print directions and save the venue contact offline.",
            ],
        ),
        (
            -1,
            "Day before",
            [
                "Load books, display kit, and signage into the car.",
                "Set out clothes, snacks, and a weather layer.",
                f"Confirm the {format_time_12(travel['departure'].time())} departure time.",
            ],
        ),
    ]
    if event.kind in {"reading", "hybrid"}:
        milestones[1][2].append("Choose and rehearse a ten-minute reading excerpt.")
    event_day = [
        f"Leave {event.travel.origin} at {format_time_12(travel['departure'].time())}.",
        f"Arrive at {format_time_12(travel['arrival'].time())} and check in.",
        f"Set up by {format_time_12(event.start_time)}.",
        f"Event runs {format_time_12(event.start_time)} to {format_time_12(event.end_time)}.",
        f"Pack up and leave by {format_time_12(travel['return_departure'].time())}.",
        f"Plan to be home around {format_time_12(travel['home_arrival'].time())}.",
    ]
    milestones.append((0, "Event day", event_day))
    milestones.append(
        (
            1,
            "Day after",
            [
                "Count remaining stock by title.",
                "Reconcile sales, cash, and card receipts.",
                "Deposit cash and record the deposit.",
                "Send the venue a thank-you note.",
            ],
        )
    )
    milestones.append(
        (
            event.follow_up.review_days,
            f"{event.follow_up.review_days} days after",
            [
                "Enter sales and expenses in bookkeeping.",
                "Restock low titles and update the reserve count.",
                "Compare actual sales with this projection.",
                "Write down one change for the next event.",
            ],
        )
    )
    final_days = max(14, event.follow_up.review_days + 7)
    final_label = (
        "Two-week follow-up" if final_days == 14 else f"{final_days} days after"
    )
    milestones.append(
        (
            final_days,
            final_label,
            [
                "Ask the venue for a testimonial or a future booking.",
                "Post a short recap with permission.",
                "Archive this plan with the final sales numbers.",
            ],
        )
    )
    return [
        {"date": _add_days(event.date, offset), "label": label, "tasks": tasks}
        for offset, label, tasks in milestones
    ]


def _packing(event: Event, stock_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    books = [
        f"{row['copies_to_bring']} copies of {row['title']} ({format_money(row['price'], event.budget.currency)})"
        for row in stock_rows
        if row["copies_to_bring"] > 0
    ]
    if not books:
        books = ["No copies planned; revisit expected sales before packing."]
    else:
        books.append("Bags for buyers")

    categories: list[dict[str, Any]] = [{"category": "Books", "items": books}]
    if event.kind in {"signing", "hybrid"}:
        categories.append(
            {
                "category": "Signing desk",
                "items": [
                    "Card reader and backup payment method",
                    "Receipt book and sales log",
                    f"Cash float of {format_money(event.cash_float, event.budget.currency)} in small bills",
                    "At least three black fine-tip signing pens",
                    "'Signed copy' stickers and bookmarks",
                    "Price list and any sales-tax or consignment form",
                ],
            }
        )
    display_items = [
        "Tablecloth",
        "Book stands or easels",
        "Banner and price signs",
        "Signup sheet or QR code",
        "Promo cards and business cards",
    ]
    if not event.venue.provides_table:
        display_items.insert(0, "Six-foot folding table")
    if not event.venue.provides_chairs:
        display_items.insert(1, "Two folding chairs")
    categories.append({"category": "Display", "items": display_items})

    if event.kind in {"reading", "hybrid"}:
        reading_items = [
            "Reading copy with sticky notes",
            "Timer or phone timer",
            "Water bottle",
        ]
        if event.venue.provides_microphone:
            reading_items.append("Backup microphone cable or batteries")
        else:
            reading_items.append("Portable microphone or speaker")
        categories.append({"category": "Reading", "items": reading_items})

    travel_items = [
        "Printed directions or an offline map",
        "Venue contact details and day-of phone number",
        "Parking payment and toll money",
        "Phone charger and backup battery",
        "Snack and water",
        "Hand sanitizer and tissues",
        "Tape, scissors, and spare pens",
        "Weather layer",
    ]
    if event.budget.giveaways > 0:
        travel_items.append("Giveaway items and drawing slips")
    categories.append({"category": "Travel and personal", "items": travel_items})
    return categories


def _follow_up(event: Event) -> list[dict[str, Any]]:
    final_days = max(14, event.follow_up.review_days + 7)
    final_label = (
        "Two-week follow-up" if final_days == 14 else f"{final_days} days after"
    )
    milestones = [
        {
            "date": _add_days(event.date, 1),
            "label": "Next day",
            "tasks": [
                "Count remaining stock and reconcile sales.",
                "Deposit cash and record card receipts.",
                "Send the venue a thank-you note.",
                "Flag any damaged or missing stock.",
            ],
        },
        {
            "date": _add_days(event.date, event.follow_up.thank_you_days),
            "label": f"{event.follow_up.thank_you_days} days after",
            "tasks": [
                "Send thank-you notes to attendees who opted in.",
                "Fulfill any special orders or holds.",
                "Post a recap or photos only with permission.",
                "Save receipts and attendee signup data securely.",
            ],
        },
        {
            "date": _add_days(event.date, event.follow_up.review_days),
            "label": f"{event.follow_up.review_days} days after",
            "tasks": [
                "Enter income and expenses in bookkeeping.",
                "Reorder low-stock titles.",
                "Update the event page with a short recap.",
                "Compare actual results with the plan.",
            ],
        },
        {
            "date": _add_days(event.date, final_days),
            "label": final_label,
            "tasks": [
                "Ask the venue for a testimonial or referral.",
                "Follow up with any unanswered leads.",
                "Archive the final plan and sales numbers.",
            ],
        },
    ]
    if event.follow_up.custom_tasks:
        milestones.append(
            {
                "date": _add_days(event.date, event.follow_up.review_days),
                "label": "Custom follow-ups",
                "tasks": list(event.follow_up.custom_tasks),
            }
        )
    return milestones


def _risk_notes(
    event: Event,
    budget: dict[str, Any],
    stock_rows: list[dict[str, Any]],
    travel: dict[str, Any],
) -> list[str]:
    notes: list[str] = []
    if budget["projected_units_sold"] == 0:
        notes.append(
            "Projected sales are zero; add expected_sales or raise the attendance assumption."
        )
    elif budget["projected_net"] < 0:
        notes.append(
            "Projected net is negative after book costs and event costs; lower expenses or add expected sales."
        )
    if not event.promotion.channels:
        notes.append(
            "No promotion channels are listed; add at least two before announcing the event."
        )
    if event.kind in {"reading", "hybrid"} and not event.venue.provides_microphone:
        notes.append(
            "The venue does not provide a microphone; bring a portable speaker or confirm the room acoustics."
        )
    if event.travel.drive_minutes >= 120:
        notes.append(
            "The drive is two hours or more each way; plan a rest break and a fatigue backup."
        )
    if event.travel.distance_miles > 0 and event.travel.fuel_cost == 0:
        notes.append(
            "Fuel cost is zero; add a realistic travel.fuel_cost so the budget is useful."
        )
    if event.cash_float < 40 and event.kind in {"signing", "hybrid"}:
        floor = format_money(Decimal(40), event.budget.currency)
        notes.append(f"The cash float is under {floor}; bring small bills for change.")
    if budget["fixed_event_costs"] == 0:
        notes.append(
            "No fixed event costs are entered; add printing, travel, or other costs for a realistic budget."
        )
    for row in stock_rows:
        if row["expected_capped"]:
            notes.append(
                f"{row['title']}: the planned pack count is below the sales estimate; "
                f"expected sales were capped at {row['copies_to_bring']}."
            )
    for row in stock_rows:
        if row["copies_to_bring"] == row["available"] and row["available"] > 0:
            notes.append(
                f"{row['title']} has no spare stock after reserve; a sell-out leaves no buffer."
            )
            break
    for note in travel["notes"]:
        if note not in notes:
            notes.append(note)
    return notes


def _assumptions(event: Event, totals: dict[str, Any]) -> list[str]:
    assumptions = [
        (
            f"Default attendance estimate: {_format_rate(event.sales.attendee_purchase_rate)} of "
            f"{event.venue.expected_attendance} attendees buy "
            f"{float(event.sales.average_books_per_buyer):g} "
            f"{'book' if event.sales.average_books_per_buyer == 1 else 'books'} each. "
            f"The plan target is {totals['target_units']} units after overrides and stock caps."
        ),
        "Copies to bring: expected sales plus a 25% buffer (minimum 3), capped at available stock after reserve.",
        "Break-even uses fixed event costs and the projected title mix; unsold stock is not counted as an event expense.",
        "Sales tax, shipping, consignment commission, and currency conversion are not modeled.",
        "Projections are estimates, not guarantees.",
    ]
    if totals["provided_title_count"]:
        assumptions.insert(
            1,
            (
                f"Expected sales for {totals['provided_title_count']} title(s) came from the config; "
                f"{totals['estimated_title_count']} title(s) used the evenly split fallback."
            ),
        )
    return assumptions


def build_plan(event: Event, promo_text: str | None = None) -> dict[str, Any]:
    """Return a rich plan with Decimal, date, and time values."""
    stock_rows, totals = _stock_rows(event)
    travel = _travel_plan(event)
    fixed_event_costs = event.budget.total + event.travel.total_cost
    projected_gross_profit = totals["projected_gross_profit"]
    projected_net = projected_gross_profit - fixed_event_costs
    average_margin = (
        projected_gross_profit / Decimal(totals["projected_units_sold"])
        if totals["projected_units_sold"]
        else None
    )
    if fixed_event_costs == 0:
        break_even_units = 0
    elif average_margin is not None and average_margin > 0:
        break_even_units = _ceil_units(fixed_event_costs / average_margin)
    else:
        break_even_units = None

    if break_even_units is None:
        break_even_revenue = None
    elif break_even_units == 0:
        break_even_revenue = Decimal(0)
    else:
        average_revenue = totals["projected_revenue"] / Decimal(
            totals["projected_units_sold"]
        )
        break_even_revenue = (average_revenue * Decimal(break_even_units)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

    budget = {
        "currency": event.budget.currency,
        "line_items": [
            {
                "label": "Printing and signage",
                "category": "Event",
                "amount": event.budget.printing,
            },
            {
                "label": "Refreshments",
                "category": "Event",
                "amount": event.budget.refreshments,
            },
            {
                "label": "Giveaways",
                "category": "Event",
                "amount": event.budget.giveaways,
            },
            {
                "label": "Table rental",
                "category": "Event",
                "amount": event.budget.table_rental,
            },
            {
                "label": "Other event costs",
                "category": "Event",
                "amount": event.budget.other,
            },
            {"label": "Fuel", "category": "Travel", "amount": event.travel.fuel_cost},
            {
                "label": "Parking",
                "category": "Travel",
                "amount": event.travel.parking_cost,
            },
            {"label": "Tolls", "category": "Travel", "amount": event.travel.tolls},
        ],
        "event_subtotal": event.budget.total,
        "travel_subtotal": event.travel.total_cost,
        "fixed_event_costs": fixed_event_costs,
        "stock_cost": totals["stock_cost"],
        "retail_value": totals["retail_value"],
        "cash_float": event.cash_float,
        "total_cash_to_prepare": fixed_event_costs
        + totals["stock_cost"]
        + event.cash_float,
        "projected_revenue": totals["projected_revenue"],
        "projected_book_cost": totals["projected_book_cost"],
        "projected_gross_profit": projected_gross_profit,
        "projected_net": projected_net,
        "average_margin_per_unit": average_margin,
        "break_even_units": break_even_units,
        "break_even_revenue": break_even_revenue,
        "projected_units_sold": totals["projected_units_sold"],
    }
    risk_notes = _risk_notes(event, budget, stock_rows, travel)
    summary = {
        "currency": event.budget.currency,
        "expected_attendance": event.venue.expected_attendance,
        "copies_to_bring": totals["copies_to_bring"],
        "projected_units_sold": totals["projected_units_sold"],
        "projected_revenue": totals["projected_revenue"],
        "fixed_event_costs": fixed_event_costs,
        "projected_net": projected_net,
        "break_even_units": break_even_units,
        "break_even_revenue": break_even_revenue,
        "cash_to_prepare": budget["total_cash_to_prepare"],
        "risk_count": len(risk_notes),
    }
    return {
        "schema_version": 1,
        "event": {
            "title": event.title,
            "kind": event.kind,
            "kind_label": KIND_LABELS[event.kind],
            "date": event.date,
            "start_time": event.start_time,
            "end_time": event.end_time,
            "duration_minutes": event.duration_minutes,
            "venue": {
                "name": event.venue.name,
                "address": event.venue.address,
                "contact": event.venue.contact,
                "contact_email": event.venue.contact_email,
                "expected_attendance": event.venue.expected_attendance,
                "setup_minutes": event.venue.setup_minutes,
                "teardown_minutes": event.venue.teardown_minutes,
                "provides_table": event.venue.provides_table,
                "provides_chairs": event.venue.provides_chairs,
                "provides_microphone": event.venue.provides_microphone,
                "notes": event.venue.notes,
            },
            "cash_float": event.cash_float,
            "sales_assumptions": {
                "attendee_purchase_rate": float(event.sales.attendee_purchase_rate),
                "average_books_per_buyer": float(event.sales.average_books_per_buyer),
            },
        },
        "summary": summary,
        "stock": stock_rows,
        "budget": budget,
        "travel_plan": travel,
        "venue_checklist": _venue_checklist(event, travel),
        "timeline": _timeline(event, travel, totals),
        "packing": _packing(event, stock_rows),
        "promotion": {
            "audience": event.promotion.audience,
            "tone": event.promotion.tone,
            "channels": list(event.promotion.channels),
            "key_points": list(event.promotion.key_points),
            "links": list(event.promotion.links),
            "hashtags": list(event.promotion.hashtags),
            "draft": promo_text,
        },
        "follow_up": _follow_up(event),
        "assumptions": _assumptions(event, totals),
        "risk_notes": risk_notes,
    }


def to_jsonable(value: Any) -> Any:
    """Convert plan values into JSON-safe primitives."""
    if isinstance(value, Decimal):
        return money_number(value)
    if isinstance(value, datetime):
        return value.isoformat(timespec="minutes")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, time):
        return value.strftime("%H:%M")
    if isinstance(value, dict):
        return {str(key): to_jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_jsonable(item) for item in value]
    return value
