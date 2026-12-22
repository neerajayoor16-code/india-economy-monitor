"""Background numbers for the United States and Canada: data/us/extras.json, data/ca/extras.json and data/us/yields.csv.

Plain-English summary
---------------------
These numbers never change a signal, the phase or the score. A problem here goes into the run report, and the old number
stays with its own date.
  - context numbers (exchange rate, real yield, commodity prices and so on): every full run
  - inflation by spending group, by state or province, and the detailed price table: when a new CPI month is out
  - US Treasury yields for every day since 2022, and Canada's commodity prices (the page "Prices and rates")
"""
from __future__ import annotations

import csv
import datetime as dt
import io
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import countries  # noqa: E402
import extras  # noqa: E402
import history  # noqa: E402
from countries import cfg  # noqa: E402
from fetchers import bankofcanada as boc  # noqa: E402
from fetchers import bls, northam, nyfed, statcan, treasury  # noqa: E402
from fetchers.common import FetchError, NoNewRelease, SourceRefused, http_get, to_float  # noqa: E402
from fetchers.extras import FINMARK, _oecd  # noqa: E402
from fetchers.points import average, day, growth, month  # noqa: E402

YIELDS_FROM = 2022  # the year in which the last series of rate rises began; "highest since 2022" starts here
MATURITIES = ["1m", "2m", "3m", "4m", "6m", "1y", "2y", "3y", "5y", "7y", "10y", "20y", "30y", "r5y", "r7y", "r10y", "r20y", "r30y"]
STRESS_CSV = "https://www.financialresearch.gov/financial-stress-index/data/fsi.csv"

# Inflation by spending group. BLS: name -> series. Statistics Canada: name -> position in table 18-10-0004.
US_GROUPS = {"Food and beverages": "CUUR0000SAF", "Housing": "CUUR0000SAH", "Apparel": "CUUR0000SAA", "Transportation": "CUUR0000SAT", "Medical care": "CUUR0000SAM",
             "Recreation": "CUUR0000SAR", "Education and communication": "CUUR0000SAE", "Other goods and services": "CUUR0000SAG"}
CA_GROUPS = {"Food": 3, "Shelter": 79, "Household operations, furnishings and equipment": 96, "Clothing and footwear": 139, "Transportation": 176, "Health and personal care": 201,
             "Recreation, education and reading": 219, "Alcoholic beverages, tobacco products and recreational cannabis": 256}
# The detailed price table. (name, series for the change on the month, series for the change on the year): the agencies
# take the monthly change from seasonally adjusted numbers in the US, and from plain numbers in Canada.
US_PRICES = [("Consumer prices (CPI)", "CUSR0000SA0", "CUUR0000SA0"), ("CPI without food and energy", "CUSR0000SA0L1E", "CUUR0000SA0L1E"), ("Producer prices (PPI)", "WPSFD4", "WPUFD4"),
             ("PPI without food and energy", "WPSFD49104", "WPUFD49104"), ("PPI without food, energy and trade", "WPSFD49116", "WPUFD49116")]
CA_PRICES = [("Consumer prices (CPI)", (18100004, 2, 2)), ("CPI without food and energy", (18100004, 2, 285)), ("CPI without the 8 most volatile items (CPIX)", (18100256, 1, 5)),
             ("Producer prices (IPPI)", (18100265, 1, 1)), ("Producer prices without energy", (18100265, 1, 2))]


# --------------------------------------------------------------------------- context numbers
def us_context(first: int) -> dict[str, list]:
    out = {}
    rows = [r for r in nyfed.sheet(http_get(nyfed.SURVEY).content, "Inflation expectations") if r.get("A", "").isdigit() and len(r["A"]) == 6]
    out["inflation_expected"] = [month(int(r["A"][:4]), int(r["A"][4:]), round(to_float(r["B"], "expected inflation"), 1)) for r in rows]
    out["dollar"] = northam._monthly(_oecd(FINMARK, "USA.M.CCRE......", f"{first}-01"), "MEASURE", {"dollar": "CCRE"}, 1)["dollar"]
    stress = [day(dt.date.fromisoformat(r["Date"]), to_float(r["OFR FSI"], "stress index")) for r in csv.DictReader(io.StringIO(http_get(STRESS_CSV).text))]
    out["stress"] = month_ends(stress)
    return out


def ca_context(first: int) -> dict[str, list]:
    out = {"usd_cad": month_ends([day(d, v) for d, v in boc.observations(["FXUSDCAD"], f"start_date={max(first, 2017)}-01-01")["FXUSDCAD"]])}
    out["commodities"] = growth(boc.monthly({"all": boc.COMMODITIES["all"]}, f"{first - 1}-01-01")["all"])
    out["bond_10y"] = northam._monthly(_oecd(FINMARK, "CAN.M.IRLT......", f"{first}-01"), "MEASURE", {"bond_10y": "IRLT"}, 2)["bond_10y"]
    permits = northam._monthly(_oecd(northam.INDSERV, "CAN.M.NODW.IX..Y...", f"{first - 1}-01"), "MEASURE", {"n": "NODW"}, 4)["n"]
    out["building_permits"] = growth(average(permits))
    return out


