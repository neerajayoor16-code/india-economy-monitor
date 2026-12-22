"""The United States and Canada: which source gives which indicator.

Plain-English summary
---------------------
loaders("USA") and loaders("CAN") list the sources. Each one returns whole series from a chosen year on. The update run
asks for the last three years; the first load asks for everything since 1985 (scripts/backfill.py --country usa).
groups() turns the same loaders into the readings the site shows, so both use the same sums.

  factory output, retail volume, exports   OECD, growth against a year earlier
  home building                            OECD housing starts, 3-month average against a year earlier (single months jump)
  GDP                                      OECD, real growth against the same quarter a year earlier
  bank credit                              BIS, bank lending to companies and households, growth against a year earlier
  shares, leading index                    OECD
  prices and jobs                          BLS (US), Statistics Canada and Bank of Canada (Canada)
  yield curve                              10-year minus 3-month: Treasury, daily (US); OECD monthly averages (Canada)
"""
from __future__ import annotations

import csv
import datetime as dt
import io

from . import bankofcanada, bls, nyfed, oecd, statcan, treasury
from .common import FetchError, NoNewRelease, Reading, http_get
from .extras import FINMARK, _oecd
from .points import Point, average, day, growth, month, quarter, reading

KEI = "OECD.SDD.STES,DSD_KEI@DF_KEI"
INDSERV = "OECD.SDD.STES,DSD_STES@DF_INDSERV"
GDP = "OECD.SDD.NAD,DSD_NAMAIN1@DF_QNA_EXPENDITURE_GROWTH_G20"
BIS_CREDIT = "https://stats.bis.org/api/v1/data/WS_TC/Q.{area}.P.B.M.XDC.A?startPeriod={start}-Q1&format=csv"
BIS_RATE = "https://stats.bis.org/api/v1/data/WS_CBPOL/M.{area}?startPeriod={start}-01&format=csv"
BIS_CODE = {"USA": "US", "CAN": "CA"}
BLS_IDS = {"cpi": "CUUR0000SA0", "core_cpi": "CUUR0000SA0L1E", "ppi": "WPUFD4", "unemployment": "LNS14000000", "jobs": "CES0000000001"}
STATCAN = {"cpi": (18100004, 2, 2), "ppi": (18100265, 1, 1), "unemployment": (14100287, 1, 7, 1, 1, 1, 1), "jobs": (14100287, 1, 3, 1, 1, 1, 1)}

SAME_WITHIN = 0.15  # points; both sources round to one decimal

Series = dict[str, list[Point]]


def _monthly(rows: list[dict], column: str, wanted: dict[str, str], digits: int) -> Series:
    out: Series = {k: [] for k in wanted}
    for r in rows:
        for key, code in wanted.items():
            if r[column] == code and r["OBS_VALUE"] != "NaN":
                y, m = map(int, r["TIME_PERIOD"].split("-"))
                out[key].append(month(y, m, round(float(r["OBS_VALUE"]), digits)))
    empty = [k for k, v in out.items() if not v]
    if empty:
        raise FetchError(f"OECD: no numbers for {empty}")
    return {k: sorted(v) for k, v in out.items()}


# --------------------------------------------------------------------------- the same for both countries
def activity(area: str, first: int) -> Series:
    rows = _oecd(KEI, f"{area}.M.PRVM+TOVM+EX.GR...GY", f"{first}-01")
    rows = [r for r in rows if r["ACTIVITY"] in ("C", "G47", "_T")]
    return _monthly(rows, "MEASURE", {"factory_output": "PRVM", "retail_sales": "TOVM", "exports": "EX"}, 1)


def home_building(area: str, first: int) -> Series:
    starts = _monthly(_oecd(INDSERV, f"{area}.M.WSDW.IX..Y...", f"{first - 1}-01"), "MEASURE", {"home_building": "WSDW"}, 4)
    return {"home_building": growth(average(starts["home_building"]))}


def gdp(area: str, first: int) -> Series:
    rows = _oecd(GDP, f"Q..{area}...B1GQ......GY.", f"{first}-Q1")
    return {"gdp": sorted(quarter(int(r["TIME_PERIOD"][:4]), int(r["TIME_PERIOD"][-1]), round(float(r["OBS_VALUE"]), 1)) for r in rows)}


