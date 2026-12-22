"""Tests for the sources and the logic added in December 2026: SIAM, the GST news feed, the MoSPI release calendar,
the extra numbers, the history files, the health score and "what changed". Saved real files; no network."""
import datetime as dt
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import countries  # noqa: E402
import history  # noqa: E402
import insights  # noqa: E402
import score  # noqa: E402
from countries import cfg  # noqa: E402
from fetchers import FetchError, common, extras, gst, rbi, release_calendar, siam  # noqa: E402

F = ROOT / "tests" / "fixtures"


def text(name):
    return (F / name).read_text("utf8", errors="replace")


# --------------------------------------------------------------------- consumer confidence: urban, never rural
def test_rural_survey_is_refused():
    """RBI publishes a rural survey on the same day with the same tables. In December 2026 its number was live by mistake."""
    rural = text("rbi_uccs.html").replace("Urban Consumer Confidence Survey", "Rural Consumer Confidence Survey")
    with pytest.raises(FetchError, match="not the Urban"):
        rbi.parse_consumer_confidence(rural)


# --------------------------------------------------------------------- SIAM
def test_siam_units():
    assert siam.parse_units(text("siam_nov_2026.html")) == (435_895, 2026, 11)


def test_siam_growth_needs_the_year_ago_number():
    r = siam.make_reading(435_895, 2026, 11, {"2025-11-30": 412_405.0}, "u")
    assert (r.value, r.display, r.period_end) == (5.7, "4.36 Lakh Units", "2026-11-30")
    with pytest.raises(FetchError, match="no saved sales figure"):
        siam.make_reading(435_895, 2026, 11, {}, "u")


def test_siam_fails_without_the_sales_sentence():
    page = text("siam_nov_2026.html")
    assert siam.parse_units("<html><body><p>Another kind of press release</p></body></html>") is None
    with pytest.raises(FetchError, match="sentence"):
        siam.parse_units(page.replace("435,895", "about four lakh").replace("4,35,895", "about four lakh"))
    with pytest.raises(FetchError, match="not plausible"):
        siam.parse_units(page.replace("435,895", "4,358,950").replace("4,35,895", "43,58,950"))


# --------------------------------------------------------------------- GST news feed
def test_gst_news_feed_gives_the_report_link():
    links = gst.report_links(json.loads(text("gst_news_feed.json")))
    assert links[(2026, 11)].endswith("/final_monthly_gst_data_for_nov_2026_for_publishing.pdf")
    with pytest.raises(FetchError):
        gst.report_links({"data": []})


def test_gst_november_report():
    r = gst.parse_gst((F / "gst_revenue_nov_2026.pdf").read_bytes())
    assert (r.value, r.period_label) == (27.2, "Nov 2026")


# --------------------------------------------------------------------- MoSPI release calendar
@pytest.fixture(scope="module")
def events():
    return release_calendar.parse_calendar((F / "mospi_release_calendar_2026_27.pdf").read_bytes())


def test_calendar_has_the_next_releases(events):
    got = {(e["start"], e["title"]) for e in events}
    assert ("2027-01-12", "Retail inflation (CPI) for December") in got
    assert ("2027-01-07", "First advance estimate of GDP for FY27") in got


def test_calendar_moves_weekend_dates_to_monday(events):
    assert ("2026-12-14", "Retail inflation (CPI) for November") in {(e["start"], e["title"]) for e in events}  # listed: Saturday 12 Dec
    assert all(dt.date.fromisoformat(e["start"]).weekday() < 5 for e in events)


def test_calendar_rejects_a_wrong_pdf():
    with pytest.raises(FetchError):
        release_calendar.parse_calendar((F / "gst_revenue_nov_2026.pdf").read_bytes())


# --------------------------------------------------------------------- extra numbers
def test_reserves_from_weekly_supplement():
    assert extras.parse_reserves(text("rbi_wss_extract.html")) == ("2026-11-13", 705.3, "Nov 13, 2026")


def test_rupee_rate_is_plausible_and_dated():
    day, value, label = extras.parse_usd_inr(text("rbi_home.html"))
    assert 80 < value < 110 and day.startswith("2026-11") and "2026" in label
    with pytest.raises(FetchError):
        extras.parse_usd_inr(text("rbi_home.html").replace("INR / 1 USD", "INR / 1 XYZ"))


def _breakdown_rows(n=12):
    rows = [{"state": "All India", "division": "CPI (General)", "sector": s, "group": None, "inflation": v}
            for s, v in (("Rural", "6.74"), ("Urban", "5.46"), ("Combined", "6.17"))]
    names = ["Food and beverages"] + [f"Category {i}" for i in range(2, n + 1)]
    return rows + [{"state": "All India", "division": d, "sector": "Combined", "group": None, "inflation": "5"} for d in names]


def test_breakdown_needs_all_twelve_categories():
    assert extras.parse_breakdown(_breakdown_rows())["rural"] == 6.74
    with pytest.raises(FetchError):
        extras.parse_breakdown(_breakdown_rows(11))


# --------------------------------------------------------------------- one request per address
def test_get_once_asks_once_and_remembers_a_refusal(monkeypatch):
    calls = []

    def fake(url, **kw):
        calls.append(url)
        raise common.SourceRefused("HTTP 418")
    monkeypatch.setattr(common, "http_get", fake)
    monkeypatch.setattr(common, "_once", {})
    for _ in range(3):
        with pytest.raises(common.SourceRefused):
            common.get_once("https://example.org/feed")
    assert len(calls) == 1


