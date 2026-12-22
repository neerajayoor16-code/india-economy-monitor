"""Extra official numbers that do NOT decide any signal, the phase or the score.

Plain-English summary
---------------------
cpi_breakdown()   India's inflation by spending category, rural, urban and food (MoSPI), for one month
state_cpi()       the same month's inflation for every state and union territory (MoSPI)
market_context()  rupee per US dollar (RBI home page) and foreign exchange reserves (RBI weekly supplement)
oecd_series()     long monthly series from OECD: rupee, 10-year bond yield, share prices, exports
world_monthly()   inflation, quarterly GDP growth and overnight interest rates for India and other countries (OECD)
"""
from __future__ import annotations

import concurrent.futures as cf
import csv
import datetime as dt
import io
import re

from . import mospi, rbi
from .common import MONTH_NUM, FetchError, get_once, html_lines, http_get, month_end, to_float

OECD = "https://sdmx.oecd.org/public/rest/data/"
FINMARK = "OECD.SDD.STES,DSD_STES@DF_FINMARK"


# --------------------------------------------------------------------------- inflation details
def parse_breakdown(rows: list[dict]) -> dict:
    """{'divisions': {name: inflation}, 'food':, 'rural':, 'urban':, 'headline':} for All India."""
    div, sector = {}, {}
    for r in rows:
        if r.get("state") != "All India" or r.get("group"):
            continue
        v = to_float(r["inflation"], f"CPI {r['division']}")
        if r["division"] == "CPI (General)":
            sector[r["sector"]] = v
        elif r["sector"] == "Combined":
            div[r["division"]] = v
    if set(sector) != {"Rural", "Urban", "Combined"} or len(div) != 12:
        raise FetchError(f"CPI details: expected 3 sectors and 12 spending categories, found {sorted(sector)} and {len(div)}")
    food = [k for k in div if k.lower().startswith("food")]
    if len(food) != 1:
        raise FetchError(f"CPI details: food category not found in {sorted(div)}")
    return {"divisions": div, "food": div[food[0]], "rural": sector["Rural"], "urban": sector["Urban"], "headline": sector["Combined"]}


def cpi_breakdown(year: int, month: int) -> dict:
    rows = mospi._get("/api/cpi/getCPIData", base_year="2024", series="Current", year=str(year), month_code=str(month),
                      state_code=1, limit=100)["data"]
    return parse_breakdown(rows)


def state_cpi(year: int, month: int) -> dict[str, float]:
    filters = mospi._get("/api/cpi/getCpiFilterByLevelAndBaseYear", base_year="2024", level="Group", series_code="Current")["data"]
    states = [(s["state_code"], s["state_name"]) for s in filters[0]["state"] if s["state_name"] != "All India"]
    if not 30 <= len(states) <= 45:
        raise FetchError(f"State CPI: {len(states)} states listed, expected about 36")

    def one(item):
        code, name = item
        rows = mospi._get("/api/cpi/getCPIData", base_year="2024", series="Current", year=str(year), month_code=str(month),
                          state_code=code, sector_code=3, limit=10)["data"]
        hit = [r for r in rows if r.get("state") == name and r.get("division") == "CPI (General)" and not r.get("group")
               and r.get("sector") == "Combined"]
        return name, (to_float(hit[0]["inflation"], f"{name} CPI") if len(hit) == 1 and hit[0].get("inflation") else None)
    with cf.ThreadPoolExecutor(3) as ex:
        got = dict(ex.map(one, states))
    missing = [k for k, v in got.items() if v is None]
    if len(missing) > 4:
        raise FetchError(f"State CPI: no figure for {len(missing)} states: {missing[:6]}")
    return {k: v for k, v in got.items() if v is not None}


# --------------------------------------------------------------------------- rupee and reserves
def parse_usd_inr(page: str) -> tuple[str, float, str]:
    """(date, rupees per dollar, label) from RBI's home page."""
    lines = html_lines(page)
    text, j = rbi._value_after(lines, "INR / 1 USD", "rupee reference rate")
    v = to_float(text, "rupees per dollar")
    if not 40 <= v <= 200:
        raise FetchError(f"rupees per dollar {v} is not plausible")
    when = next((ln for ln in lines[j:j + 25] if re.search(r"as (on|at)\b", ln, re.I)), None)
    if not when:
        raise FetchError("RBI home: date of the exchange rate not found")
    d = rbi._date(when, "exchange rate date")
    return d.isoformat(), round(v, 2), d.strftime("%b %d, %Y")


