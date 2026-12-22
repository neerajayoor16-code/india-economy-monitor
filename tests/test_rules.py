"""Tests for scripts/rules.py: validation limits, signal thresholds, phase rule."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import rules  # noqa: E402


def reading(key, value, end="2026-10-31", **extra):
    return {"indicator": key, "value": value, "period_end": end, **extra}


# --------------------------------------------------------------------- validation ("try to break it")
def test_first_reading_is_accepted():
    assert rules.validate_reading(reading("cpi", 6.09), None).accept


def test_value_ten_times_too_large_is_rejected():
    v = rules.validate_reading(reading("cpi", 60.9), reading("cpi", 6.09))
    assert not v.accept and "sane range" in v.reason


def test_older_period_is_rejected():
    v = rules.validate_reading(reading("cpi", 5.5, "2026-09-30"), reading("cpi", 6.09))
    assert not v.accept and "older" in v.reason


def test_big_jump_is_rejected():
    v = rules.validate_reading(reading("cpi", 9.5, "2026-11-30"), reading("cpi", 6.09))
    assert not v.accept and "limit" in v.reason


def test_nifty_uses_relative_limit():
    assert rules.validate_reading(reading("nifty", 26000, "2026-11-20"), reading("nifty", 25514.3, "2026-11-19")).accept
    assert not rules.validate_reading(reading("nifty", 32000, "2026-11-20"), reading("nifty", 25514.3, "2026-11-19")).accept


def test_same_period_new_value_is_a_revision():
    v = rules.validate_reading(reading("iip", 6.9, "2026-09-30"), reading("iip", 6.7, "2026-09-30"))
    assert v.accept and v.revised


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), "6.1", None, True])
def test_non_numbers_are_rejected(bad):
    assert not rules.validate_reading(reading("cpi", bad), None).accept


def test_unknown_indicator_is_rejected():
    assert not rules.validate_reading(reading("pmi", 56.2), None).accept


# --------------------------------------------------------------------- signals on today's real values
@pytest.mark.parametrize("key, value, extra, expected", [
    ("cpi", 6.09, {}, "warn"),            # above RBI's 6% limit
    ("cpi", 4.0, {}, "good"),
    ("wpi", 12.29, {}, "warn"),
    ("bank_credit", 19.54, {}, "watch"),  # above the 12-16% healthy band
    ("core_industries", 10.9, {}, "good"),
    ("iip", 6.7, {}, "good"),
    ("iip", -0.5, {}, "warn"),
    ("rail_freight", 8.32, {}, "good"),
    ("gst", 22.9, {}, "good"),
    ("gdp", 7.8, {}, "good"),
    ("yield_spread", 176, {}, "good"),
    ("yield_spread", -20, {}, "warn"),    # inverted curve
    ("consumer_confidence", 113.5, {}, "good"),
    ("industrial_outlook", 126.3, {}, "good"),
    ("oecd_cli", 101.45, {"details": {"rising": True}}, "good"),
    ("oecd_cli", 99.5, {"details": {"rising": False}}, "warn"),
    ("unemployment", 4.9, {"previous": 5.0}, "good"),
    ("unemployment", 5.6, {"previous": 5.0}, "watch"),
])
def test_signal_thresholds(key, value, extra, expected):
    sig, reason = rules.signal_for(key, {"value": value, "period_end": "2026-10-31", **extra}, {})
    assert sig == expected, reason


def test_repo_signal_uses_real_rate():
    sig, reason = rules.signal_for("repo_rate", {"value": 5.5}, {"cpi": {"value": 6.09}})
    assert sig == "watch" and "-0.59" in reason   # 5.50 - 6.09


def test_repo_signal_needs_cpi():
    assert rules.signal_for("repo_rate", {"value": 5.5}, {})[0] == "nodata"


def test_nifty_without_history_says_insufficient_data():
    assert rules.signal_for("nifty", {"value": 25514.3, "period_end": "2026-11-19"}, {}, [])[0] == "nodata"
    assert rules.LABEL["nodata"] == "Insufficient data"


def test_nifty_drawdown_is_flagged():
    hist = [("2026-08-01", 30000.0)]
    sig, _ = rules.signal_for("nifty", {"value": 25514.3, "period_end": "2026-11-19"}, {}, hist)
    assert sig == "warn"   # -15%


# --------------------------------------------------------------------- phase
def test_phase_today_is_late_stage_expansion():
    key, headline, _ = rules.phase_for({"value": 101.45, "details": {"rising": True}},
                                       [{"key": "inflation_up", "label": "Inflationary pressure", "level": "high", "reason": "x"}])
    assert (key, headline) == ("expansion", "Late-stage expansion")


def _risk_keys(cpi, credit, signals=None):
    readings = {"cpi": {"value": cpi, "display": f"{cpi}%"}, "bank_credit": {"value": credit, "display": f"{credit}%"}}
    return {r["key"] for r in rules.risks_for(readings, signals or {})}


def test_weak_prices_and_weak_credit_are_not_late_stage():
    """The old rule called 1.2% inflation with 6% credit growth 'late-stage'. That is weakness, not overheating."""
    keys = _risk_keys(1.2, 6.0)
    assert keys == {"inflation_down", "credit_slow"} and not keys & rules.OVERHEATING
    risks = rules.risks_for({"cpi": {"value": 1.2, "display": "1.2%"}, "bank_credit": {"value": 6.0, "display": "6%"}}, {})
    assert rules.phase_for({"value": 101.0, "details": {"rising": True}}, risks)[1] == "Expansion"


def test_high_prices_and_hot_credit_are_overheating():
    assert _risk_keys(6.17, 20.27) == {"inflation_up", "credit_hot"} == rules.OVERHEATING


def test_evidence_puts_no_data_on_neither_side():
    ev = rules.evidence_for("expansion", {"gdp": "good", "iip": "warn", "nifty": "nodata"})
    assert "gdp" in ev["supports"] and "iip" in ev["conflicts"] and "nifty" in ev["unknown"]
    flipped = rules.evidence_for("contraction", {"gdp": "good", "iip": "warn"})
    assert "gdp" in flipped["conflicts"] and "iip" in flipped["supports"]


@pytest.mark.parametrize("key, old, new, expected", [
    ("cpi", 6.09, 6.17, "same"),       # inside noise
    ("cpi", 6.0, 5.0, "better"), ("cpi", 2.0, 1.0, "worse"),   # closer to / further from 4%
    ("unemployment", 4.9, 4.7, "better"), ("unemployment", 4.7, 5.2, "worse"),
    ("gst", 22.9, 27.2, "better"), ("repo_rate", 5.5, 6.0, "neutral"), ("repo_rate", 6.0, 6.0, "same"),
])
def test_improvement_direction(key, old, new, expected):
    assert rules.improvement(key, old, new) == expected


@pytest.mark.parametrize("value, rising, expected", [
    (101.0, True, "expansion"), (101.0, False, "slowdown"), (99.0, False, "contraction"), (99.0, True, "recovery"),
])
def test_phase_four_quadrants(value, rising, expected):
    assert rules.phase_for({"value": value, "details": {"rising": rising}}, [])[0] == expected


def test_phase_without_cli_fails_loudly():
    with pytest.raises(ValueError):
        rules.phase_for(None, [])


# --------------------------------------------------------------------- number reader (textgen)
def test_numbers_in_reads_whole_numbers():
    import textgen
    assert textgen.numbers_in("Rs. 10,000 and 10000 and 2,31,290 and 6.09% and -1.5") == [10000, 10000, 231290, 6.09, 1.5]
