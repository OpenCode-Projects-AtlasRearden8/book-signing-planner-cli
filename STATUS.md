# Status

Last verified: 2026-11-27

## What is built

A local-first Python CLI for planning book signings, readings, and combined events. One JSON event file becomes a Markdown checklist or JSON plan covering:

- Per-title stock, expected sales, copies to bring, and revenue/margin.
- Fixed costs, stock investment, cash float, projected net, and break-even copies.
- Travel time, departure/arrival estimates, and fuel/parking/toll costs.
- Venue questions, load-in/load-out times, and day-of tasks.
- Countdown timeline, packing list, promotion checklist, and follow-up tasks.
- Optional promo copy from a local OpenAI-compatible endpoint, defaulting to Ollama.

The package has no runtime Python dependencies. Tests are offline.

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
ollama pull llama3.2
book-signing-planner plan examples/event.json --promo
```

Use any OpenAI-compatible endpoint with `--endpoint`, `--model`, and `BOOK_SIGNING_API_KEY`. The default endpoint is `http://localhost:11434/v1`, the default model is `llama3.2`, and no API key is required for the default local Ollama setup.

## Verification

- `python3 -m pytest`: 42 passed.
- `ruff check .`: all checks passed.
- `ruff format --check .`: 17 files already formatted.
- `python3 -m build --wheel --no-isolation`: wheel built successfully.
- Editable install and console script were verified in a temporary virtual environment.
- `book-signing-planner validate examples/event.json`: 2 titles, 25 copies to bring, 19 projected sales, 1 warning.
- Markdown and JSON output were generated from the example and checked.
- The example event is fictional and uses reserved `.example` email data.
- No telemetry or network calls occur unless `--promo` is used.
- No API keys or real personal data are stored in the repository.

## Known gaps

- Promo generation is tested with a fake transport, not against a live Ollama model in this environment.
- Times are treated as local wall-clock times; time zones are not modeled.
- Travel cost is user-entered; there is no route, mileage, or fuel-price lookup.
- Sales tax, shipping, consignment commission, and payment-processing fees are not modeled.
- The JSON output is a stable internal format, not a formally versioned external schema.
- There is no PDF export, calendar sync, email sending, or venue booking integration.
- Past event dates are accepted so the tool can be used for review and follow-up.
- The CLI and tests were verified on Linux only.
