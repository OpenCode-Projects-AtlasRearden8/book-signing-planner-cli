# Status

Last verified: 2026-11-27

## What is built

A local-first Python CLI for planning book signings, readings, and combined events. One JSON event file becomes a Markdown checklist or JSON plan covering:

- Per-title stock, expected sales, copies to bring, and revenue/margin.
- Fixed costs, stock investment, cash float, projected net, and break-even copies.
- Break-even revenue at the projected title mix.
- Travel time, departure/arrival estimates, and fuel/parking/toll costs.
- Venue questions, load-in/load-out times, and day-of tasks.
- Countdown timeline, packing list, promotion checklist, and follow-up tasks.
- Optional promo copy from a local OpenAI-compatible endpoint, defaulting to Ollama.

The package has no runtime Python dependencies. Tests are offline.

## Review changes

The review fixed and tightened several gaps:

- Estimated sales now redistribute around stock caps instead of leaving unused target units stranded on a low-stock title.
- `break_even_revenue` is calculated from the projected title mix instead of being set to fixed costs.
- Long follow-up windows now use an accurate final label instead of always saying "Two-week follow-up."
- Negative money is formatted with the minus sign before the currency, such as `-$12.50`.
- Schema versions must be the integer `1`; fractional values are rejected.
- Times must use `HH:MM`; non-zero seconds and timezone suffixes are rejected.
- Promo endpoints must be `http` or `https`, credentials in the URL are rejected, invalid ports are rejected, and redirects are refused so bearer tokens are not forwarded.
- Promo model names, API keys, and timeouts are validated and normalized.
- The Markdown stock table now shows whether each estimate is from the config or the fallback.
- The source distribution now includes tests, `conftest.py`, examples, `STATUS.md`, and `idea.md`.
- The README was expanded with quick start, project layout, example output, exit codes, troubleshooting, security details, and development instructions.

## Run it

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"

book-signing-planner validate examples/event.json
book-signing-planner plan examples/event.json
book-signing-planner plan examples/event.json --format json
book-signing-planner plan examples/event.json --out signing-plan.md
```

Run directly from the project root without installing:

```bash
python -m book_signing_planner validate examples/event.json
python -m book_signing_planner plan examples/event.json --out signing-plan.md
```

Optional local promo draft:

```bash
ollama serve
```

In another terminal:

```bash
ollama pull llama3.2
book-signing-planner plan examples/event.json --promo
```

Use any OpenAI-compatible endpoint with `--endpoint`, `--model`, and the environment variable named by `--api-key-env` (default: `BOOK_SIGNING_LLM_API_KEY`). The default endpoint is `http://localhost:11434/v1`, the default model is `llama3.2`, and no API key is required for the default local Ollama setup.

## Verification

- `python3 -m pytest`: 67 passed.
- `ruff check .`: all checks passed.
- `ruff format --check .`: 18 files already formatted.
- `python3 -m build`: built `book_signing_planner-1.0.0.tar.gz` and `book_signing_planner-1.0.0-py3-none-any.whl`.
- Wheel install in a clean virtual environment: console script, `python -m book_signing_planner`, validate, and JSON output all worked.
- Source distribution install with `--no-build-isolation`: console script and validate worked.
- Source distribution contains `tests/conftest.py`, `examples/event.json`, `STATUS.md`, `idea.md`, `LICENSE`, `README.md`, and `MANIFEST.in`.
- `book-signing-planner validate examples/event.json`: 2 titles, 25 copies to bring, 19 projected sales, 1 warning.
- Markdown output includes the stock basis column and break-even revenue of `$141.77`.
- JSON output includes `summary.break_even_revenue` and `budget.break_even_revenue` as `141.77`.
- A promo request against a misconfigured local endpoint exited with code 2, printed a clear error, and wrote no partial plan.
- The example event is fictional and uses reserved `.example` email data.
- No telemetry or network calls occur unless `--promo` is used.
- No API keys or real personal data are stored in the repository.
- No `.github/workflows` files are present.
- No git remote is configured; nothing was pushed or published.

## Known gaps

- Promo generation is tested with a fake transport, not against a live Ollama model in this environment.
- Promo auth supports bearer tokens only; endpoints that require a custom auth header are not supported.
- Promo requests are single attempts with a timeout; there is no retry or backoff policy.
- Times are treated as local wall-clock times; time zones are not modeled.
- Travel cost is user-entered; there is no route, mileage, or fuel-price lookup.
- Sales tax, shipping, consignment commission, payment-processing fees, and currency conversion are not modeled.
- The JSON output is a stable internal format, not a formally versioned external schema.
- There is no PDF export, calendar sync, email sending, or venue booking integration.
- Past event dates are accepted so the tool can be used for review and follow-up.
- The CLI and tests were verified on Linux only.
- Cash to prepare includes the cost basis of packed stock even if the copies are already owned; treat that portion as capital tied up, not a new purchase.
- If the sales target exceeds total available stock, the plan brings all available stock and flags tight stock rather than inventing inventory.