def _bis(url: str, area: str, first: int) -> list[tuple[str, float]]:
    rows = csv.DictReader(io.StringIO(http_get(url.format(area=BIS_CODE[area], start=first)).text))
    got = sorted((r["TIME_PERIOD"], float(r["OBS_VALUE"])) for r in rows if r.get("OBS_VALUE") not in (None, "", "NaN"))
    if not got:
        raise FetchError(f"BIS: no numbers for {area}")
    return got


def bank_credit(area: str, first: int) -> Series:
    return {"bank_credit": growth([quarter(int(t[:4]), int(t[-1]), v) for t, v in _bis(BIS_CREDIT, area, first - 1)])}


def shares(area: str, first: int) -> Series:
    return _monthly(_oecd(FINMARK, f"{area}.M.SHARE......", f"{first}-01"), "MEASURE", {"share_prices": "SHARE"}, 1)


def rate_history(area: str, first: int) -> Series:
    """Month-end policy rates for the first load. The update run asks the central bank itself."""
    return {"policy_rate": [month(int(t[:4]), int(t[5:]), round(v, 3)) for t, v in _bis(BIS_RATE, area, first)]}


def compare(area: str, got: Series) -> None:
    """Refuse the agency's numbers when OECD has other ones for the same months. No answer from OECD, no check."""
    try:
        other = second_source(area, dt.date.today().year - 1)
    except (FetchError, KeyError):
        return
    for key in ("cpi", "unemployment"):
        by = {p[0]: p for p in other[key]}
        for end, v, label in sorted(got[key])[-6:]:
            if end in by and abs(by[end][1] - v) > SAME_WITHIN:
                raise FetchError(f"{key} for {label}: the agency says {v}, OECD says {by[end][1]}. The old number stays until they agree")


# --------------------------------------------------------------------------- United States
def us_prices_jobs(first: int) -> Series:
    got = bls.series(list(BLS_IDS.values()), first - 1)
    raw = {k: got[i] for k, i in BLS_IDS.items()}
    return {k: growth(raw[k]) for k in ("cpi", "core_cpi", "ppi", "jobs")} | {"unemployment": [p for p in raw["unemployment"] if int(p[0][:4]) >= first]}


def second_source(area: str, first: int) -> Series:
    """Inflation and unemployment from OECD, which takes them from BLS and Statistics Canada. Used to check the agencies' own
    numbers, and for the days on which BLS does not answer. Not for jobs: OECD counts people who say they work (household
    survey), BLS's number counts payrolls. The two can differ by a million jobs."""
    rows = _oecd(KEI, f"{area}.M.CP+UNEMP.....", f"{first - 1}-01")
    level = _monthly([r for r in rows if r["TRANSFORMATION"] == "_Z"], "MEASURE", {"cpi": "CP", "unemployment": "UNEMP"}, 4)
    return {"cpi": growth(level["cpi"]), "unemployment": [(e, round(v, 1), lab) for e, v, lab in level["unemployment"] if int(e[:4]) >= first]}


def us_curve(first: int) -> Series:
    """10-year minus 3-month, in hundredths of a point. The first load keeps the last day of each month."""
    today = dt.date.today()
    days = treasury.recent("nominal", today) if first >= today.year - 3 else {d: v for y in range(max(first, 1990), today.year + 1) for d, v in treasury.year(y, "nominal").items()}
    pts = [day(d, round((v["10y"] - v["3m"]) * 100)) for d, v in sorted(days.items()) if "10y" in v and "3m" in v]
    if first < today.year - 3:
        pts = [p for p, nxt in zip(pts, pts[1:] + [None]) if nxt is None or nxt[0][:7] != p[0][:7]]
    return {"yield_spread": pts}


# --------------------------------------------------------------------------- Canada
def ca_prices_jobs(first: int) -> Series:
    today = dt.date.today()
    raw = statcan.series(STATCAN, (today.year - first + 1) * 12 + today.month)
    return {k: growth(raw[k]) for k in ("cpi", "ppi", "jobs")} | {"unemployment": raw["unemployment"]}


def ca_core(first: int) -> Series:
    return {"core_cpi": bankofcanada.core_inflation(f"{first}-01-01")["average"]}


