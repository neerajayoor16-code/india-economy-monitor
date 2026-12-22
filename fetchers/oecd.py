"""OECD Composite Leading Indicator (CLI), from the OECD SDMX API.

Also gives the direction (rising or falling), which the phase rule needs, and every month since 2005: OECD works out the
whole series again each month, so the saved history must be refreshed as a whole (scripts/history.py, refresh).
"""
from __future__ import annotations

import csv
import datetime as dt
import io

from .common import FetchError, Reading, http_get, month_end, to_float

URL = ("https://sdmx.oecd.org/public/rest/data/OECD.SDD.STES,DSD_STES@DF_CLI,/"
       "{area}.M.LI...AA...H?startPeriod={start}&format=csvfilewithlabels")
SOURCE_PAGE = "https://www.oecd.org/en/data/indicators/composite-leading-indicator-cli.html"


def parse_cli(csv_text: str, area: str = "IND") -> Reading:
    rows = list(csv.DictReader(io.StringIO(csv_text)))
    pts = {}
    for r in rows:
        if r.get("REF_AREA") != area or r.get("MEASURE") != "LI":
            continue
        pts[r["TIME_PERIOD"]] = to_float(r["OBS_VALUE"], "CLI value")
    if len(pts) < 2:
        raise FetchError(f"OECD CLI: need at least 2 months, got {len(pts)}")
    months = sorted(pts)
    last, prev = months[-1], months[-2]
    y, m = map(int, last.split("-"))
    value = round(pts[last], 2)
    rising = pts[last] > pts[prev]
    return Reading(
        indicator="oecd_cli", value=value, unit="index", display=f"{value:.2f}",
        period_label=dt.date(y, m, 1).strftime("%b %Y"), period_end=month_end(y, m).isoformat(),
        source_name="OECD Data Explorer", source_url=SOURCE_PAGE,
        previous=round(pts[prev], 2), previous_label=dt.date(*map(int, prev.split("-")), 1).strftime("%b %Y"),
        details={"rising": rising, "raw": pts[last], "raw_previous": pts[prev],
                 "history": [(k, round(pts[k], 2)) for k in months]},
    )


def fetch_cli(area: str = "IND", start: str = "2005-01") -> Reading:
    return parse_cli(http_get(URL.format(area=area, start=start)).text, area)
