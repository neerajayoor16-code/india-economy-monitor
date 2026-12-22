"""The readers for the United States and Canada, on saved real replies, and the page "Prices and rates"."""
import datetime as dt
import io
import json
import re
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import build  # noqa: E402
import countries  # noqa: E402
import extras_northam  # noqa: E402
import history  # noqa: E402
import rates  # noqa: E402
import rules  # noqa: E402
from countries import northam as shared  # noqa: E402
from fetchers import bankofcanada, bls, northam, nyfed, statcan, treasury  # noqa: E402
from fetchers.common import FetchError, SourceRefused  # noqa: E402
from fetchers.points import average, growth, month, quarter  # noqa: E402

FIX = ROOT / "tests" / "fixtures"


@pytest.fixture
def usa():
    countries.use("usa")
    yield
    countries.use("ind")


# --------------------------------------------------------------------------- sums on series
def test_growth_finds_its_partner_by_date_so_a_gap_stays_a_gap():
    pts = [month(2025, m, 100.0 + m) for m in range(1, 13) if m != 10] + [month(2026, m, 110.0 + m) for m in range(1, 12)]
    got = {p[2]: p[1] for p in growth(pts)}
    assert "Oct 2026" not in got                       # October 2025 was never measured
    assert got["Nov 2026"] == round((121 / 111 - 1) * 100, 1)
    assert [p[2] for p in average(pts)][-1] == "Nov 2026" and "Dec 2025" not in [p[2] for p in average(pts)]
    assert growth([quarter(2025, 2, 200.0), quarter(2026, 2, 210.0)]) == [("2026-06-30", 5.0, "Q2 2026")]


def test_labels_lead_back_to_dates():
    assert [history.label_to_end(x) for x in ("Q2 2026", "Q2 FY27", "Dec 21, 2026", "Oct 2026", "soon")] == ["2026-06-30", "2026-09-30", "2026-12-21", "2026-10-31", None]


# --------------------------------------------------------------------------- BLS (replies in the shape of its documentation)
def _bls(points, status="REQUEST_SUCCEEDED", message=()):
    return {"status": status, "message": list(message), "Results": {"series": [{"seriesID": "X", "data": [{"year": y, "period": p, "periodName": "", "value": v, "footnotes": [{}]} for y, p, v in points]}]} if points else {}}


def test_bls_leaves_out_a_month_that_was_not_measured():
    got = bls.parse(_bls([("2025", "M11", "324.1"), ("2025", "M10", "-"), ("2025", "M09", "323.4"), ("2025", "M13", "322.0")]))
    assert got == {"X": [("2025-09-30", 323.4, "Sep 2025"), ("2025-11-30", 324.1, "Nov 2025")]}


def test_bls_messages_never_show_the_key():
    with pytest.raises(SourceRefused, match="daily limit"):
        bls.parse(_bls([], "REQUEST_NOT_PROCESSED", ["Request could not be serviced, as the daily threshold for total number of requests allocated to the user with registration key  has been reached."]))
    with pytest.raises(FetchError, match="BLS_API_KEY") as e:
        bls.parse(_bls([], "REQUEST_NOT_PROCESSED", ["The key:abc123 provided by the User is invalid."]))
    assert "abc123" not in str(e.value)


def test_a_series_that_starts_late_is_fine_but_an_empty_one_is_not(monkeypatch):
    def answer(values):
        monkeypatch.setattr(bls, "http_get", lambda url, send, expect: type("R", (), {"json": lambda self: _bls(values(int(send["startyear"])))})())
    monkeypatch.delenv("BLS_API_KEY", raising=False)
    answer(lambda y: [("2010", "M01", "100")] if y >= 2005 else [("1990", "M13", "1")])
    assert bls.series(["X"], 1995, dt.date(2014, 1, 1))["X"] == [("2010-01-31", 100.0, "Jan 2010")]
    answer(lambda y: [("1990", "M13", "1")])
    with pytest.raises(FetchError, match="no numbers"):
        bls.series(["X"], 1995, dt.date(2014, 1, 1))


# --------------------------------------------------------------------------- the other sources
def test_statistics_canada():
    reply = json.loads((FIX / "statcan_vectors.json").read_text("utf8"))
    want = {"cpi": (18100004, 2, 2), "unemployment": (14100287, 1, 7, 1, 1, 1, 1)}
    got = statcan.parse(reply, want)
    assert growth(got["cpi"])[-1] == ("2026-11-30", 2.4, "Nov 2026") and got["unemployment"][-1][1] == 6.4
    with pytest.raises(FetchError, match="rent"):
        statcan.parse(reply, {"rent": (18100004, 2, 81)})