def ca_curve(first: int) -> Series:
    got = _monthly(_oecd(FINMARK, "CAN.M.IRLT+IR3TIB......", f"{first}-01"), "MEASURE", {"long": "IRLT", "short": "IR3TIB"}, 4)
    short = {p[0]: p[1] for p in got["short"]}
    return {"yield_spread": [(e, round((v - short[e]) * 100), lab) for e, v, lab in got["long"] if e in short]}


# --------------------------------------------------------------------------- who gives what
def loaders(area: str) -> dict[str, tuple[list[str], object]]:
    """{group: (indicators, function of the first year)}"""
    both = {
        "oecd_activity": (["factory_output", "retail_sales", "exports"], lambda y: activity(area, y)),
        "oecd_home_building": (["home_building"], lambda y: home_building(area, y)),
        "oecd_gdp": (["gdp"], lambda y: gdp(area, y)),
        "oecd_shares": (["share_prices"], lambda y: shares(area, y)),
        "bis_bank_credit": (["bank_credit"], lambda y: bank_credit(area, y)),
    }
    if area == "USA":
        return both | {
            "bls": (["cpi", "core_cpi", "ppi", "unemployment", "jobs"], us_prices_jobs),
            "treasury_curve": (["yield_spread"], us_curve),
            "nyfed_survey": (["household_outlook"], lambda y: {"household_outlook": nyfed.household_outlook()}),
        }
    return both | {
        "statcan": (["cpi", "ppi", "unemployment", "jobs"], ca_prices_jobs),
        "boc_core": (["core_cpi"], ca_core),
        "oecd_curve": (["yield_spread"], ca_curve),
        "boc_survey": (["household_outlook"], lambda y: {"household_outlook": bankofcanada.household_survey()}),
    }


def groups(area: str, look: dict[str, tuple[str, str, str, str]], slow: dict[str, int]) -> dict:
    """The groups for the update run. look: {indicator: (unit, how to show it, source, page)}.
    slow: {group: days}: big files that change rarely are asked only when the saved number is that old."""
    def one(name, keys, load):
        def run(state):
            if name in slow:
                end = (state.get(keys[0]) or {}).get("period_end")
                due = dt.date.fromisoformat(end) + dt.timedelta(days=slow[name]) if end else None
                if due and dt.date.today() < due:
                    raise NoNewRelease(f"the next number is not due before {due}")
            got = load(dt.date.today().year - 2)
            if name in ("bls", "statcan"):
                compare(area, got)
            return {k: reading(k, got[k], *look[k]) for k in keys}
        return run
    out = {n: one(n, keys, load) for n, (keys, load) in loaders(area).items()}
    out["oecd_cli"] = lambda s: {"oecd_cli": oecd.fetch_cli(area, "1985-01")}
    if area == "USA":
        def backup(state):
            got, fresh = second_source("USA", dt.date.today().year - 2), {}
            for k in ("cpi", "unemployment"):
                r = reading(k, got[k], look[k][0], look[k][1], "OECD, from BLS", "https://data-explorer.oecd.org/")
                if r.period_end > (state.get(k) or {}).get("period_end", ""):
                    fresh[k] = r
            if not fresh:
                raise NoNewRelease("OECD has nothing newer than the numbers from BLS")
            return fresh

        def rate(state):
            d, lo, hi = nyfed.target_range()
            p = day(d, round((lo + hi) / 2, 3))
            return {"policy_rate": Reading("policy_rate", p[1], "%", f"{lo:.2f}% to {hi:.2f}%", p[2], p[0], look["policy_rate"][2], look["policy_rate"][3], details={"lower": lo, "upper": hi})}
        # BLS comes after the backup, so its own number wins when both have a new month.
        out = {"oecd_backup": backup} | out | {"nyfed_rate": rate}
    else:
        out["boc_rate"] = lambda s: {"policy_rate": reading("policy_rate", bankofcanada.policy_rate(), *look["policy_rate"], previous=False)}
    return out


def group_indicators(area: str) -> dict[str, list[str]]:
    out = {n: keys for n, (keys, _) in loaders(area).items()} | {"oecd_cli": ["oecd_cli"]}
    return {"oecd_backup": ["cpi", "unemployment"]} | out | {"nyfed_rate": ["policy_rate"]} if area == "USA" else out | {"boc_rate": ["policy_rate"]}
