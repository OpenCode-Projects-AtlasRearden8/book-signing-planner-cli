"""Optional OpenAI-compatible promo copy generation."""

from __future__ import annotations

import json
import math
import urllib.error
import urllib.request
from collections.abc import Callable
from typing import Any, NoReturn
from urllib.parse import urlsplit, urlunsplit
from urllib.request import Request

from .formatting import format_date_long, format_time_12
from .models import Event

DEFAULT_ENDPOINT = "http://localhost:11434/v1"
DEFAULT_MODEL = "llama3.2"
DEFAULT_TIMEOUT = 60.0


class PromoError(RuntimeError):
    """Raised when promo copy cannot be generated."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(
        self,
        req: Request,
        fp: Any,
        code: int,
        msg: str,
        headers: Any,
        newurl: str,
    ) -> NoReturn:
        raise PromoError(
            f"promo endpoint redirected to {newurl}; use the final endpoint URL"
        )


def _endpoint_url(endpoint: str) -> str:
    base = endpoint.strip()
    if not base:
        raise PromoError("promo endpoint is empty")
    if any(char.isspace() for char in base):
        raise PromoError("promo endpoint must not contain whitespace")
    try:
        parsed = urlsplit(base)
        port = parsed.port
    except ValueError as exc:
        raise PromoError(f"promo endpoint is invalid: {exc}") from None
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise PromoError("promo endpoint must be an http or https URL")
    if port is not None and port < 1:
        raise PromoError("promo endpoint port must be between 1 and 65535")
    if parsed.username or parsed.password:
        raise PromoError(
            "promo endpoint must not include credentials; use --api-key-env instead"
        )
    path = parsed.path.rstrip("/")
    if not path.endswith("/chat/completions"):
        path = f"{path}/chat/completions"
    return urlunsplit(
        (parsed.scheme, parsed.netloc, path, parsed.query, parsed.fragment)
    )


def _open(request: Request, timeout: float) -> Any:
    opener = urllib.request.build_opener(_NoRedirect)
    return opener.open(request, timeout=timeout)


def build_prompt(event: Event) -> str:
    books = "\n".join(
        f"- {book.title} at {event.budget.currency} {book.price:.2f}"
        for book in event.books
    )
    channels = ", ".join(event.promotion.channels) or "the author's usual channels"
    points = (
        "\n".join(f"- {point}" for point in event.promotion.key_points)
        or "- None supplied"
    )
    links = (
        "\n".join(f"- {link}" for link in event.promotion.links) or "- None supplied"
    )
    hashtags = " ".join(event.promotion.hashtags) or "None supplied"
    contact = event.venue.contact or "venue staff"
    return f"""Create promotional copy for this in-person author event.

Event title: {event.title}
Event type: {event.kind}
Date: {format_date_long(event.date)}
Time: {format_time_12(event.start_time)} to {format_time_12(event.end_time)}
Venue: {event.venue.name}
Address: {event.venue.address}
Venue contact for questions: {contact}
Books:
{books}
Audience: {event.promotion.audience or "local readers and beginners"}
Tone: {event.promotion.tone or "warm, clear, and plain-spoken"}
Channels: {channels}
Key points:
{points}
Links:
{links}
Hashtags: {hashtags}

Requirements:
- Write a 120-180 word announcement with a short headline.
- Write three short social posts, each under 280 characters.
- Write one 40-60 word reminder for the day before the event.
- Use Markdown headings and bullets.
- Include the exact date, time, and venue.
- Use only the facts above. Do not invent prices, attendance, endorsements, or ticket links.
- Do not use hype, pressure tactics, or condescending language.
- Do not mention that the copy was written by AI.
"""


def _content_from_response(payload: Any) -> str:
    try:
        choice = payload["choices"][0]
        content = choice["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise PromoError(
            "promo endpoint returned an unexpected response shape"
        ) from exc
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict) and isinstance(item.get("text"), str):
                parts.append(item["text"])
        content = "".join(parts)
    if not isinstance(content, str) or not content.strip():
        raise PromoError("promo endpoint returned empty copy")
    return content.strip()


def generate_promo(
    event: Event,
    *,
    endpoint: str = DEFAULT_ENDPOINT,
    model: str = DEFAULT_MODEL,
    api_key: str | None = None,
    timeout: float = DEFAULT_TIMEOUT,
    opener: Callable[..., Any] | None = None,
) -> str:
    """Draft promo copy with an OpenAI-compatible chat-completions endpoint."""
    if not math.isfinite(timeout) or timeout <= 0:
        raise PromoError("promo timeout must be a finite number greater than zero")
    model = model.strip()
    if not model:
        raise PromoError("promo model is empty")
    api_key = api_key.strip() if api_key else None
    request_body = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You write accurate, warm promotional copy for local author events. "
                    "You use plain English, respect the reader, and never invent facts."
                ),
            },
            {"role": "user", "content": build_prompt(event)},
        ],
        "temperature": 0.6,
        "max_tokens": 900,
        "stream": False,
    }
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "book-signing-planner/1.0",
    }
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    request = Request(
        _endpoint_url(endpoint),
        data=json.dumps(request_body).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    call = opener or _open
    try:
        response = call(request, timeout=timeout)
        try:
            raw = response.read()
        finally:
            close = getattr(response, "close", None)
            if callable(close):
                close()
    except PromoError:
        raise
    except urllib.error.HTTPError as exc:
        raise PromoError(f"promo endpoint returned HTTP {exc.code}") from None
    except urllib.error.URLError as exc:
        reason = getattr(exc, "reason", "connection failed")
        raise PromoError(f"could not reach promo endpoint: {reason}") from None
    except TimeoutError:
        raise PromoError("promo request timed out") from None
    except OSError as exc:
        raise PromoError(f"promo request failed: {exc}") from None

    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise PromoError("promo endpoint returned invalid JSON") from exc
    return _content_from_response(payload)