def test_the_newest_canadian_household_survey_is_found_by_its_name():
    listing = json.loads((FIX / "boc_series.json").read_text("utf8"))
    assert bankofcanada.newest_survey(listing) == "CSCE_2026Q3_C4_S4"
    with pytest.raises(FetchError):
        bankofcanada.newest_survey({"series": {"CSCE_2027Q1_C1_S1": {"label": "Something else"}}})


def test_fed_target_range(monkeypatch):
    reply = json.loads((FIX / "nyfed_effr.json").read_text("utf8"))
    monkeypatch.setattr(nyfed, "http_get", lambda *a, **k: type("R", (), {"json": lambda self: reply})())
    assert nyfed.target_range() == (dt.date(2026, 12, 21), 4.0, 4.25)


def _workbook(rows):
    cell = lambda ref, v: f'<c r="{ref}" t="s"><v>{v}</v></c>' if isinstance(v, int) else f'<c r="{ref}"><v>{v}</v></c>'  # noqa: E731
    words, body = [], ""
    for n, row in enumerate(rows, 1):
        cells = ""
        for col, v in row.items():
            if not re.fullmatch(r"[\d.]+", v):
                words.append(v)
                v = len(words) - 1
            cells += cell(f"{col}{n}", v)
        body += f'<row r="{n}">{cells}</row>'
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("xl/workbook.xml", '<sheets><sheet name="Notes" sheetId="1" r:id="rId1"/><sheet name="Household financial situation" sheetId="2" r:id="rId2"/></sheets>')
        z.writestr("xl/_rels/workbook.xml.rels", '<Relationship Id="rId1" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Target="worksheets/sheet2.xml"/>')
        z.writestr("xl/sharedStrings.xml", "".join(f"<si><t>{w}</t></si>" for w in words))
        z.writestr("xl/worksheets/sheet2.xml", body)
    return buf.getvalue()


def test_household_outlook_is_100_plus_better_minus_worse():
    head = [{"A": "Source"}, {"B": "Year ago", "G": "Year ahead"}, dict(zip("BCDEFGHIJK", ["Much worse off", "Somewhat worse off", "About the same", "Somewhat better off", "Much better off"] * 2))]
    row = {"A": "202611", "B": "9", "C": "34", "D": "38", "E": "16", "F": "3", "G": "4.5", "H": "25.6", "I": "43.1", "J": "23.6", "K": "3.2"}
    assert nyfed.parse_outlook(_workbook(head + [row])) == [("2026-11-30", 96.7, "Nov 2026")]
    head[2]["K"] = "Better"
    with pytest.raises(FetchError, match="columns"):
        nyfed.parse_outlook(_workbook(head + [row]))


def test_two_sources_must_agree(monkeypatch):
    same = {"cpi": [month(2026, 11, 2.4)], "unemployment": [month(2026, 11, 6.4)]}
    monkeypatch.setattr(northam, "second_source", lambda area, first: same)
    northam.compare("CAN", {"cpi": [month(2026, 11, 2.3)], "unemployment": [month(2026, 11, 6.4)]})
    with pytest.raises(FetchError, match="the agency says 24"):
        northam.compare("CAN", {"cpi": [month(2026, 11, 24.0)], "unemployment": [month(2026, 11, 6.4)]})

    def closed(area, first):
        raise FetchError("OECD does not answer")
    monkeypatch.setattr(northam, "second_source", closed)
    northam.compare("CAN", {"cpi": [month(2026, 11, 2.4)], "unemployment": []})   # no second source, no check, no crash


# --------------------------------------------------------------------------- the user's pictures of 18 December 2026
PICTURE = {  # (18 Dec 2026, 31 Dec 2025); the picture calls the second column 1/1/2026
    "yields": [(4.31, 3.74), (4.44, 3.67), (4.42, 3.67), (4.52, 3.63), (4.61, 3.59), (4.74, 3.48), (4.81, 3.47), (4.82, 3.55), (4.82, 3.73), (4.88, 3.94), (4.98, 4.18), (5.41, 4.79), (5.37, 4.84)],
    "slopes": [(0.17, 0.71), (0.56, 0.51)],
    "real": [(2.69, 1.47), (2.76, 1.69), (2.84, 1.93), (3.08, 2.39), (3.22, 2.62), (2.99, 2.39)],
    "breakevens": [(2.13, 2.26), (2.12, 2.25), (2.14, 2.25), (2.33, 2.40), (2.15, 2.22), (2.15, 2.24)],
}


