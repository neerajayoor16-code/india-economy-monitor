"""The engine works for more than one country, and a country file that is not complete is found here."""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import countries  # noqa: E402
import score  # noqa: E402
from countries import cfg  # noqa: E402


@pytest.fixture(params=countries.CODES)
def country(request):
    countries.use(request.param)
    yield request.param
    countries.use("ind")


def test_every_part_the_programs_ask_for_is_in_every_country_file(country):
    """Reads the programs, collects every cfg.X and country.X, and looks each one up."""
    asked = set()
    for p in (ROOT / "scripts").glob("*.py"):
        asked |= set(re.findall(r"\b(?:cfg|country)\.([A-Za-z_]+)", p.read_text("utf8")))
    asked -= {"get", "items"}
    missing = [n for n in asked if not hasattr(countries.module(country), n)]
    assert len(asked) > 40 and missing == []
    assert set(cfg.T) == set(countries.module("ind").T)
    assert set(cfg.JS) == set(countries.module("ind").JS) and set(cfg.PLACES["page"]) == set(countries.module("ind").PLACES["page"])


def test_every_indicator_is_described_everywhere(country):
    ids = set(cfg.INDICATOR_IDS)
    assert len(ids) == len(cfg.INDICATOR_IDS) == 16
    assert set(cfg.SANE_RANGE) == set(cfg.RULES_DOC) == set(cfg.MAX_AGE_DAYS) == set(cfg.ANCHORS) == ids
    assert set(cfg.MAX_JUMP) | set(cfg.MAX_JUMP_RELATIVE) == ids
    assert {k for ks in cfg.GROUP_INDICATORS.values() for k in ks} == ids and set(cfg.GROUP_INDICATORS) == set(cfg.GROUPS)
    assert set(cfg.ACTIVITY) <= set(cfg.EVIDENCE_KEYS) <= ids and {g["key"] for g in cfg.GAUGES} <= ids and len(cfg.GAUGES) == 4
    assert ids <= set(cfg.SERIES) | set(cfg.DAILY_CHARTS)


def test_score_weights_sum_to_100(country):
    assert sum(score.weights().values()) == 100 and set(score.weights()) == set(cfg.ANCHORS)


def test_unknown_country_is_refused():
    with pytest.raises(ValueError, match="unknown country"):
        countries.use("atlantis")


def test_a_missing_part_names_the_file():
    with pytest.raises(AttributeError, match="countries/ind.py has no NOTHING"):
        cfg.NOTHING
