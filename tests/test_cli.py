from __future__ import annotations

import io
import json
from pathlib import Path

import pytest

from book_signing_planner import cli
from book_signing_planner.promo import PromoError

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "event.json"


def test_plan_writes_markdown_to_stdout(capsys) -> None:
    code = cli.main(["plan", str(EXAMPLE)])
    captured = capsys.readouterr()
    assert code == 0
    assert "# Book event plan: Cedar Creek AI Night" in captured.out
    assert captured.err == ""


def test_plan_writes_json_file(capsys, tmp_path: Path) -> None:
    output = tmp_path / "nested" / "plan.json"
    code = cli.main(["plan", str(EXAMPLE), "--format", "json", "--out", str(output)])
    captured = capsys.readouterr()
    assert code == 0
    assert captured.out == ""
    assert f"Wrote {output}" in captured.err
    payload = json.loads(output.read_text(encoding="utf-8"))
    assert payload["summary"]["copies_to_bring"] == 25


def test_validate_prints_summary(capsys) -> None:
    code = cli.main(["validate", str(EXAMPLE)])
    captured = capsys.readouterr()
    assert code == 0
    assert "OK: Cedar Creek AI Night" in captured.out
    assert "25 copies to bring" in captured.out
    assert "Warnings: 1" in captured.out


def test_plan_reads_stdin(capsys, monkeypatch) -> None:
    monkeypatch.setattr("sys.stdin", io.StringIO(EXAMPLE.read_text(encoding="utf-8")))
    code = cli.main(["plan", "-", "--format", "json"])
    captured = capsys.readouterr()
    assert code == 0
    assert json.loads(captured.out)["event"]["title"] == "Cedar Creek AI Night"


def test_invalid_json_returns_clean_error(capsys, tmp_path: Path) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    code = cli.main(["plan", str(bad)])
    captured = capsys.readouterr()
    assert code == 2
    assert "invalid JSON" in captured.err
    assert "Traceback" not in captured.err


def test_invalid_config_returns_clean_error(capsys, tmp_path: Path) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"event": {"title": "Only a title"}}), encoding="utf-8")
    code = cli.main(["plan", str(bad)])
    captured = capsys.readouterr()
    assert code == 2
    assert "required" in captured.err
    assert "Traceback" not in captured.err


def test_promo_success_is_included(capsys, monkeypatch) -> None:
    captured_kwargs = {}

    def fake_promo(event, **kwargs):
        captured_kwargs.update(kwargs)
        return "## Generated draft\n\nCome to the library."

    monkeypatch.setattr(cli, "generate_promo", fake_promo)
    monkeypatch.setenv("BOOK_SIGNING_LLM_API_KEY", "test-key")
    code = cli.main(["plan", str(EXAMPLE), "--promo"])
    captured = capsys.readouterr()
    assert code == 0
    assert "## Generated draft" in captured.out
    assert captured_kwargs["api_key"] == "test-key"
    assert captured_kwargs["endpoint"] == "http://localhost:11434/v1"
    assert captured_kwargs["model"] == "llama3.2"


def test_promo_failure_returns_two_and_no_plan(capsys, monkeypatch) -> None:
    def fake_promo(event, **kwargs):
        raise PromoError("could not reach promo endpoint: refused")

    monkeypatch.setattr(cli, "generate_promo", fake_promo)
    code = cli.main(["plan", str(EXAMPLE), "--promo"])
    captured = capsys.readouterr()
    assert code == 2
    assert "could not reach promo endpoint" in captured.err
    assert "# Book event plan" not in captured.out


def test_version_exits_zero(capsys) -> None:
    with pytest.raises(SystemExit) as exc:
        cli.main(["--version"])
    assert exc.value.code == 0
    assert "book-signing-planner" in capsys.readouterr().out


def test_plan_writes_to_stdout_with_dash(capsys) -> None:
    code = cli.main(["plan", str(EXAMPLE), "--format", "json", "--out", "-"])
    captured = capsys.readouterr()
    assert code == 0
    assert json.loads(captured.out)["event"]["title"] == "Cedar Creek AI Night"


def test_missing_config_returns_clean_error(capsys, tmp_path: Path) -> None:
    missing = tmp_path / "missing.json"
    code = cli.main(["plan", str(missing)])
    captured = capsys.readouterr()
    assert code == 2
    assert "could not read" in captured.err
    assert "Traceback" not in captured.err
