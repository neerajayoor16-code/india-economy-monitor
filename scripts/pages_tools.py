"""Pages where the reader does something: compare, time machine, calculators, score, world, states, downloads, Hindi,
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

import extras
import history
import rules
import score
import series

EVENTS = [  # head: the headline in the time machine; every number next to it comes from the saved data
    {"name": "2008 crisis", "month": "2008-12", "head": "The world crisis reaches India", "title": "Global financial crisis, 2008",
     "text": "Lehman Brothers, a large US bank, failed on 15 September 2008. World trade and lending fell sharply in the months after."},
    {"name": "2016 demonetisation", "month": "2016-11", "head": "Old notes stop, and the numbers hardly move", "title": "Demonetisation, 2016",
     "text": "On 8 November 2016 the government announced that Rs. 500 and Rs. 1,000 notes would stop being legal tender at midnight. Cash was short for weeks. Official numbers show little of this, because they catch small cash businesses late or not at all."},
    {"name": "2017 GST", "month": "2017-07", "head": "One tax replaces many", "title": "GST starts, 2017",
     "text": "On 1 July 2017 the Goods and Services Tax replaced many central and state taxes. Many firms sold off stock before the change, so the monthly numbers around it jump."},
    {"name": "2020 lockdown", "month": "2020-04", "head": "The lockdown stops the machines", "title": "COVID-19 lockdown, 2020",
     "text": "A nationwide lockdown started on 25 March 2020. Most factories and shops were closed in April. MoSPI could not visit shops, so it estimated part of the April and May price numbers."},
    {"name": "2022 inflation surge", "month": "2022-04", "head": "Oil and food prices surge", "title": "Inflation surge, 2022",
     "text": "Oil and food prices rose after Russia invaded Ukraine in February 2022. Retail inflation reached 7.79% in April 2022, the highest in about eight years. RBI raised the repo rate in May 2022."},
]
PERSONAS = [("salaried", "I earn a salary"), ("loan", "I have a home loan"), ("student", "I am a student or parent"),
            ("business", "I run a small business"), ("retiree", "I am retired"), ("investor", "I save or invest")]
EXAMPLE_SPEND = {  # starting amounts in the basket calculator; examples, not averages
    "Food and beverages": 12000, "Paan, tobacco and intoxicants": 0, "Clothing and footwear": 2000,
    "Housing, water, electricity, gas and other fuels": 9000, "Furnishings, household equipment and routine household maintenance": 1500,
    "Health": 1500, "Transport": 4000, "Information and communication": 1200, "Recreation, sport and culture": 800,
    "Education services": 4000, "Restaurants and accommodation services": 3000,
    "Personal care, social protection and miscellaneous goods and services": 1500,
}


def tools_data() -> dict:
    cat, short = series.catalog()
    used = {tag for s in cat for _, tag in s["sources"]}
    return {"catalog": cat, "short": short, "sources": {k: v for k, v in history.SOURCES.items() if k in used}}


# --------------------------------------------------------------------------- home page
HOME_CHART = ["cpi", "gdp", "iip", "oecd_cli"]


def lead(readings: dict) -> str:
    """The sentence under the headline: how fast the economy grows, and where prices stand against RBI's 2% to 6% band."""
    g, c = readings["gdp"]["value"], readings["cpi"]["value"]
    word = {rules.GOOD: "strong", rules.WATCH: "moderate", rules.WARN: "weak"}[rules.signal_for("gdp", readings["gdp"], readings)[0]]
    growth = f"The economy is {abs(g):.1f}% smaller than a year ago." if g < 0 else f"Growth is {word} at {g:.1f}%."
    gap = round(c - 6, 2) if c > 6 else round(2 - c, 2) if c < 2 else 0
    prices = f"Prices stand {gap:.2f} points {'above' if c > 6 else 'below'} RBI's band." if gap else f"Prices rise {c:.2f}% a year, inside RBI's band of 2% to 6%."
    return f"{growth} {prices}"


def home_chart(catalog: list[dict]) -> list[dict]:
    by = {s["key"]: s for s in catalog}
    return [{k: by[key][k] for k in ("key", "name", "unit", "digits", "freq", "points", "refs")} for key in HOME_CHART if key in by]