def test_the_rates_page_gives_the_numbers_of_the_picture(usa):
    got = rates.us_tables(extras_northam.read_yields(), "2026-12-18")
    assert (got["now"], got["week"], got["start"]) == ("2026-12-18", "2026-12-11", "2025-12-31")
    for table, rows in PICTURE.items():
        assert [(r["now"], r["start"]) for r in got["tables"][table]] == rows, table
    ten = got["tables"]["yields"][10]
    assert (ten["high"], ten["high_day"]) == (5.31, "2026-10-05")
    # The picture's column "last week, 12/11/26" shows the plain yields of 15 December. The Treasury's value for the 11th is 4.88.
    assert ten["week"] == 4.88 and extras_northam.read_yields()["2026-12-15"]["10y"] == 4.84


def test_treasury_feed():
    raw = {k: treasury.parse((FIX / f"treasury_{k}.xml").read_bytes(), k) for k in ("nominal", "real")}
    day = dt.date(2026, 12, 18)
    assert raw["nominal"][day]["10y"] == 4.98 and raw["nominal"][day]["1m"] == 4.31 and raw["real"][day]["r30y"] == 3.22 and len(raw["nominal"][day]) == 13


# --------------------------------------------------------------------------- limits
def test_unemployment_is_judged_on_its_rise():
    flat = [(month(2025 + (m > 11), m % 12 + 1, 0)[0], 4.0) for m in range(14)]
    assert shared.unemployment_rise(flat) == 0
    assert shared.unemployment_rise(flat[:-3] + [(d, 4.6) for d, _ in flat[-3:]]) == 0.6
    assert shared.unemployment_rise(flat[:5]) is None


@pytest.mark.parametrize("key,value,signal", [("cpi", 2.0, "good"), ("cpi", 3.7, "watch"), ("cpi", 4.1, "warn"), ("cpi", -0.1, "warn"), ("gdp", 1.9, "watch"), ("gdp", 2.0, "good"),
                                              ("yield_spread", -1, "warn"), ("home_building", -10.1, "warn"), ("household_outlook", 96.8, "watch"), ("bank_credit", 12.1, "warn")])
def test_limits(usa, key, value, signal):
    assert rules.signal_for(key, {"value": value}, {}, [])[0] == signal


def test_a_wrong_us_number_is_refused(usa):
    old = {"indicator": "cpi", "value": 3.7, "period_end": "2026-11-30"}
    assert not rules.validate_reading({"indicator": "cpi", "value": 37.0, "period_end": "2026-12-31"}, old).accept
    assert not rules.validate_reading({"indicator": "cpi", "value": 6.0, "period_end": "2026-12-31"}, old).accept   # a jump of 2.3 points
    assert rules.validate_reading({"indicator": "cpi", "value": 3.6, "period_end": "2026-12-31"}, old).accept


# --------------------------------------------------------------------------- pages
def test_no_indian_words_on_the_other_dashboards(tmp_path):
    build.build_all(tmp_path)
    live = [countries.module(c).SLUG for c in ("usa", "can") if countries.ready(c)]
    assert "ca" in live
    for slug in live:
        for p in (tmp_path / slug).rglob("*.html"):
            text = p.read_text("utf8")
            found = re.findall(r"\bRs\.|\bRBI\b|MoSPI|repo rate|\blakh\b|Nifty|\bEMI\b|\bSIAM\b|rupee", text)
            assert not found, (p, found[:3])
        assert "Slowdown" in (tmp_path / "ca" / "index.html").read_text("utf8") or slug != "ca"


def test_the_notices_that_the_sources_ask_for_are_on_every_page(tmp_path):
    build.build_all(tmp_path)
    assert "Statistics Canada Open Licence" in (tmp_path / "ca" / "states" / "index.html").read_text("utf8")
    notes = " ".join(countries.module("usa").T["notices"])
    assert "BLS.gov cannot vouch for the data or analyses derived from these data" in notes and "Survey of Consumer Expectations" in notes and "FRBNY disclaims any responsibility" in notes


def test_a_country_that_still_waits_is_not_linked(tmp_path, monkeypatch):
    monkeypatch.setattr(countries, "ready", lambda code: code == "ind")
    build.build_all(tmp_path)
    home = (tmp_path / "index.html").read_text("utf8")
    assert not (tmp_path / "us").exists() and not (tmp_path / "ca").exists() and 'class="places"' not in home and "us/sitemap" not in (tmp_path / "robots.txt").read_text("utf8")