def parse_reserves(page: str) -> tuple[str, float, str]:
    """(date, US$ billion, label) from the Weekly Statistical Supplement extract."""
    lines = html_lines(page)
    start = next((i for i, ln in enumerate(lines) if re.match(r"\d\. Foreign Exchange Reserves", ln)), None)
    if start is None:
        raise FetchError("WSS: Foreign Exchange Reserves table not found")
    block = lines[start:start + 12]
    head = next((ln for ln in block if "As on" in ln), None)
    row = next((ln for ln in block if re.match(r"1 Total Reserves", ln)), None)
    if not head or not row:
        raise FetchError("WSS: date or Total Reserves row not found")
    cells = [c.strip() for c in row.split("|")[1:] if c.strip()]
    d = rbi._date(head, "reserves date")
    return d.isoformat(), round(to_float(cells[1], "reserves in US$ million") / 1000, 1), d.strftime("%b %d, %Y")


# --------------------------------------------------------------------------- OECD
def _oecd(flow: str, key: str, start: str) -> list[dict]:
    text = http_get(f"{OECD}{flow},/{key}?startPeriod={start}&format=csvfile").text
    rows = [r for r in csv.DictReader(io.StringIO(text)) if r.get("OBS_VALUE")]
    if not rows:
        raise FetchError(f"OECD {flow} {key}: no rows")
    return rows


def _month_points(rows: list[dict], digits: int) -> list[tuple[str, float, str]]:
    out = []
    for r in rows:
        y, m = map(int, r["TIME_PERIOD"].split("-"))
        out.append((month_end(y, m).isoformat(), round(float(r["OBS_VALUE"]), digits), dt.date(y, m, 1).strftime("%b %Y")))
    return sorted(out)


def oecd_series(start: str) -> dict[str, list[tuple[str, float, str]]]:
    out = {k: _month_points(_oecd(FINMARK, f"IND.M.{code}......", start), d)
           for k, code, d in (("usd_inr", "CC", 2), ("bond_10y", "IRLT", 2), ("share_index", "SHARE", 1))}
    out["exports"] = _month_points(_oecd("OECD.SDD.STES,DSD_KEI@DF_KEI", "IND.M.EX.GR...GY", start), 1)
    return out


COUNTRIES = {"IND": "India", "CHN": "China", "USA": "United States", "IDN": "Indonesia", "BRA": "Brazil", "VNM": "Vietnam"}
_OECD_COUNTRIES = "+".join(k for k in COUNTRIES if k != "VNM")  # OECD's G20 tables do not cover Vietnam


def world_monthly(today: dt.date | None = None) -> dict:
    """{'inflation': {'CHN': {'value':, 'period':}, ...}, 'gdp_growth': ..., 'overnight_rate': ...}: latest point of each."""
    today = today or dt.date.today()
    start = f"{today.year - 1}-01"

    def latest(rows, digits, label):
        best = {}
        for r in rows:
            c, t = r["REF_AREA"], r["TIME_PERIOD"]
            if c not in best or t > best[c][0]:
                best[c] = (t, round(float(r["OBS_VALUE"]), digits))
        return {c: {"value": v, "period": label(t)} for c, (t, v) in best.items() if c in COUNTRIES}

    def mon(t):
        y, m = map(int, t.split("-"))
        return dt.date(y, m, 1).strftime("%b %Y")
    return {
        "inflation": latest(_oecd("OECD.SDD.TPS,DSD_G20_PRICES@DF_G20_PRICES", f"{_OECD_COUNTRIES}.M...PA...", start), 1, mon),
        "gdp_growth": latest(_oecd("OECD.SDD.NAD,DSD_NAMAIN1@DF_QNA_EXPENDITURE_GROWTH_G20",
                                   f"Q..{_OECD_COUNTRIES}...B1GQ......GY.", f"{today.year - 1}-Q1"), 1,
                             lambda t: f"{['Jan-Mar', 'Apr-Jun', 'Jul-Sep', 'Oct-Dec'][int(t[-1]) - 1]} {t[:4]}"),
    }
