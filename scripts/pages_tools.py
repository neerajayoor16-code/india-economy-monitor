"""Pages where the reader does something: compare, time machine, calculators, score, world, states, downloads,
plus the news feed and the release calendar file.

Plain-English summary: each function below collects the numbers one page needs from data/ and returns them.
pages.py writes the files. No number is typed here by hand, except the example amounts in the calculators and the
dates of well-known events.
"""
from __future__ import annotations

import csv
import datetime as dt
import io
import json
import shutil
from email.utils import format_datetime
from pathlib import Path
from xml.sax.saxutils import escape

import countries
import extras
import history
import score
import series
from countries import cfg


def tools_data() -> dict:
    cat, short = series.catalog()
    used = {tag for s in cat for _, tag in s["sources"]}
    return {"catalog": cat, "short": short, "sources": {k: v for k, v in history.SOURCES.items() if k in used}}


# --------------------------------------------------------------------------- home page


def home_chart(catalog: list[dict]) -> list[dict]:
    by = {s["key"]: s for s in catalog}
    return [{k: by[key][k] for k in ("key", "name", "unit", "digits", "freq", "points", "refs")} for key in cfg.HOME_CHART if key in by]


# --------------------------------------------------------------------------- calculators
# --------------------------------------------------------------------------- score


def score_page(site: dict, names: dict, readings: dict) -> dict:
    s, b = site["score"], score.backtest(history.read)
    mon = lambda m: dt.datetime.strptime(m, "%Y-%m").strftime("%b %Y")  # noqa: E731
    model, detail = [], []
    for d in s["detail"]:
        k = d["key"]
        m = {"key": k, "name": names[k], "weight": d["weight"], "input": d["input"], "scale": cfg.ANCHORS[k],
             "unit": "" if k in cfg.INDEX_KEYS else "%", "slider": k in cfg.SLIDERS}
        if k == cfg.POLICY and d["input"] is not None:
            m |= {"nominal": readings[k]["value"], "range": cfg.POLICY_RANGE}
        m["name"] = cfg.SCORE_NAMES.get(k, m["name"])
        model.append(m)
        detail.append({**d, "name": names[k], "scale": ", ".join(f"{x:g}: {y}" for x, y in cfg.ANCHORS[k])})
    for e in b["events"]:
        e["period"] = f"{mon(e['from'])} to {mon(e['to'])}"
    bands = [{"from": e["from"] + "-01", "to": e["to"] + "-28", "label": e["name"]} for e in b["events"]]
    if b["passedEvents"]:
        found = "In the test below it picked out past bad periods well, " + ("and it said something about later growth. Even so, d" if b["passedLead"] else "but it did not predict later growth. D")
    else:
        found = f"In the test below it missed {b['expected'] - b['caught']} of {b['expected']} known bad periods" + (". D" if b["passedLead"] else ", and it did not predict later growth. D")
    return {"verdict": found + "o not read it as a forecast.", "label": "Experimental." if b["passedEvents"] else "Experimental, and it failed its test.", "s": s, "b": b, "model": model, "detail": detail, "bands": bands, "bt_first": mon(b["first"]), "bt_last": mon(b["last"]),
            "bt_series": [[m + "-28", v] for m, v in b["series"]], "min_coverage": score.MIN_COVERAGE}


# --------------------------------------------------------------------------- world
COUNTRIES = [("IND", "India"), ("CHN", "China"), ("IDN", "Indonesia"), ("VNM", "Vietnam"), ("BRA", "Brazil"), ("USA", "United States"), ("CAN", "Canada")]
MEASURES = [  # (key, block in extras.json, name, how it is defined, how to print it)
    ("gdp_growth", "world_monthly", "GDP growth, latest quarter", "Against the same quarter a year earlier, seasonal effects removed. OECD", "{:.1f}%"),
    ("gdp_growth_year", "world_bank", "GDP growth, full year", "World Bank", "{:.1f}%"),
    ("inflation", "world_monthly", "Inflation, latest month", "Consumer prices against a year earlier. OECD", "{:.1f}%"),
    ("inflation_year", "world_bank", "Inflation, full year", "Consumer prices, yearly average. World Bank", "{:.1f}%"),
    ("policy_rate", "world_rates", "Central bank rate", "Bank for International Settlements; India, the US and Canada from their central banks", "{:.2f}%"),
    ("unemployment", "world_bank", "Unemployment", "Share of people who want work, modelled by the International Labour Organization. World Bank", "{:.1f}%"),
    ("debt", "world_debt", "Government debt", "What all levels of government owe, as a share of GDP. Bank for International Settlements", "{:.0f}%"),
    ("gdp_per_person", "world_bank", "GDP per person", "In US dollars of that year. World Bank", "US$ {:,.0f}"),
]
WORLD_SOURCES = {
    "world_monthly": ("OECD Data Explorer (G20 prices and quarterly growth)", "https://data-explorer.oecd.org/"),
    "world_bank": ("World Bank, World Development Indicators", "https://data.worldbank.org/"),
    "world_rates": ("Bank for International Settlements, central bank policy rates", "https://data.bis.org/topics/CBPOL"),
    "world_debt": ("Bank for International Settlements, credit to general government", "https://data.bis.org/topics/TOTAL_CREDIT"),
}