def month_ends(points: list) -> list:
    """The last day of each month that has a number, and the newest day."""
    return [p for p, nxt in zip(points, points[1:] + [None]) if nxt is None or nxt[0][:7] != p[0][:7]]


def newest(points: list) -> tuple:
    return max(points)


# --------------------------------------------------------------------------- tables that follow the CPI
LONG = {"jobs": 400, "core_cpi": 350, "ppi": 150, "cpi": 400, "unemployment": 400}  # rows that the score test and the time machine need


def short_history() -> list[str]:
    return [k for k, n in LONG.items() if len(history.read(k)) < n]


def first_load() -> None:
    """The long history of the BLS series, once. It is asked again in every run until BLS has answered."""
    for key, pts in northam.us_prices_jobs(cfg.FIRST_YEAR).items():
        history.backfill(key, [(*p, "bls") for p in pts if int(p[0][:4]) >= cfg.FIRST_YEAR])


def waiting() -> list[str]:
    """What the pages cannot do without."""
    ex = extras.load()
    return [f"the history of {k}" for k in short_history()] + [text for key, text in (("breakdown", "inflation by spending group"), ("prices", "the detailed price table"), ("states", "the numbers by state")) if not ex.get(key)]


def us_tables(today: dt.date) -> dict:
    ids = list(dict.fromkeys([*US_GROUPS.values(), *(s for _, a, b in US_PRICES for s in (a, b))]))
    got = bls.series(ids, today.year - 2, today)
    return {"groups": {n: growth(got[i]) for n, i in US_GROUPS.items()}, "prices": [(n, growth(got[a], 1), growth(got[b]), got[a]) for n, a, b in US_PRICES]}


def ca_tables(today: dt.date) -> dict:
    want = {n: (18100004, 2, p) for n, p in CA_GROUPS.items()} | {n: spec for n, spec in CA_PRICES}
    got = statcan.series(want, 28)
    core = boc.core_inflation(f"{today.year - 2}-01-01")
    rows = [(n, growth(got[n], 1), growth(got[n]), got[n]) for n, _ in CA_PRICES]
    rows[3:3] = [("CPI-median", [], core["median"], []), ("CPI-trim", [], core["trim"], [])]
    return {"groups": {n: growth(got[n]) for n in CA_GROUPS}, "prices": rows}


def price_rows(prices: list) -> list[dict]:
    """One row a line: the change on the month and on the year, now, one month before, and the 12-month average."""
    def last(points):
        points = sorted(points)
        return {"now": points[-1][1], "before": points[-2][1], "period": points[-1][2], "end": points[-1][0], "average": round(sum(p[1] for p in points[-12:]) / len(points[-12:]), 1)} if len(points) > 1 else None
    return [{"name": n, "month": last(m), "year": last(y), "level": [round(p[1], 3) for p in sorted(lv)[-2:]][::-1]} for n, m, y, lv in prices]


def breakdown(groups: dict) -> dict:
    ends = {p[-1][0] for p in groups.values()}
    if len(ends) != 1:
        raise FetchError(f"the spending groups end in different months: {sorted(ends)}")
    return {"divisions": {n: p[-1][1] for n, p in groups.items()}, "period_end": ends.pop(), "period": next(iter(groups.values()))[-1][2]}


# --------------------------------------------------------------------------- states and provinces
def us_states(today: dt.date) -> dict[str, list]:
    ids, out = {f"LASST{n}0000000000003": n for n in cfg.STATES}, {}
    names = list(ids)
    for i in range(0, len(names), 25):
        for s, pts in bls.series(names[i:i + 25], today.year - 1, today).items():
            out[ids[s]] = pts
    return out


def ca_states(today: dt.date) -> dict[str, list]:
    got = statcan.series({n: (18100004, int(n), 2) for n in cfg.STATES}, 15)
    return {n: growth(p) for n, p in got.items()}


def state_table(series: dict[str, list]) -> dict:
    """The newest month that most places have. A place without that month has no number; nothing older is used for it."""
    ends = [p[-1][0] for p in series.values()]
    end = max(set(ends), key=ends.count)
    values = {n: next((v for e, v, _ in p if e == end), None) for n, p in series.items()}
    label = next(lab for p in series.values() for e, _, lab in p if e == end)
    return {"values": {n: v for n, v in values.items() if v is not None}, "period_end": end, "period": label}


# --------------------------------------------------------------------------- daily US yields
def yields_file() -> Path:
    return countries.data_dir() / "yields.csv"


def read_yields() -> dict[str, dict[str, float]]:
    if not yields_file().exists():
        return {}
    with yields_file().open(newline="", encoding="utf8") as f:
        return {r["date"]: {m: float(r[m]) for m in MATURITIES if r[m]} for r in csv.DictReader(f)}


