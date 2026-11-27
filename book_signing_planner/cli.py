"""Command-line interface for the book event planner."""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Sequence
from pathlib import Path

from . import __version__
from .models import ConfigError, Event, event_from_document
from .planner import build_plan
from .promo import (
    DEFAULT_ENDPOINT,
    DEFAULT_MODEL,
    DEFAULT_TIMEOUT,
    PromoError,
    generate_promo,
)
from .render import render_json, render_markdown


def _load_event(config_path: str) -> Event:
    label = "stdin" if config_path == "-" else config_path
    try:
        if config_path == "-":
            raw = sys.stdin.read()
        else:
            raw = Path(config_path).read_text(encoding="utf-8")
    except OSError as exc:
        raise ConfigError(f"could not read {label}: {exc}") from exc
    try:
        document = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ConfigError(
            f"invalid JSON in {label}: line {exc.lineno}, column {exc.colno}"
        ) from exc
    return event_from_document(document)


def _write_output(text: str, output_path: str | None) -> None:
    if output_path is None or output_path == "-":
        sys.stdout.write(text)
        return
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    print(f"Wrote {path}", file=sys.stderr)


def _validate(args: argparse.Namespace) -> int:
    event = _load_event(args.config)
    plan = build_plan(event)
    summary = plan["summary"]
    print(f"OK: {event.title}")
    print(f"Date: {plan['event']['kind_label']} on {plan['event']['date'].isoformat()}")
    print(f"Venue: {event.venue.name}, {event.venue.address}")
    print(
        f"Books: {len(event.books)} title(s), {summary['copies_to_bring']} copies to bring, "
        f"{summary['projected_units_sold']} projected sales"
    )
    if plan["risk_notes"]:
        print(f"Warnings: {len(plan['risk_notes'])}")
        for note in plan["risk_notes"]:
            print(f"- {note}")
    return 0


def _plan(args: argparse.Namespace) -> int:
    event = _load_event(args.config)
    promo_text = None
    if args.promo:
        endpoint = args.endpoint or os.environ.get(
            "BOOK_SIGNING_LLM_URL", DEFAULT_ENDPOINT
        )
        model = args.model or os.environ.get("BOOK_SIGNING_LLM_MODEL", DEFAULT_MODEL)
        api_key = os.environ.get(args.api_key_env) if args.api_key_env else None
        promo_text = generate_promo(
            event,
            endpoint=endpoint,
            model=model,
            api_key=api_key or None,
            timeout=args.timeout,
        )
    plan = build_plan(event, promo_text=promo_text)
    text = render_json(plan) if args.format == "json" else render_markdown(plan)
    _write_output(text, args.out)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="book-signing-planner",
        description="Plan a book signing or reading: stock, budget, timeline, travel, packing, and follow-up.",
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    plan_parser = subparsers.add_parser(
        "plan", help="build a Markdown or JSON event plan"
    )
    plan_parser.add_argument(
        "config", help="path to the event JSON file, or - for stdin"
    )
    plan_parser.add_argument(
        "--format",
        choices=("markdown", "json"),
        default="markdown",
        help="output format (default: markdown)",
    )
    plan_parser.add_argument(
        "--out", help="write to this path instead of stdout; use - for stdout"
    )
    plan_parser.add_argument(
        "--promo",
        action="store_true",
        help="draft promo copy with an OpenAI-compatible endpoint",
    )
    plan_parser.add_argument(
        "--endpoint",
        help=f"OpenAI-compatible base URL (default: env BOOK_SIGNING_LLM_URL or {DEFAULT_ENDPOINT})",
    )
    plan_parser.add_argument(
        "--model",
        help=f"model name (default: env BOOK_SIGNING_LLM_MODEL or {DEFAULT_MODEL})",
    )
    plan_parser.add_argument(
        "--api-key-env",
        default="BOOK_SIGNING_LLM_API_KEY",
        help="environment variable holding an optional API key (default: BOOK_SIGNING_LLM_API_KEY)",
    )
    plan_parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT,
        help=f"promo request timeout in seconds (default: {DEFAULT_TIMEOUT:g})",
    )
    plan_parser.set_defaults(func=_plan)

    validate_parser = subparsers.add_parser(
        "validate", help="validate an event JSON file"
    )
    validate_parser.add_argument(
        "config", help="path to the event JSON file, or - for stdin"
    )
    validate_parser.set_defaults(func=_validate)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (ConfigError, PromoError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