def world_page(home_code: str | None = None) -> dict:
    """home_code: the country that stands first and must be in every row; the active one if left out."""
    here = home_code or cfg.CODE
    ex, measures, charts, sources = extras.world(), [], [], []
    home = [c for c in COUNTRIES if c[0] == here] + [c for c in COUNTRIES if c[0] != here]
    for key, block, name, how, fmt in MEASURES:
        cells = (ex.get(block) or {}).get(key) or {}
        if len(cells) < 3 or here not in cells:   # a row that is mostly empty, or without this country, says nothing
            continue
        measures.append({"key": key, "name": name, "how": how,
                         "cells": {c: {"text": fmt.format(v["value"]), "period": v["period"], "value": v["value"]} for c, v in cells.items()}})
        if WORLD_SOURCES[block] not in sources:
            sources.append(WORLD_SOURCES[block])
    if not measures:
        raise ValueError("data/extras.json has no country numbers; run scripts/update.py once")
    for m in [m for m in measures if m["key"] in ("gdp_growth", "inflation", "gdp_per_person", "debt")]:
        top = max(max(c["value"] for c in m["cells"].values()), 0.01)
        rows = sorted(({"code": c, "name": n, **m["cells"][c], "width": round(max(m["cells"][c]["value"], 0) / top * 100)}
                       for c, n in COUNTRIES if c in m["cells"]), key=lambda r: -r["value"])
        left_out = [n for c, n in COUNTRIES if c not in m["cells"]]
        charts.append({"name": m["name"], "rows": rows, "note": m["how"] + (f". No data for {', '.join(left_out)}" if left_out else "") + "."})
    return {"home": here, "countries": [{"code": c, "name": n} for c, n in home], "measures": measures, "charts": charts, "sources": sources}


def world_json() -> str:
    """The same numbers as the table on the world page, for the globe. All dashboards share this file, so it is the same
    no matter which country is being built."""
    w = world_page("IND")
    return json.dumps({"countries": w["countries"], "measures": [
        {"key": m["key"], "name": m["name"], "cells": {c: {"v": x["value"], "t": x["text"], "p": x["period"]} for c, x in m["cells"].items()}}
        for m in w["measures"]]}, ensure_ascii=False, separators=(",", ":"))


# --------------------------------------------------------------------------- states


def states_page(readings: dict) -> dict:
    st = extras.load().get("states")
    if not st:
        raise ValueError(f"{countries.data_dir()}/extras.json has no numbers for states; run scripts/update.py once")
    unknown = set(st["values"]) - set(cfg.STATES)
    if unknown:
        raise ValueError(f"the source uses a state name this site does not know: {sorted(unknown)}")
    p = cfg.PLACES
    nation = next(r["value"] for r in history.read(p["key"]) if r["period_end"] == st["period_end"])
    rows = sorted(({"name": cfg.STATES[k][1], "value": v} for k, v in st["values"].items()), key=lambda r: -r["value"])
    values = [[code, plain, st["values"].get(name)] for name, (code, plain) in cfg.STATES.items()]
    return {"rows": rows, "nation": nation, "digits": p["digits"], "period": st["period"], "missing": [plain for _, plain, v in values if v is None],
            "map": {"period": st["period"], "nation": nation, "states": values, **{k: p[k] for k in ("digits", "bins", "range", "text")}}}


