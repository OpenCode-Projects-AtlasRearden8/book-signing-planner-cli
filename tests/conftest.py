from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from book_signing_planner.models import Event, event_from_document

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE_PATH = ROOT / "examples" / "event.json"


@pytest.fixture
def raw_document() -> dict:
    return json.loads(EXAMPLE_PATH.read_text(encoding="utf-8"))


@pytest.fixture
def raw_event(raw_document: dict) -> dict:
    return copy.deepcopy(raw_document["event"])


@pytest.fixture
def event(raw_document: dict) -> Event:
    return event_from_document(copy.deepcopy(raw_document))
