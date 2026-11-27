from __future__ import annotations

import json
import urllib.error

import pytest

from book_signing_planner.models import Event
from book_signing_planner.promo import (
    PromoError,
    _NoRedirect,
    build_prompt,
    generate_promo,
)


class FakeResponse:
    def __init__(self, body: bytes) -> None:
        self.body = body
        self.closed = False

    def read(self) -> bytes:
        return self.body

    def close(self) -> None:
        self.closed = True


def test_build_prompt_contains_event_facts(event: Event) -> None:
    prompt = build_prompt(event)
    assert "Cedar Creek AI Night" in prompt
    assert "March 13, 2027" in prompt
    assert "6:30 PM to 8:00 PM" in prompt
    assert "The Massive AI Manual" in prompt
    assert "Do not invent prices" in prompt


def test_generate_promo_posts_openai_compatible_payload(event: Event) -> None:
    captured = {}

    def opener(request, timeout):
        captured["url"] = request.full_url
        captured["timeout"] = timeout
        captured["body"] = json.loads(request.data.decode("utf-8"))
        captured["auth"] = request.get_header("Authorization")
        return FakeResponse(
            json.dumps({"choices": [{"message": {"content": "## Draft copy"}}]}).encode(
                "utf-8"
            )
        )

    text = generate_promo(
        event,
        endpoint="http://localhost:11434/v1",
        model="llama3.2",
        timeout=12,
        opener=opener,
    )
    assert text == "## Draft copy"
    assert captured["url"] == "http://localhost:11434/v1/chat/completions"
    assert captured["timeout"] == 12
    assert captured["body"]["model"] == "llama3.2"
    assert captured["body"]["stream"] is False
    assert "Cedar Creek AI Night" in captured["body"]["messages"][1]["content"]
    assert captured["auth"] is None


def test_generate_promo_uses_api_key_and_full_endpoint(event: Event) -> None:
    captured = {}

    def opener(request, timeout):
        captured["url"] = request.full_url
        captured["auth"] = request.get_header("Authorization")
        return FakeResponse(
            json.dumps({"choices": [{"message": {"content": "Copy"}}]}).encode()
        )

    text = generate_promo(
        event,
        endpoint="https://llm.example/v1/chat/completions",
        api_key="test-bearer-token",
        opener=opener,
    )
    assert text == "Copy"
    assert captured["url"] == "https://llm.example/v1/chat/completions"
    assert captured["auth"] == "Bearer test-bearer-token"


def test_generate_promo_preserves_endpoint_query(event: Event) -> None:
    captured = {}

    def opener(request, timeout):
        captured["url"] = request.full_url
        return FakeResponse(
            json.dumps({"choices": [{"message": {"content": "Copy"}}]}).encode()
        )

    generate_promo(
        event,
        endpoint="https://llm.example/v1?tenant=alpha",
        opener=opener,
    )
    assert captured["url"] == "https://llm.example/v1/chat/completions?tenant=alpha"


def test_generate_promo_accepts_content_parts(event: Event) -> None:
    def opener(request, timeout):
        return FakeResponse(
            json.dumps(
                {
                    "choices": [
                        {
                            "message": {
                                "content": [
                                    {"text": "Part one. "},
                                    {"text": "Part two."},
                                ]
                            }
                        }
                    ]
                }
            ).encode()
        )

    assert generate_promo(event, opener=opener) == "Part one. Part two."


def test_generate_promo_rejects_bad_response(event: Event) -> None:
    def opener(request, timeout):
        return FakeResponse(b'{"choices": []}')

    with pytest.raises(PromoError, match="unexpected response shape"):
        generate_promo(event, opener=opener)


def test_generate_promo_rejects_empty_copy(event: Event) -> None:
    def opener(request, timeout):
        return FakeResponse(
            json.dumps({"choices": [{"message": {"content": "   "}}]}).encode()
        )

    with pytest.raises(PromoError, match="empty copy"):
        generate_promo(event, opener=opener)


def test_generate_promo_rejects_invalid_json(event: Event) -> None:
    def opener(request, timeout):
        return FakeResponse(b"not-json")

    with pytest.raises(PromoError, match="invalid JSON"):
        generate_promo(event, opener=opener)


def test_generate_promo_reports_http_error(event: Event) -> None:
    def opener(request, timeout):
        raise urllib.error.HTTPError("http://localhost", 503, "unavailable", None, None)

    with pytest.raises(PromoError, match="HTTP 503"):
        generate_promo(event, opener=opener)


def test_generate_promo_reports_connection_error(event: Event) -> None:
    def opener(request, timeout):
        raise urllib.error.URLError("connection refused")

    with pytest.raises(PromoError, match="could not reach promo endpoint"):
        generate_promo(event, opener=opener)


def test_generate_promo_rejects_bad_timeout(event: Event) -> None:
    with pytest.raises(PromoError, match="timeout"):
        generate_promo(event, timeout=0)


def test_generate_promo_rejects_non_http_endpoint(event: Event) -> None:
    with pytest.raises(PromoError, match="http or https"):
        generate_promo(event, endpoint="file:///tmp/plan.json")


def test_generate_promo_rejects_invalid_endpoint_port(event: Event) -> None:
    with pytest.raises(PromoError, match="invalid"):
        generate_promo(event, endpoint="http://localhost:not-a-port/v1")


def test_generate_promo_rejects_zero_endpoint_port(event: Event) -> None:
    with pytest.raises(PromoError, match="port"):
        generate_promo(event, endpoint="http://localhost:0/v1")


def test_generate_promo_rejects_endpoint_credentials(event: Event) -> None:
    with pytest.raises(PromoError, match="credentials"):
        generate_promo(event, endpoint="https://user:secret@example.com/v1")


def test_generate_promo_rejects_empty_model(event: Event) -> None:
    with pytest.raises(PromoError, match="model is empty"):
        generate_promo(event, model="   ")


def test_generate_promo_rejects_non_finite_timeout(event: Event) -> None:
    with pytest.raises(PromoError, match="finite"):
        generate_promo(event, timeout=float("nan"))


def test_generate_promo_strips_api_key(event: Event) -> None:
    captured = {}

    def opener(request, timeout):
        captured["auth"] = request.get_header("Authorization")
        return FakeResponse(
            json.dumps({"choices": [{"message": {"content": "Copy"}}]}).encode()
        )

    generate_promo(event, api_key="  test-token  ", opener=opener)
    assert captured["auth"] == "Bearer test-token"


def test_generate_promo_reports_read_error(event: Event) -> None:
    class BrokenResponse(FakeResponse):
        def read(self) -> bytes:
            raise OSError("socket closed")

    def opener(request, timeout):
        return BrokenResponse(b"")

    with pytest.raises(PromoError, match="promo request failed"):
        generate_promo(event, opener=opener)


def test_redirect_handler_refuses_redirects() -> None:
    with pytest.raises(PromoError, match="redirected"):
        _NoRedirect().redirect_request(
            None, None, 302, "Found", {}, "https://elsewhere.example/"
        )