# --------------------------------------------------------------------------- downloads, feed, calendar
def write_downloads(out: Path, indicators: list[dict]) -> list[dict]:
    folder = out / "data"
    folder.mkdir(parents=True, exist_ok=True)
    files = []
    for key, (name, *_rest) in cfg.SERIES.items():
        rows = history.read(key)
        if key in cfg.NOT_OFFERED or len(rows) < 2:
            continue
        shutil.copyfile(history.path(key), folder / f"{key}.csv")
        files.append({"name": name, "file": f"{key}.csv", "rows": len(rows), "first": rows[0]["period_label"], "last": rows[-1]["period_label"],
                      "sources": list(dict.fromkeys(history.SOURCES[r["source"]].split(". ")[0].split(", which")[0] for r in rows))})
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["indicator", "value", "period", "signal", "source", "source_url"])
    for i in indicators:
        if i["key"] not in cfg.NOT_OFFERED:
            w.writerow([i["name"], i["value"], i["period"], i["signalLabel"], i["officialSource"], i["sourceUrl"]])
    (folder / "latest.csv").write_text(buf.getvalue(), "utf8")
    return files


def feed_xml(conf: dict, names: dict) -> str:
    p = countries.data_dir() / "changes.json"
    items = [c for c in (json.loads(p.read_text("utf8")) if p.exists() else []) if c["indicator"] in names and c["from"] != c["to"]
             and c["indicator"] not in cfg.NOT_NEWS]
    out = ['<?xml version="1.0" encoding="UTF-8"?>', '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>',
           f"<title>{escape(conf['site_name'])}: new official numbers</title>", f"<link>{conf['base_url']}/</link>",
           f'<atom:link href="{conf["base_url"]}/feed.xml" rel="self" type="application/rss+xml"/>',
           f"<description>One entry each time an official number changes.</description><language>{cfg.T['feed_language']}</language>"]
    for c in items[:40]:
        name, when = names[c["indicator"]], dt.datetime.fromisoformat(c["time"])
        if c["kind"].startswith("revised"):
            title, text = f"{name}: {c['kind']} to {c['to']}", f"The official source changed this number from {c['from']} to {c['to']}."
        else:
            title, text = f"{name}: {c['to']} ({c.get('period', '')})", f"Before: {c['from'] or 'no value'}."
        url = f"{conf['base_url']}/indicators/{c['indicator']}/"
        out.append(f"<item><title>{escape(title)}</title><link>{url}</link><description>{escape(text)}</description>"
                   f"<pubDate>{format_datetime(when)}</pubDate><guid isPermaLink=\"false\">{c['indicator']}-{c['time']}-{escape(str(c['to']))}</guid></item>")
    return "\n".join(out + ["</channel></rss>"]) + "\n"


def calendar_ics(conf: dict, today: dt.date) -> str:
    def esc(t):
        return t.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")

    def fold(line):  # the format allows 75 bytes a line
        raw, parts = line.encode("utf8"), []
        while len(raw) > 73:
            cut = 73
            while raw[cut] & 0xC0 == 0x80:
                cut -= 1
            parts.append(raw[:cut].decode("utf8"))
            raw = raw[cut:]
        return "\r\n ".join(parts + [raw.decode("utf8")])
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", f"PRODID:-//{cfg.T['calendar_id']}//Release calendar//EN", "CALSCALE:GREGORIAN",
             f"X-WR-CALNAME:{cfg.NAME} economic releases"]
    for e in extras.calendar()["events"]:
        start, end = dt.date.fromisoformat(e["start"]), dt.date.fromisoformat(e["end"])
        if end < today - dt.timedelta(days=30):
            continue
        slug = "".join(ch if ch.isalnum() else "-" for ch in e["title"].lower())
        lines += ["BEGIN:VEVENT", f"UID:{e['start']}-{slug}@india-economy-monitor", f"DTSTAMP:{start:%Y%m%d}T000000Z",
                  f"DTSTART;VALUE=DATE:{start:%Y%m%d}", f"DTEND;VALUE=DATE:{end + dt.timedelta(days=1):%Y%m%d}",
                  f"SUMMARY:{esc(e['title'])}", f"DESCRIPTION:{esc(e['desc'])} {esc(conf['base_url'])}/", "END:VEVENT"]
    return "\r\n".join(fold(x) for x in lines + ["END:VCALENDAR"]) + "\r\n"
