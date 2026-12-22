"""Tests for the reader pages: calculators, downloads, feed, calendar, world, states, and the built files."""
import csv
import datetime as dt
import json
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import build  # noqa: E402
import countries  # noqa: E402
import extras  # noqa: E402
import history  # noqa: E402
import pages  # noqa: E402
import pages_tools as tools  # noqa: E402
import rules  # noqa: E402
import series  # noqa: E402
from countries import cfg  # noqa: E402
from fetchers import FetchError  # noqa: E402
from fetchers import extras as fx  # noqa: E402

CFG = json.loads((ROOT / "data" / "site_config.json").read_text("utf8"))
SITE = json.loads((ROOT / "data" / "site.json").read_text("utf8"))


@pytest.fixture(scope="module")
def out(tmp_path_factory):
    folder = tmp_path_factory.mktemp("docs")
    build.build_all(folder)
    return folder


# --------------------------------------------------------------------- calculators (the browser's own code, run by node)
def js(expr):
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    code = f"const c=require({json.dumps(str(ROOT / 'templates/assets/calculators.js'))});console.log(JSON.stringify({expr}))"
    return json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout)


def test_real_raise_example_from_the_plan():
    assert round(js("c.real(5, 6)"), 2) == -0.94          # Rs. 50,000, raise 5%, inflation 6%


def test_loan_sums_match_a_month_by_month_run():
    emi = js("c.emi(4000000, 8.5, 240)")
    bal = 4_000_000.0
    for _ in range(240):
        bal = bal * (1 + 0.085 / 12) - emi
    assert abs(bal) < 0.01                                 # the loan is exactly paid off after the last payment
    assert js("c.emi(1200, 0, 12)") == 100
    assert abs(js("c.monthsFor(4000000, 8.5, c.emi(4000000, 8.5, 240))") - 240) < 1e-6
    assert js("c.monthsFor(4000000, 12, 30000) === Infinity")  # payment below the monthly interest: never repaid


def test_saving_and_retirement_sums():
    save = js("c.monthlySaving(1000000, 6, 60)")
    total = 0.0
    for _ in range(60):
        total = total * 1.005 + save
    assert abs(total - 1_000_000) < 0.01
    assert js("c.lasts(120000, 10000, 0, 0)") == 12        # Rs. 1.2 lakh at Rs. 10,000 a month lasts 12 months
    assert js("c.lasts(100000000, 1000, 6, 0)") == 720     # capped at 60 years


def test_personal_basket():
    b = js("c.basket([{spend:1100, rate:10},{spend:1000, rate:0}])")
    assert b["now"] == 2100 and abs(b["before"] - 2000) < 1e-6 and abs(b["rate"] - 5) < 1e-6


# --------------------------------------------------------------------- downloads, feed, calendar
def test_downloads_match_the_saved_history(out):
    for f in (out / "data").glob("*.csv"):
        rows = list(csv.DictReader(f.open(encoding="utf8")))
        assert rows, f.name
        if f.stem != "latest":
            assert len(rows) == len(history.read(f.stem))
    names = {f.stem for f in (out / "data").glob("*.csv")}
    assert not names & set(cfg.NOT_OFFERED), "licensed data must not be offered as a file"
    latest = (out / "data" / "latest.csv").read_text("utf8")
    assert "Nifty" not in latest and "Passenger" not in latest and "CPI Retail Inflation" in latest


def test_feed_is_valid_and_quiet():
    names = {"cpi": "CPI & more", "nifty": "Nifty"}
    root = ET.fromstring(tools.feed_xml(CFG, names).encode("utf8"))
    assert root.tag == "rss"


def test_feed_leaves_out_noise(tmp_path, monkeypatch):
    t = "2026-12-22T14:07+05:30"
    (tmp_path / "changes.json").write_text(json.dumps([
        {"indicator": "cpi", "kind": "updated", "from": "6.09%", "to": "6.17%", "period": "Nov 2026", "time": t},
        {"indicator": "cpi", "kind": "updated", "from": "6%", "to": "6%", "period": "Nov 2026", "time": t},
        {"indicator": "nifty", "kind": "updated", "from": "1", "to": "2", "period": "x", "time": t},
        {"indicator": "gone", "kind": "updated", "from": "1", "to": "2", "period": "x", "time": t}]), "utf8")
    monkeypatch.setattr(countries, "data_dir", lambda: tmp_path)
    items = ET.fromstring(tools.feed_xml(CFG, {"cpi": "CPI <&>", "nifty": "Nifty"}).encode("utf8")).findall(".//item")
    assert [i.find("title").text for i in items] == ["CPI <&>: 6.17% (Nov 2026)"]