def save_yields(rows: dict[str, dict[str, float]]) -> None:
    with yields_file().open("w", newline="", encoding="utf8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["date", *MATURITIES])
        for d in sorted(rows):
            w.writerow([d, *[f"{rows[d][m]:.2f}" if m in rows[d] else "" for m in MATURITIES]])


def update_yields(today: dt.date) -> None:
    rows = read_yields()
    years = range(YIELDS_FROM, today.year + 1) if not rows else ()
    for feed in ("nominal", "real"):
        got = {d: v for y in years for d, v in treasury.year(y, feed).items()} or treasury.recent(feed, today)
        for d, v in got.items():
            bad = {k: x for k, x in v.items() if not -5 <= x <= 20}
            if bad:
                raise FetchError(f"Treasury yields for {d} are not plausible: {bad}")
            rows.setdefault(d.isoformat(), {}).update(v)
    save_yields(rows)
    both = {d: v for d, v in rows.items() if "10y" in v and "r10y" in v}
    pts = [day(dt.date.fromisoformat(d), v["r10y"]) for d, v in sorted(both.items())]
    gap = [day(dt.date.fromisoformat(d), round(v["10y"] - v["r10y"], 2)) for d, v in sorted(both.items())]
    for key, p in (("real_10y", pts), ("breakeven_10y", gap)):
        extras._add(key, month_ends(p)[-14:] if history.read(key) else month_ends(p), today.isoformat())


# --------------------------------------------------------------------------- the refresh
def refresh(area: str, today: dt.date, light: bool, log: list) -> None:
    state, iso = extras.load(), today.isoformat()

    def step(name, fn):
        t0 = time.monotonic()
        entry = {"group": f"extra_{name}", "outcome": "ok"}
        try:
            fn()
        except (SourceRefused, NoNewRelease, FetchError) as e:
            entry |= {"outcome": {SourceRefused: "refused", NoNewRelease: "no_new_release"}.get(type(e), "error"), "message": str(e)}
        except Exception as e:
            entry |= {"outcome": "bug", "message": f"{type(e).__name__}: {e}", "trace": traceback.format_exc(limit=3)}
        entry["seconds"] = round(time.monotonic() - t0, 1)
        log.append(entry)
        print(f"  {entry['seconds']:>6}s  extra_{name}: {entry['outcome']}", file=sys.stderr, flush=True)

    def tables():
        t = us_tables(today) if area == "USA" else ca_tables(today)
        unknown = set(t["groups"]) - set(cfg.EXAMPLE_SPEND)
        if unknown:
            raise FetchError(f"unknown spending groups: {sorted(unknown)}")
        state["breakdown"], state["prices"] = breakdown(t["groups"]), price_rows(t["prices"])

    def states():
        table = state_table(us_states(today) if area == "USA" else ca_states(today))
        if len(table["values"]) < len(cfg.STATES) * 0.8:
            raise FetchError(f"only {len(table['values'])} of {len(cfg.STATES)} places have a number for {table['period']}")
        state["states"] = table

    def context():
        first = today.year - 2 if history.read(next(iter(cfg.CONTEXT))) else cfg.FIRST_YEAR
        for key, pts in (us_context(first) if area == "USA" else ca_context(first)).items():
            extras._add(key, pts, iso)
    def commodities():
        got = boc.monthly(boc.COMMODITIES, f"{today.year - 2}-01-01")
        names = {"all": "All raw materials", "energy": "Energy", "metals": "Metals and minerals", "farm": "Farm goods", "wood": "Wood and paper"}
        state["commodities"] = [{"name": names[k], "now": p[-1][1], "period": p[-1][2], "month": growth(p, 1)[-1][1], "year": growth(p)[-1][1]} for k, p in got.items()]
    if area == "USA":
        step("yields", lambda: update_yields(today))
        if short_history():
            step("first_load", first_load)
    newest_cpi = (history.read("cpi") or [{"period_end": ""}])[-1]["period_end"]
    if not light or (state.get("breakdown") or {}).get("period_end", "") < newest_cpi:
        step("price_tables", tables)
    if not light or not state.get("states"):
        step("states", states)
    if not light or not history.read(next(iter(cfg.CONTEXT))):
        step("context", context)
        if area == "CAN":
            step("commodities", commodities)
    extras.save(state)


# --------------------------------------------------------------------------- calculators
def facts(readings: dict, examples: dict[str, int]) -> dict:
    b = extras.load().get("breakdown")
    if not b:
        raise ValueError(f"{countries.data_dir()}/extras.json has no inflation groups; run scripts/update.py --country {countries.active()} once")
    r = readings
    return {"cpi": r["cpi"]["value"], "cpi_when": r["cpi"]["period_label"], "ppi": r["ppi"]["value"], "ppi_when": r["ppi"]["period_label"], "rate": r["policy_rate"]["display"],
            "rate_when": r["policy_rate"]["period_label"], "unemployment": r["unemployment"]["value"], "unemployment_when": r["unemployment"]["period_label"], "categories_when": b["period"],
            "categories": [{"name": k, "rate": b["divisions"][k], "example": v} for k, v in examples.items()]}