# --------------------------------------------------------------------- history: revisions
def test_revision_keeps_the_first_value(tmp_path):
    assert history.upsert("x", [("2026-09-30", 6.7, "Sep 2026")], "2026-11-22", tmp_path) == []
    assert history.upsert("x", [("2026-09-30", 6.3, "Sep 2026")], "2026-12-22", tmp_path) == [
        {"series": "x", "period_label": "Sep 2026", "from": 6.7, "to": 6.3}]
    row = history.read("x", tmp_path)[0]
    assert (row["value"], row["first_value"], row["revised_on"]) == (6.3, 6.7, "2026-12-22")
    history.upsert("x", [("2026-09-30", 6.1, "Sep 2026")], "2027-01-22", tmp_path)
    assert history.read("x", tmp_path)[0]["first_value"] == 6.7   # still the very first one


def test_backfill_never_overwrites(tmp_path):
    history.upsert("x", [("2026-09-30", 6.7, "Sep 2026")], "2026-11-22", tmp_path)
    assert history.backfill("x", [("2026-09-30", 1.0, "Sep 2026", "oecd"), ("2026-08-31", 5.0, "Aug 2026", "oecd")], tmp_path) == 1
    assert [r["value"] for r in history.read("x", tmp_path)] == [5.0, 6.7]
    with pytest.raises(ValueError):
        history.backfill("x", [("2026-07-31", 1.0, "Jul 2026", "made_up")], tmp_path)


# --------------------------------------------------------------------- health score
def test_score_lines_meet_the_signal_borders():
    assert score.points("cpi", 4.5) == 70 and score.points("cpi", 6) == 40 and score.points("cpi", 4) == 100
    assert score.points("gdp", 6.5) == 70 and score.points("gdp", -5) == 0 and score.points("gdp", 20) == 100
    assert score.points("unemployment", 7) == 40


def test_score_is_hidden_when_too_much_data_is_missing():
    full = {k: a[len(a) // 2][0] for k, a in cfg.ANCHORS.items()}
    assert score.combine(full)["coverage"] == 100 and score.combine(full)["score"] is not None
    thin = {k: None for k in score.weights()} | {"gdp": 7, "cpi": 4, "unemployment": 5}   # 8 + 14 + 15 = 37%
    got = score.combine(thin)
    assert got["coverage"] == 37 and got["score"] is None


def test_score_leaves_out_stale_and_unjudged_numbers():
    readings = {k: {"value": 5.0, "period_end": "2026-11-30"} for k in score.weights()}
    signals = {k: "good" for k in score.weights()} | {"nifty": "nodata"}
    got = score.current(readings, signals, {"gst": "older than allowed"}, [])
    why = {d["key"]: d["why"] for d in got["detail"] if d["points"] is None}
    assert why == {"gst": "too old", "nifty": "not enough history"} and got["coverage"] == 100 - 8 - 3


def test_backtest_flags_known_bad_periods():
    b = score.backtest(history.read)
    flagged = {e["name"]: e["flagged"] for e in b["events"]}
    assert flagged["Global financial crisis"] and flagged["COVID-19 lockdown"]
    assert b["months"] >= 200 and b["weightTested"] == 38


# --------------------------------------------------------------------- what changed
def test_daily_series_compare_with_a_month_earlier():
    rows = [{"period_end": d, "value": v, "period_label": d} for d, v in
            (("2026-11-10", 1.0), ("2026-11-20", 2.0), ("2026-12-10", 3.0), ("2026-12-21", 4.0))]
    assert insights.previous_point("repo_rate", rows)["value"] == 2.0
    assert insights.previous_point("cpi", rows)["value"] == 3.0
    assert insights.previous_point("repo_rate", rows[-2:]) is None   # no value old enough: say so, do not guess


def test_change_log_skips_noise(tmp_path, monkeypatch):
    monkeypatch.setattr(countries, "data_dir", lambda: tmp_path)
    now = dt.datetime(2026, 12, 22, 14, 0)
    insights.log_changes([
        {"indicator": "repo_rate", "kind": "updated", "from": "6.00%", "to": "6.00%", "period": "Dec 21, 2026"},
        {"indicator": "nifty", "kind": "updated", "from": "1", "to": "2", "period": "Dec 21, 2026"},
        {"indicator": "cpi", "kind": "text (template)", "from": "a", "to": "b"},
        {"indicator": "cpi", "kind": "updated", "from": "6.09%", "to": "6.17%", "period": "Nov 2026"},
        {"indicator": "iip", "kind": "revised for Sep 2026", "from": 6.7, "to": 6.3}], now)
    assert [c["indicator"] for c in json.loads((tmp_path / "changes.json").read_text())] == ["cpi", "iip"]


def test_change_equals_the_difference_of_the_printed_numbers():
    assert insights._change("rail_freight", 8.32, 3.63) == "-4.7 points"   # printed: +8.3% and +3.6%
    assert insights._change("cpi", 6.09, 6.17) == "+0.08 points"
    assert insights._change("repo_rate", 6.0, 6.0) == "0"
    assert insights._change("yield_spread", 123, 126) == "+3 bps"