def test_calendar_file_follows_the_format():
    raw = tools.calendar_ics(CFG, dt.date(2026, 12, 22))
    lines = raw.split("\r\n")
    assert lines[0] == "BEGIN:VCALENDAR" and lines[-2] == "END:VCALENDAR"
    assert all(len(x.encode("utf8")) <= 75 for x in lines)
    assert raw.count("BEGIN:VEVENT") == raw.count("END:VEVENT") > 10
    uids = re.findall(r"UID:(\S+)", raw)
    assert len(uids) == len(set(uids)), "two events share one identity: a calendar app would drop one"


# --------------------------------------------------------------------- world and states
def test_world_bank_uses_the_newest_year_with_a_number():
    row = lambda c, y, v: {"countryiso3code": c, "date": y, "value": v}  # noqa: E731
    got = fx.parse_world_bank([{}, [row("IND", "2025", None), row("IND", "2024", 6.49), row("USA", "2025", 2.1), row("FRA", "2025", 1)]], 1)
    assert got == {"IND": {"value": 6.5, "period": "2024"}, "USA": {"value": 2.1, "period": "2025"}}
    with pytest.raises(FetchError):
        fx.parse_world_bank([{"message": "error"}], 1)


def test_debt_from_bis(monkeypatch):
    text = "BORROWERS_CTY,TIME_PERIOD,OBS_VALUE\nIN,2026-Q1,83.4\nIN,2026-Q2,83.5\nUS,2026-Q2,115.4\n"
    monkeypatch.setattr(fx, "http_get", lambda url, **k: type("R", (), {"text": text}))
    assert fx.world_debt(dt.date(2026, 12, 22)) == {"debt": {"IND": {"value": 83.5, "period": "Apr-Jun 2026"}, "USA": {"value": 115.4, "period": "Apr-Jun 2026"}}}


def test_repo_history_fills_only_missing_months(monkeypatch):
    seen = {}
    monkeypatch.setattr(history, "read", lambda k: [{"period_end": "2026-11-19"}])
    monkeypatch.setattr(history, "backfill", lambda k, p: seen.setdefault(k, p) and len(p))
    monkeypatch.setattr(fx, "india_policy_rate", lambda: [("2026-10", 5.5), ("2026-11", 5.5)])
    assert extras.fill_repo_history() == 1
    assert seen["repo_rate"] == [("2026-10-31", 5.5, "Oct 2026", "bis")]


def test_policy_rates_from_bis():
    text = "FREQ,REF_AREA,TIME_PERIOD,OBS_VALUE\nM,IN,2026-11,5.75\nM,IN,2026-10,5.5\nM,US,2026-11,3.6\nM,CN,2026-11,NaN\n"
    assert fx.parse_bis(text) == {"IND": [("2026-10", 5.5), ("2026-11", 5.75)], "USA": [("2026-11", 3.6)]}
    with pytest.raises(FetchError):
        fx.parse_bis("REF_AREA,TIME_PERIOD,OBS_VALUE\nUS,2026-11,3.6\n")


def test_world_page_works_when_a_source_is_missing(monkeypatch):
    monthly = {"inflation": {c: {"value": 1.0, "period": "Nov 2026"} for c in ("IND", "CHN", "USA")}}
    monkeypatch.setattr(extras, "world", lambda: {"world_monthly": monthly, "world_bank": {}})
    page = tools.world_page()
    assert [m["key"] for m in page["measures"]] == ["inflation"]
    assert "Vietnam" in page["charts"][0]["note"]          # a missing country is named, not hidden
    monkeypatch.setattr(extras, "world", lambda: {})
    with pytest.raises(ValueError):
        tools.world_page()


def test_policy_rates_of_our_countries_are_the_ones_on_their_home_pages(tmp_path, monkeypatch):
    rates = {"policy_rate": {c: {"value": 5.25, "period": "Sep 2026"} for c in ("IND", "USA", "CAN", "CHN")}}
    for folder, key, value in (("", "repo_rate", 6.0), ("ca", "policy_rate", 2.75)):   # the US has no update run yet
        (tmp_path / "data" / folder).mkdir(parents=True, exist_ok=True)
        (tmp_path / "data" / folder / "latest.json").write_text(json.dumps({"readings": {key: {"value": value, "period_end": "2026-12-21"}}}))
    (tmp_path / "data" / "extras.json").write_text(json.dumps({"world_rates": rates}))
    monkeypatch.setattr(countries, "ROOT", tmp_path)
    got = extras.world()["world_rates"]["policy_rate"]
    assert got["IND"] == {"value": 6.0, "period": "Dec 2026"} and got["CAN"] == {"value": 2.75, "period": "Dec 2026"}
    assert got["USA"] == got["CHN"] == {"value": 5.25, "period": "Sep 2026"}


