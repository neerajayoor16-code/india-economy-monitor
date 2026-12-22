"""Bank of Canada: the policy rate, its two core inflation measures, its household survey and its commodity prices.

Its data service (Valet) needs no key. The Bank allows reuse with its name as the source. Daily bond yields are NOT taken
from here: they belong to a private firm (CanDeal), which does not allow reuse.
"""
from __future__ import annotations

import datetime as dt
import re

from .common import FetchError, http_get, to_float
from .points import Point, day, month, quarter

VALET = "https://www.bankofcanada.ca/valet/"
RATE = "V39079"
COMMODITIES = {"all": "M.BCPI", "energy": "M.ENER", "metals": "M.MTLS", "farm": "M.AGRI", "wood": "M.FOPR"}


def observations(names: list[str], query: str) -> dict[str, list[tuple[dt.date, float]]]:
    reply = http_get(f"{VALET}observations/{','.join(names)}/json?{query}", expect="json").json()
    out = {n: [(dt.date.fromisoformat(o["d"]), to_float(o[n]["v"], n)) for o in reply["observations"] if o.get(n, {}).get("v") not in (None, "")] for n in names}
    empty = [n for n, v in out.items() if not v]
    if empty:
        raise FetchError(f"Bank of Canada: no numbers for {empty}")
    return {n: sorted(v) for n, v in out.items()}


def policy_rate() -> list[Point]:
    return [day(d, v) for d, v in observations([RATE], "recent=5")[RATE]]


def monthly(names: dict[str, str], start: str) -> dict[str, list[Point]]:
    got = observations(list(names.values()), f"start_date={start}")
    return {k: [month(d.year, d.month, v) for d, v in got[n]] for k, n in names.items()}


def core_inflation(start: str) -> dict[str, list[Point]]:
    """CPI-median, CPI-trim and their average, in % against a year earlier."""
    got = monthly({"median": "CPI_MEDIAN", "trim": "CPI_TRIM"}, start)
    trim = {p[0]: p[1] for p in got["trim"]}
    got["average"] = [(e, round((v + trim[e]) / 2, 2), lab) for e, v, lab in got["median"] if e in trim]
    return got


def newest_survey(listing: dict) -> str:
    """The Bank gives its survey series a new name every quarter (CSCE_2026Q3_C4_S4), so the newest one is looked up."""
    names = [k for k, v in listing["series"].items() if re.match(r"CSCE_\d{4}Q[1-4]_", k) and v["label"].strip() == "CSCE indicator"]
    if not names:
        raise FetchError("Bank of Canada: no series is called 'CSCE indicator' any more")
    return max(names, key=lambda k: k[5:11])


def household_survey() -> list[Point]:
    name = newest_survey(http_get(VALET + "lists/series/json", expect="json").json())
    return [quarter(d.year, (d.month + 2) // 3, v) for d, v in observations([name], "start_date=2014-01-01")[name]]