# --------------------------------------------------------------------------- calculators
def facts(readings: dict, site: dict) -> dict:
    b = extras.load().get("breakdown")
    if not b:
        raise ValueError("data/extras.json has no inflation categories; run scripts/update.py once")
    unknown = set(b["divisions"]) - set(EXAMPLE_SPEND)
    if unknown:
        raise ValueError(f"new inflation categories without an example amount: {sorted(unknown)}")
    repo = next(r for r in site["monthly"]["rows"] if r["key"] == "repo_rate")
    try:
        change = round(float(repo["latest"].rstrip("%")) - float(repo["previous"].rstrip("%")), 2)
    except ValueError:
        change = 0
    return {
        "cpi": readings["cpi"]["value"], "cpi_when": readings["cpi"]["period_label"],
        "wpi": readings["wpi"]["value"], "wpi_when": readings["wpi"]["period_label"],
        "repo": f"{readings['repo_rate']['value']:.2f}", "repo_when": readings["repo_rate"]["period_label"], "repo_change": change or 0.25,
        "unemployment": readings["unemployment"]["value"], "unemployment_when": readings["unemployment"]["period_label"],
        "education": b["divisions"]["Education services"], "categories_when": b["period"],
        "categories": [{"name": k, "rate": v, "example": EXAMPLE_SPEND[k]} for k, v in b["divisions"].items()],
    }


# --------------------------------------------------------------------------- score
SLIDERS = {"gdp", "cpi", "wpi", "unemployment", "iip", "bank_credit", "gst", "repo_rate"}


def score_page(site: dict, names: dict, readings: dict) -> dict:
    s, b = site["score"], score.backtest(history.read)
    mon = lambda m: dt.datetime.strptime(m, "%Y-%m").strftime("%b %Y")  # noqa: E731
    model, detail = [], []
    for d in s["detail"]:
        k = d["key"]
        m = {"key": k, "name": names[k], "weight": d["weight"], "input": d["input"], "scale": score.ANCHORS[k],
             "unit": "" if k in ("oecd_cli", "consumer_confidence", "industrial_outlook") else "%", "slider": k in SLIDERS}
        if k == "repo_rate" and d["input"] is not None:
            m |= {"nominal": readings["repo_rate"]["value"], "range": [3, 10]}
        if k == "gst":
            m["name"] = "GST collections growth"
        model.append(m)
        detail.append({**d, "name": names[k], "scale": ", ".join(f"{x:g}: {y}" for x, y in score.ANCHORS[k])})
    for e in b["events"]:
        e["period"] = f"{mon(e['from'])} to {mon(e['to'])}"
    bands = [{"from": e["from"] + "-01", "to": e["to"] + "-28", "label": e["name"]} for e in b["events"]]
    return {"s": s, "b": b, "model": model, "detail": detail, "bands": bands, "bt_first": mon(b["first"]), "bt_last": mon(b["last"]),
            "bt_series": [[m + "-28", v] for m, v in b["series"]], "min_coverage": score.MIN_COVERAGE}