def test_every_state_has_its_own_place_on_the_map():
    codes = [c for c, _ in cfg.STATES.values()]
    assert len(codes) == len(set(codes)) == 36
    shapes = {{"or": "OD", "ct": "CG", "ut": "UK", "dn": "DD"}.get(i, i.upper()) for i in re.findall(r'id="([a-z]{2})"', (ROOT / "templates/assets/india.svg").read_text("utf8"))}
    assert set(codes) - shapes == {"LA"}      # the map is older than 2019: Ladakh is drawn as a round block (map3d.js, PIN)


def test_a_state_without_a_number_is_named(monkeypatch):
    values = {k: 5.0 for k in cfg.STATES if k != "Goa"}
    monkeypatch.setattr(extras, "load", lambda: {"states": {"values": values, "period": "Nov 2026", "period_end": "2026-11-30"}})
    page = tools.states_page({})
    assert page["missing"] == ["Goa"] and len(page["rows"]) == 35 and ["GA", "Goa", None] in page["map"]["states"]


@pytest.mark.parametrize("gdp, cpi, words", [
    (7.9, 6.17, "Growth is strong at 7.9%. Prices stand 0.17 points above RBI's band."),
    (5.5, 4.0, "Growth is moderate at 5.5%. Prices rise 4.00% a year, inside RBI's band of 2% to 6%."),
    (1.2, 1.5, "Growth is weak at 1.2%. Prices stand 0.50 points below RBI's band."),
    (-23.1, 7.22, "The economy is 23.1% smaller than a year ago. Prices stand 1.22 points above RBI's band."),
])
def test_the_sentence_under_the_headline_follows_the_numbers(gdp, cpi, words):
    assert cfg.lead({"gdp": {"value": gdp}, "cpi": {"value": cpi}}) == words


def test_the_globe_has_the_numbers_of_the_table(out):
    globe = json.loads((out / "assets" / "world.json").read_text("utf8"))
    text = (out / "world" / "index.html").read_text("utf8")
    assert len(globe["countries"]) == 7 and len(globe["measures"]) >= 5
    for m in globe["measures"]:
        assert m["name"] in text and all(c["t"] in text for c in m["cells"].values())


def test_the_site_asks_no_other_server_for_anything(out):
    """Fonts, scripts and maps are on the site itself, so a visit is not reported to anyone."""
    for f in [*out.rglob("*.html"), *(out / "assets").glob("*.css"), *(out / "assets").glob("*.js")]:
        body = f.read_text("utf8")
        loads = re.findall(r'(?:<script[^>]+src|<link[^>]+rel="(?:stylesheet|preload)"[^>]+href|<img[^>]+src)="(https?:[^"]+)"|url\(["\']?(https?:[^)"\']+)|fetch\(["\'](https?:[^"\']+)', body)
        assert not loads, (f.name, loads)


def test_unknown_state_name_stops_the_build(monkeypatch):
    monkeypatch.setattr(extras, "load", lambda: {"states": {"values": {"New State": 5.0}, "period": "Nov 2026", "period_end": "2026-11-30"}})
    with pytest.raises(ValueError, match="New State"):
        tools.states_page({})


def test_a_renamed_state_does_not_stop_the_site(tmp_path, monkeypatch):
    good = {"states": {"values": {"Goa": 5.0}, "period_end": "2026-10-31", "period": "Oct 2026"}, "breakdown": {"period_end": "2026-11-30"}}
    (tmp_path / "extras.json").write_text(json.dumps(good), "utf8")
    monkeypatch.setattr(countries, "data_dir", lambda: tmp_path)
    monkeypatch.setattr(fx, "state_cpi", lambda y, m: {"Goa Renamed": 5.1})
    monkeypatch.setattr(extras, "get_once", lambda *a: (_ for _ in ()).throw(FetchError("offline test")))
    monkeypatch.setattr(extras.rbi, "find_in_feed", lambda *a: None)
    log = []
    extras.refresh({"period_end": "2026-11-30", "period_label": "Nov 2026", "value": 6.17}, dt.date(2026, 12, 22), True, log)
    assert [x["outcome"] for x in log if x["group"] == "extra_cpi_states"] == ["error"]
    assert "Goa Renamed" in next(x["message"] for x in log if x["group"] == "extra_cpi_states")
    assert json.loads((tmp_path / "extras.json").read_text("utf8"))["states"] == good["states"]   # last good table kept


def test_the_site_is_in_english_only(out):
    """No link may lead to a page in another language that the reader cannot leave."""
    assert not (out / "hi").exists() and "/hi/" not in (out / "sitemap.xml").read_text("utf8")
    for p in out.rglob("*.html"):
        text = p.read_text("utf8")
        assert '<html lang="en">' in text and not re.search(r"[\u0900-\u097f]", text), p


