import copy
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
ADS1115_JSON = ROOT / "examples" / "ads1115" / "regmap.json"
LITTLE_ENDIAN_JSON = ROOT / "tests" / "fixtures" / "little_endian.json"
SSD1306_JSON = ROOT / "examples" / "ssd1306" / "regmap.json"


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture
def ads1115() -> dict:
    return copy.deepcopy(_load(ADS1115_JSON))


@pytest.fixture
def ssd1306() -> dict:
    return copy.deepcopy(_load(SSD1306_JSON))


@pytest.fixture
def little_endian() -> dict:
    return copy.deepcopy(_load(LITTLE_ENDIAN_JSON))


def register(raw: dict, name: str) -> dict:
    return next(r for r in raw["registers"] if r["name"] == name)


def field(raw: dict, reg_name: str, field_name: str) -> dict:
    return next(f for f in register(raw, reg_name)["fields"] if f["name"] == field_name)