# --------------------------------------------------------------------------- world
COUNTRIES = [("IND", "India"), ("CHN", "China"), ("IDN", "Indonesia"), ("VNM", "Vietnam"), ("BRA", "Brazil"), ("USA", "United States")]
MEASURES = [  # (key, block in extras.json, name, how it is defined, how to print it)
    ("gdp_growth", "world_monthly", "GDP growth, latest quarter", "Against the same quarter a year earlier, seasonal effects removed. OECD", "{:.1f}%"),
    ("gdp_growth_year", "world_bank", "GDP growth, full year", "World Bank", "{:.1f}%"),
    ("inflation", "world_monthly", "Inflation, latest month", "Consumer prices against a year earlier. OECD", "{:.1f}%"),
    ("inflation_year", "world_bank", "Inflation, full year", "Consumer prices, yearly average. World Bank", "{:.1f}%"),
    ("policy_rate", "world_rates", "Central bank rate", "Bank for International Settlements; India from RBI", "{:.2f}%"),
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


def world_page(readings: dict) -> dict:
    ex, measures, charts, sources = extras.load(), [], [], []
    repo = readings.get("repo_rate")
    if repo and (ex.get("world_rates") or {}).get("policy_rate", {}).get("IND"):
        # BIS is some months late for India. Our own RBI reading is the same rate, and newer.
        ex["world_rates"]["policy_rate"]["IND"] = {"value": repo["value"], "period": dt.date.fromisoformat(repo["period_end"]).strftime("%b %Y")}
    for key, block, name, how, fmt in MEASURES:
        cells = (ex.get(block) or {}).get(key) or {}
        if len(cells) < 3 or "IND" not in cells:   # a row that is mostly empty, or without India, says nothing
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
    return {"countries": [{"code": c, "name": n} for c, n in COUNTRIES], "measures": measures, "charts": charts, "sources": sources}


def world_json(readings: dict) -> str:
    """The same numbers as the table on the world page, for the globe."""
    w = world_page(readings)
    return json.dumps({"countries": w["countries"], "measures": [
        {"key": m["key"], "name": m["name"], "cells": {c: {"v": x["value"], "t": x["text"], "p": x["period"]} for c, x in m["cells"].items()}}
        for m in w["measures"]]}, ensure_ascii=False, separators=(",", ":"))


# --------------------------------------------------------------------------- states
STATES = {  # MoSPI name: (code on the map, plain name)
    "Jammu And Kashmir": ("JK", "Jammu and Kashmir"), "Ladakh": ("LA", "Ladakh"), "Punjab": ("PB", "Punjab"), "Chandigarh": ("CH", "Chandigarh"),
    "Himachal Pradesh": ("HP", "Himachal Pradesh"), "Uttarakhand": ("UK", "Uttarakhand"), "Rajasthan": ("RJ", "Rajasthan"),
    "Haryana": ("HR", "Haryana"), "NCT of Delhi": ("DL", "Delhi"), "Uttar Pradesh": ("UP", "Uttar Pradesh"), "Bihar": ("BR", "Bihar"),
    "Sikkim": ("SK", "Sikkim"), "Assam": ("AS", "Assam"), "Arunachal Pradesh": ("AR", "Arunachal Pradesh"), "Gujarat": ("GJ", "Gujarat"),
    "Madhya Pradesh": ("MP", "Madhya Pradesh"), "Chhattisgarh": ("CG", "Chhattisgarh"), "Jharkhand": ("JH", "Jharkhand"),
    "West Bengal": ("WB", "West Bengal"), "Meghalaya": ("ML", "Meghalaya"), "Nagaland": ("NL", "Nagaland"),
    "The Dadra And Nagar Haveli And Daman And Diu": ("DD", "Dadra and Nagar Haveli and Daman and Diu"), "Maharashtra": ("MH", "Maharashtra"),
    "Telangana": ("TG", "Telangana"), "Odisha": ("OD", "Odisha"), "Tripura": ("TR", "Tripura"), "Manipur": ("MN", "Manipur"), "Goa": ("GA", "Goa"),
    "Karnataka": ("KA", "Karnataka"), "Andhra Pradesh": ("AP", "Andhra Pradesh"), "Mizoram": ("MZ", "Mizoram"),
    "Lakshadweep": ("LD", "Lakshadweep"), "Kerala": ("KL", "Kerala"), "Tamil Nadu": ("TN", "Tamil Nadu"), "Puducherry": ("PY", "Puducherry"),
    "Andaman And Nicobar Islands": ("AN", "Andaman and Nicobar Islands"),
}


def states_page(readings: dict) -> dict:
    st = extras.load().get("states")
    if not st:
        raise ValueError("data/extras.json has no state inflation; run scripts/update.py once")
    unknown = set(st["values"]) - set(STATES)
    if unknown:
        raise ValueError(f"MoSPI uses a state name this site does not know: {sorted(unknown)}")
    india = next(r["value"] for r in history.read("cpi") if r["period_end"] == st["period_end"])
    rows = sorted(({"name": STATES[k][1], "value": v} for k, v in st["values"].items()), key=lambda r: -r["value"])
    values = [[code, plain, st["values"].get(name)] for name, (code, plain) in STATES.items()]
    return {"rows": rows, "india": india, "period": st["period"], "missing": [plain for _, plain, v in values if v is None],
            "map": {"period": st["period"], "india": india, "states": values}}


# --------------------------------------------------------------------------- downloads, feed, calendar
def write_downloads(out: Path, indicators: list[dict]) -> list[dict]:
    folder = out / "data"
    folder.mkdir(parents=True, exist_ok=True)
    files = []
    for key, (name, *_rest) in series.SERIES.items():
        rows = history.read(key)
        if key in series.NOT_OFFERED or len(rows) < 2:
            continue
        shutil.copyfile(history.path(key), folder / f"{key}.csv")
        files.append({"name": name, "file": f"{key}.csv", "rows": len(rows), "first": rows[0]["period_label"], "last": rows[-1]["period_label"],
                      "sources": list(dict.fromkeys(history.SOURCES[r["source"]].split(". ")[0].split(", which")[0] for r in rows))})
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["indicator", "value", "period", "signal", "source", "source_url"])
    for i in indicators:
        if i["key"] not in series.NOT_OFFERED:
            w.writerow([i["name"], i["value"], i["period"], i["signalLabel"], i["officialSource"], i["sourceUrl"]])
    (folder / "latest.csv").write_text(buf.getvalue(), "utf8")
    return files


