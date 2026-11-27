# Book Signing Planner

A local-first Python CLI that turns one small event file into a practical plan for a book signing, reading, or combined event. It produces a complete Markdown checklist or machine-readable JSON with stock estimates, a budget and break-even point, a countdown timeline, travel times, a packing list, venue questions, and follow-up tasks.

Built and maintained by **Asdale Dynamics, LLC**.

## Why this exists

Indie authors often plan signings across a venue email, a stock spreadsheet, a calendar reminder, and memory. That works until the day of the event, when the card reader is on the kitchen counter, the receipt book is missing, or nobody calculated how many copies to bring. This tool keeps the whole event in one editable JSON file and turns it into a plan you can print, share, or archive.

It is deliberately small:

- No account, database, or cloud service.
- No runtime Python dependencies.
- No API key needed for the default local Ollama promo draft.
- All money is calculated with exact decimal arithmetic.
- Tests run offline.

## Requirements

- Python 3.10 or newer.
- `pytest` only for running the test suite.
- Optional: [Ollama](https://ollama.com/) or any OpenAI-compatible chat-completions endpoint for promo copy.

## Installation

From this project folder:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
```

That installs the `book-signing-planner` command and the test dependency. You can also run the package directly from the project root without installing it:

```bash
python -m book_signing_planner --help
```

## Usage

Validate the example event:

```bash
book-signing-planner validate examples/event.json
```

Generate a Markdown plan in the terminal:

```bash
book-signing-planner plan examples/event.json
```

Write a Markdown plan to a file:

```bash
book-signing-planner plan examples/event.json --out signing-plan.md
```

Write a JSON plan for a spreadsheet, dashboard, or another script:

```bash
book-signing-planner plan examples/event.json --format json --out signing-plan.json
```

Run the tests offline:

```bash
python -m pytest
```

All of these commands also work without installing the console script:

```bash
python -m book_signing_planner validate examples/event.json
python -m book_signing_planner plan examples/event.json --out signing-plan.md
python -m book_signing_planner plan examples/event.json --format json --out signing-plan.json
python -m pytest
```

Use `-` as the config path to read JSON from standard input:

```bash
cat examples/event.json | book-signing-planner plan - --format json
```

## Optional promo copy with a local model

Promo drafting is off by default. Add `--promo` to call an OpenAI-compatible chat-completions endpoint. The default is a local Ollama server at `http://localhost:11434/v1` with the model `llama3.2`.

Start Ollama in another terminal, pull the model once, then run:

```bash
ollama serve
ollama pull llama3.2
book-signing-planner plan examples/event.json --promo --out signing-plan-with-promo.md
```

Choose a different endpoint or model:

```bash
BOOK_SIGNING_LLM_URL=http://localhost:11434/v1 \
BOOK_SIGNING_LLM_MODEL=llama3.2 \
book-signing-planner plan examples/event.json --promo --out signing-plan-with-promo.md
```

If the endpoint requires a bearer token, put it in an environment variable. The tool reads the variable but never writes the key to disk or into the plan:

```bash
read -r -s -p "API key: " BOOK_SIGNING_LLM_API_KEY
export BOOK_SIGNING_LLM_API_KEY
book-signing-planner plan examples/event.json --promo --out signing-plan-with-promo.md
```

To use a different environment variable name:

```bash
book-signing-planner plan examples/event.json --promo \
  --api-key-env MY_LLM_KEY \
  --endpoint https://llm.example/v1 \
  --model my-model \
  --out signing-plan-with-promo.md
```

The request is a standard OpenAI-compatible `POST /chat/completions` call with `stream: false`. If the endpoint is unreachable, the command exits with a clear error and does not write a partial plan.

## Event file

The input is a single JSON object with a `schema_version` of `1` and an `event` object. The complete example lives in [`examples/event.json`](examples/event.json). The example venue, email domain, and event are fictional.

```json
{
  "schema_version": 1,
  "event": {
    "title": "Cedar Creek AI Night",
    "kind": "hybrid",
    "date": "2027-03-13",
    "start_time": "18:30",
    "end_time": "20:00",
    "venue": {
      "name": "Cedar Creek Community Library",
      "address": "100 Library Lane, Cedar Creek, IN 46001",
      "expected_attendance": 35,
      "setup_minutes": 45,
      "provides_table": false,
      "provides_chairs": false,
      "provides_microphone": false
    },
    "travel": {
      "origin": "Home office",
      "distance_miles": 52,
      "drive_minutes": 65,
      "buffer_minutes": 20,
      "fuel_cost": 9.5
    },
    "books": [
      {
        "title": "The Massive AI Manual",
        "price": 24.99,
        "copies_owned": 60,
        "unit_cost": 6.4,
        "reserve": 8
      }
    ],
    "budget": {
      "currency": "USD",
      "printing": 18,
      "refreshments": 20,
      "giveaways": 25,
      "table_rental": 15,
      "other": 10
    }
  }
}
```

### Top-level fields

| Field | Required | Meaning |
| --- | --- | --- |
| `schema_version` | No | Must be `1` when present. Defaults to `1`. |
| `event` | Yes | The event object described below. |

### Event fields

| Field | Required | Meaning |
| --- | --- | --- |
| `title` | Yes | Event name used in the plan and promo prompt. |
| `kind` | Yes | `signing`, `reading`, or `hybrid`. |
| `date` | Yes | ISO date, such as `2027-03-13`. |
| `start_time` | Yes | 24-hour local time, such as `18:30`. |
| `end_time` | Yes | 24-hour local time later than `start_time`. |
| `venue` | Yes | Venue name, address, expected attendance, setup, and amenities. |
| `travel` | Yes | Origin, distance, drive time, buffer, and travel costs. |
| `books` | Yes | One or more book objects. Duplicate titles are rejected. |
| `budget` | No | Currency and event expense categories. Defaults to zero. |
| `sales` | No | Attendance purchase-rate assumptions. |
| `promotion` | No | Audience, tone, channels, key points, links, and hashtags. |
| `follow_up` | No | Thank-you and review timing plus custom follow-up tasks. |
| `cash_float` | No | Cash to bring for change. Defaults to `50`. |

### Venue fields

| Field | Required | Meaning |
| --- | --- | --- |
| `name` | Yes | Venue name. |
| `address` | Yes | Full address for the travel plan. |
| `expected_attendance` | Yes | Positive whole number used for sales estimates. |
| `contact` | No | Role or name of the venue contact. |
| `contact_email` | No | Venue email used in the checklist. |
| `setup_minutes` | No | Minutes before start time for setup. Defaults to `45`. |
| `teardown_minutes` | No | Minutes after end time for packing up. Defaults to `30`. |
| `provides_table` | No | If false, the packing list adds a folding table. |
| `provides_chairs` | No | If false, the packing list adds two chairs. |
| `provides_microphone` | No | Used for reading and hybrid events. |
| `notes` | No | Venue-specific note shown near the top of the plan. |

### Book fields

| Field | Required | Meaning |
| --- | --- | --- |
| `title` | Yes | Book title. |
| `price` | Yes | Selling price. Must be greater than zero. |
| `copies_owned` | Yes | Total copies on hand. |
| `unit_cost` | Yes | Your cost per copy. |
| `reserve` | No | Copies to keep home. Defaults to `0`. |
| `expected_sales` | No | Override the estimate for this title. |
| `copies_to_bring` | No | Override the calculated pack count. Cannot be less than expected sales. |

### Travel fields

| Field | Required | Meaning |
| --- | --- | --- |
| `origin` | Yes | Where the trip starts. |
| `distance_miles` | Yes | One-way distance in miles. |
| `drive_minutes` | Yes | One-way drive time in minutes. |
| `buffer_minutes` | No | Extra time before departure. Defaults to `20`. |
| `parking_cost` | No | Event parking cost. |
| `tolls` | No | Event toll cost. |
| `fuel_cost` | No | Event fuel estimate. |

### Budget fields

`budget.currency` is a three-letter code and defaults to `USD`. The expense fields are `printing`, `refreshments`, `giveaways`, `table_rental`, and `other`. All default to `0`.

### Sales assumptions

```json
"sales": {
  "attendee_purchase_rate": 0.55,
  "average_books_per_buyer": 1.0
}
```

If a book has no `expected_sales`, the planner multiplies expected attendance by the purchase rate and average books per buyer, then splits that target evenly across titles without an override. The default assumes 55% of attendees buy one book each. This is a planning estimate, not a prediction.

The planner recommends bringing expected sales plus a 25% buffer, with a minimum buffer of three copies, capped by available stock after reserve. You can override the count with `copies_to_bring`.

### Follow-up fields

```json
"follow_up": {
  "thank_you_days": 2,
  "review_days": 7,
  "custom_tasks": [
    "Ask the library whether a spring beginner-AI workshop date is open."
  ]
}
```

`thank_you_days` and `review_days` are whole numbers. Custom tasks appear in the follow-up section on the review date.

## What the plan contains

- **At a glance:** attendance, copies to bring, projected sales, revenue, fixed costs, net, break-even copies, and cash to prepare.
- **Watch list:** automatic flags for negative projections, tight stock, long drives, missing promo channels, and missing venue equipment.
- **Stock and sales estimate:** per-title available stock, expected sales, copies to bring, revenue, and margin.
- **Budget and break-even:** event costs, travel costs, stock investment, cash float, projected revenue, book cost, net, and break-even at the projected title mix.
- **Travel plan:** departure time, setup arrival, event window, teardown, home estimate, round-trip miles, and travel cost.
- **Timeline:** checkpoints from six weeks before through two weeks after the event.
- **Venue checklist:** questions and tasks before, during, and after the event, adapted to the venue and event type.
- **Packing list:** books by title, signing kit, display, reading gear, giveaways, and personal travel items.
- **Promotion:** audience, tone, channels, key points, links, hashtags, and optional generated draft.
- **Follow-up tasks:** next-day reconciliation, thank-yous, bookkeeping, restocking, testimonials, and custom tasks.
- **Assumptions and limits:** the formulas and exclusions used in the estimate.

## Calculation notes

- Money uses `Decimal` internally and is rounded to cents for output.
- Fixed event costs include the budget categories plus fuel, parking, and tolls.
- Stock investment is the cost of the copies being packed, not the retail value.
- Break-even copies use the projected title mix: fixed event costs divided by the average contribution margin per copy.
- Unsold stock is not treated as an event expense because it remains inventory.
- Sales tax, shipping, consignment commission, and currency conversion are not modeled. Add them to `budget.other` if you need a conservative cash estimate.
- The plan does not book travel, reserve a venue, process payments, or send messages.

## JSON output

The JSON output mirrors the Markdown plan. Dates and times are ISO strings, money values are JSON numbers rounded to cents, and task lists are arrays of strings. The top-level keys are `event`, `summary`, `stock`, `budget`, `travel_plan`, `venue_checklist`, `timeline`, `packing`, `promotion`, `follow_up`, `assumptions`, and `risk_notes`.

Example:

```bash
book-signing-planner plan examples/event.json --format json | python -m json.tool
```

## Testing

The test suite covers config validation, stock allocation, budget math, break-even, timeline generation, checklists, Markdown rendering, JSON output, CLI behavior, and the promo client with a fake local transport. It never calls a real model.

```bash
python -m pytest
```

## Privacy and security

- The tool runs locally and writes only the output files you request.
- No telemetry, analytics, or network calls happen unless you pass `--promo`.
- API keys are read from an environment variable and are never written to the plan or repository.
- Example data is fictional. Do not put private attendee lists, phone numbers, or payment data in an event file.
- Promo copy is a draft. Review it for accuracy and venue rules before publishing.

## License

MIT License. See [`LICENSE`](LICENSE).

Copyright (c) 2026 Asdale Dynamics, LLC.