# --------------------------------------------------------------------- built files
def test_every_internal_link_leads_somewhere(out):
    broken = []
    for page in out.rglob("*.html"):
        body = re.sub(r"<script\b.*?</script>", "", page.read_text("utf8"), flags=re.S)
        for link in re.findall(r'(?:href|src)="([^"#?]+)', body):
            if re.match(r"[a-z]+:|//", link):
                continue
            target = (page.parent / link).resolve()
            if not (target.is_file() or (target / "index.html").is_file()):
                broken.append(f"{page.relative_to(out)} -> {link}")
    # Reviews of earlier months are written once and stay on the live site; this fresh folder does not have them.
    assert not [b for b in broken if "reviews/20" not in b.split(" -> ")[1]], broken[:5]


def test_pages_say_nothing_outdated(out):
    text = " ".join(p.read_text("utf8") for p in out.rglob("*.html"))
    for old in ("HSBC", "Conference Board", "every 30 minutes", "pmi.spglobal", "November 22, 2026"):
        assert old.lower() not in text.lower(), old


def test_score_page_uses_the_same_score_as_the_home_page(out):
    s = SITE["score"]["score"]
    assert f"Health score {s} of 100" in (out / "index.html").read_text("utf8")
    assert "Experimental" in (out / "score" / "index.html").read_text("utf8")


def test_history_chart_needs_two_points():
    row = lambda d, v: {"period_end": d, "value": v, "period_label": d}  # noqa: E731
    assert pages.svg_chart([row("2026-01-31", 1)]) == ""
    assert pages.svg_chart([row("2026-01-31", 1), row("2026-02-28", 1)]).count("<circle") == 2


def test_an_old_review_gets_the_new_frame_and_keeps_every_word(tmp_path):
    folder = tmp_path / "reviews" / "2026-01"
    folder.mkdir(parents=True)
    words = '<p class="muted">Monthly review</p>\n    <h1>India\'s economy in January 2026: Recovery</h1>\n    <h3><a href="../../indicators/cpi/">CPI</a></h3><p>Prices rose 2.75% &amp; more.</p>'
    (folder / "index.html").write_text(f'''<!DOCTYPE html><html><head><title>India&#39;s economy in January 2026 | India Economic Health Monitor</title>
      <meta name="description" content="January 2026: Recovery." /><script src="../../assets/theme.js"></script></head><body><main class="wrap">\n{words}\n</main></body></html>''', "utf8")
    seen = []
    for _ in range(3):       # a later build must find the text again and change nothing
        build.build(tmp_path)
        page = (folder / "index.html").read_text("utf8")
        seen.append(page)
        assert words in page and page.count("Prices rose 2.75%") == 1 and page.count("<!--review-->") == 1
        assert "theme.js" not in page and "assets/site.css" in page and "<title>India&#39;s economy in January 2026 | " in page and 'content="January 2026: Recovery."' in page
    assert seen[0] == seen[1] == seen[2]
    (folder / "index.html").write_text("<p>damaged</p>", "utf8")
    with pytest.raises(build.BuildError, match="monthly review"):
        build.build(tmp_path)


# --------------------------------------------------------------------- states the site has not shown yet
def _site(**changes):
    return {**json.loads(json.dumps(SITE)), **changes}


NO_EVIDENCE = {"supports": [], "conflicts": [], "unknown": []}
SCENES = {
    "contraction with evidence against": dict(phaseKey="contraction", phaseHeadline="Contraction", evidence={**NO_EVIDENCE, "conflicts": SITE["evidence"]["supports"]}),
    "no risks at all": dict(risks=[], phaseHeadline="Expansion"),
    "no score because of missing data": dict(score={**SITE["score"], "score": None, "coverage": 55, "label": "Not enough data",
                                                    "groups": [{**g, "score": None, "coverage": 0} for g in SITE["score"]["groups"]],
                                                    "detail": [{**d, "input": None, "points": None, "why": "too old"} for d in SITE["score"]["detail"]]}),
    "nothing new this month": dict(monthly={**SITE["monthly"], "rows": [{**r, "isNew": False} for r in SITE["monthly"]["rows"]], "better": 0, "worse": 0, "revised": []}),
    "a revised number": dict(monthly={**SITE["monthly"], "revised": [{"name": "GDP", "period": "Q1 FY27", "from": "7.8%", "to": "7.6%"}]}),
    "no background numbers": dict(context=[]),
    "no evidence either way": dict(evidence=NO_EVIDENCE),
}


@pytest.mark.parametrize("name", SCENES)
def test_every_state_of_the_economy_can_be_shown(name, tmp_path, monkeypatch):
    load = build.load_json
    monkeypatch.setattr(build, "load_json", lambda f: _site(**SCENES[name]) if f == "site.json" else load(f))
    assert len(build.build(tmp_path)) > 25
    text = (tmp_path / "index.html").read_text("utf8")
    assert "None of 100" not in text and "None of 100" not in (tmp_path / "score" / "index.html").read_text("utf8")