def feed_xml(cfg: dict, names: dict) -> str:
    p = extras.DATA / "changes.json"
    items = [c for c in (json.loads(p.read_text("utf8")) if p.exists() else []) if c["indicator"] in names and c["from"] != c["to"]
             and c["indicator"] not in ("nifty", "yield_spread", "oecd_cli")]
    out = ['<?xml version="1.0" encoding="UTF-8"?>', '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>',
           f"<title>{escape(cfg['site_name'])}: new official numbers</title>", f"<link>{cfg['base_url']}/</link>",
           f'<atom:link href="{cfg["base_url"]}/feed.xml" rel="self" type="application/rss+xml"/>',
           "<description>One entry each time an official number changes.</description><language>en-in</language>"]
    for c in items[:40]:
        name, when = names[c["indicator"]], dt.datetime.fromisoformat(c["time"])
        if c["kind"].startswith("revised"):
            title, text = f"{name}: {c['kind']} to {c['to']}", f"The official source changed this number from {c['from']} to {c['to']}."
        else:
            title, text = f"{name}: {c['to']} ({c.get('period', '')})", f"Before: {c['from'] or 'no value'}."
        url = f"{cfg['base_url']}/indicators/{c['indicator']}/"
        out.append(f"<item><title>{escape(title)}</title><link>{url}</link><description>{escape(text)}</description>"
                   f"<pubDate>{format_datetime(when)}</pubDate><guid isPermaLink=\"false\">{c['indicator']}-{c['time']}-{escape(str(c['to']))}</guid></item>")
    return "\n".join(out + ["</channel></rss>"]) + "\n"


def calendar_ics(cfg: dict, today: dt.date) -> str:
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
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//India Economic Health Monitor//Release calendar//EN", "CALSCALE:GREGORIAN",
             "X-WR-CALNAME:India economic releases"]
    for e in extras.calendar()["events"]:
        start, end = dt.date.fromisoformat(e["start"]), dt.date.fromisoformat(e["end"])
        if end < today - dt.timedelta(days=30):
            continue
        slug = "".join(ch if ch.isalnum() else "-" for ch in e["title"].lower())
        lines += ["BEGIN:VEVENT", f"UID:{e['start']}-{slug}@india-economy-monitor", f"DTSTAMP:{start:%Y%m%d}T000000Z",
                  f"DTSTART;VALUE=DATE:{start:%Y%m%d}", f"DTEND;VALUE=DATE:{end + dt.timedelta(days=1):%Y%m%d}",
                  f"SUMMARY:{esc(e['title'])}", f"DESCRIPTION:{esc(e['desc'])} {esc(cfg['base_url'])}/", "END:VEVENT"]
    return "\r\n".join(fold(x) for x in lines + ["END:VCALENDAR"]) + "\r\n"


# --------------------------------------------------------------------------- Hindi (needs a check by a Hindi editor)
HI_NAMES = {
    "cpi": ("खुदरा महंगाई (CPI)", "घर के सामान के दाम एक साल में कितने बढ़े"), "wpi": ("थोक महंगाई (WPI)", "थोक बाज़ार के दाम एक साल में कितने बढ़े"),
    "unemployment": ("बेरोज़गारी दर (PLFS)", "काम चाहने वालों में कितने लोगों के पास काम नहीं है"), "bank_credit": ("बैंक कर्ज़ की वृद्धि", "बैंकों का दिया कर्ज़ एक साल में कितना बढ़ा"),
    "repo_rate": ("रेपो दर (RBI)", "जिस दर पर RBI बैंकों को उधार देता है"), "core_industries": ("मुख्य उद्योग", "कोयला, बिजली, सीमेंट, स्टील जैसे उद्योगों का उत्पादन"),
    "iip": ("औद्योगिक उत्पादन (IIP)", "कारखानों, खदानों और बिजलीघरों का उत्पादन"), "rail_freight": ("रेल माल ढुलाई", "रेल से ढोया गया माल"),
    "gst": ("GST वसूली", "सरकार को GST से मिली रकम"), "vehicles": ("यात्री वाहनों की बिक्री", "कार जैसी गाड़ियों की बिक्री"),
    "gdp": ("GDP वृद्धि", "देश की कुल कमाई कितनी तेज़ी से बढ़ी"), "nifty": ("निफ्टी 50 (शेयर बाज़ार)", "50 बड़ी कंपनियों के शेयरों का सूचकांक"),
    "yield_spread": ("बॉन्ड यील्ड का अंतर", "10 साल के सरकारी बॉन्ड और रेपो दर का अंतर"), "consumer_confidence": ("उपभोक्ता भरोसा (RBI)", "परिवारों को अगले साल से कितनी उम्मीद है"),
    "industrial_outlook": ("कंपनियों की उम्मीद (RBI)", "कंपनियाँ अगली तिमाही से क्या उम्मीद करती हैं"), "oecd_cli": ("OECD अग्रणी सूचकांक", "अर्थव्यवस्था के अगले मोड़ का संकेत"),
}
HI_SIGNAL = {"good": "अच्छा", "watch": "नज़र रखें", "warn": "चेतावनी", "nodata": "पर्याप्त आँकड़े नहीं"}
HI_PHASE = {
    "Late-stage expansion": ("तेज़ी का आख़िरी दौर", "विकास अब भी तेज़ है, लेकिन दाम या कर्ज़ बहुत तेज़ी से बढ़ रहे हैं।"),
    "Expansion": ("तेज़ी", "अर्थव्यवस्था सामान्य से ऊपर है और आगे बढ़ रही है।"), "Slowdown": ("सुस्ती", "अर्थव्यवस्था सामान्य से ऊपर है, लेकिन रफ़्तार घट रही है।"),
    "Contraction": ("मंदी", "अर्थव्यवस्था सामान्य से नीचे है और कमज़ोर हो रही है।"), "Recovery": ("सुधार", "अर्थव्यवस्था सामान्य से नीचे है, लेकिन सुधर रही है।"),
}
HI_RISK = {"inflation_up": "बढ़ती महंगाई", "inflation_down": "दामों में कमज़ोरी", "credit_hot": "कर्ज़ की बहुत तेज़ वृद्धि", "credit_slow": "कर्ज़ की धीमी वृद्धि",
           "demand_weak": "कमज़ोर माँग", "jobs": "रोज़गार में गिरावट"}


def hindi_page(site: dict, indicators: list[dict]) -> dict:
    if site["phaseHeadline"] not in HI_PHASE:
        raise ValueError(f"no Hindi text for the phase {site['phaseHeadline']!r}")
    p = HI_PHASE[site["phaseHeadline"]]
    return {"phase_hi": p[0], "phase_text_hi": p[1], "risks_hi": [HI_RISK[r["key"]] for r in site["risks"]],
            "rows": [{"name": HI_NAMES[i["key"]][0], "meaning": HI_NAMES[i["key"]][1], "value": i["value"], "period": i["period"],
                      "signal": i["signal"], "label": HI_SIGNAL[i["signal"]]} for i in indicators]}
