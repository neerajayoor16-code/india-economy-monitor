"""SIAM monthly release: passenger vehicle sales.

Plain-English summary
---------------------
1. Read SIAM's home page. It links to the latest press releases (each has a number, "pid").
2. Open the newest ones first and look for "Auto Industry Performance of ..." followed by the release date.
3. Read "Passenger Vehicles sales were N units in <month>". The month must have ended 1 to 45 days before the release.
4. Growth = these units compared with SIAM's own figure for the same month last year
   (kept in data/history/vehicles_units.csv). No year-ago figure means no reading: it fails, it never guesses.
"""
from __future__ import annotations

import datetime as dt
import re

from .common import MONTH_NUM, FetchError, NoNewRelease, Reading, html_lines, http_get, month_end

HOME = "https://www.siam.in/"
RELEASE = "https://www.siam.in/pressrelease-details.aspx?mpgid=48&pgidtrail=50&pid={pid}"
MAX_PAGES = 10

_SALES = re.compile(r"Passenger Vehicles\s*\d?\s*sales were ([\d,]+) units in ([A-Za-z]+)[- ,]*(\d{4})", re.I)
# Titles vary: "Auto Industry Performance of November 2026", "Auto Industry Sales Performance of Q2:FY2027 (July-September 2026)".
_TITLE = re.compile(r"Auto Industry (?:Sales )?Performance (?:of|for|in) .{5,160}?(\d{2})/(\d{2})/(\d{4})", re.I)


def release_ids(page: str) -> list[int]:
    ids = sorted({int(x) for x in re.findall(r"pressrelease-details\.aspx\?[^\"']*?pid=(\d+)", page)}, reverse=True)
    if not ids:
        raise FetchError("SIAM: no press-release links on the home page (its layout may have changed)")
    return ids


def parse_units(page: str) -> tuple[int, int, int] | None:
    """(units, year, month) from a monthly performance release; None if it is another kind of release."""
    text = " ".join(html_lines(page))
    title = _TITLE.search(text)
    if not title:
        return None
    m = _SALES.search(text)
    if not m:
        raise FetchError("SIAM: monthly release found, but not its passenger vehicle sales sentence")
    month, year = MONTH_NUM.get(m.group(2).lower()), int(m.group(3))
    if not month:
        raise FetchError(f"SIAM: unknown month {m.group(2)!r}")
    released = dt.date(int(title.group(3)), int(title.group(2)), int(title.group(1)))
    if not 1 <= (released - month_end(year, month)).days <= 45:
        raise FetchError(f"SIAM: released on {released}, but the sales sentence is about {m.group(2)} {year}")
    units = int(m.group(1).replace(",", ""))
    if not 50_000 <= units <= 1_500_000:
        raise FetchError(f"SIAM: {units:,} passenger vehicles in a month is not plausible")
    return units, year, month


def make_reading(units: int, year: int, month: int, units_history: dict[str, float], url: str) -> Reading:
    ago_end = month_end(year - 1, month).isoformat()
    ago = units_history.get(ago_end)
    if not ago:
        raise FetchError(f"SIAM: no saved sales figure for {ago_end}, so growth cannot be computed")
    growth = round((units / ago - 1) * 100, 1)
    return Reading(
        indicator="vehicles", value=growth, unit="%", display=f"{units / 100_000:.2f} Lakh Units",
        period_label=dt.date(year, month, 1).strftime("%b %Y"), period_end=month_end(year, month).isoformat(),
        source_name="SIAM monthly release", source_url=url,
        details={"units": units, "units_year_ago": int(ago), "growth_pct": growth},
    )


def fetch_vehicles(units_history: dict[str, float], shown_period_end: str = "") -> Reading:
    for pid in release_ids(http_get(HOME).text)[:MAX_PAGES]:
        url = RELEASE.format(pid=pid)
        found = parse_units(http_get(url).text)
        if not found:
            continue
        units, year, month = found
        if month_end(year, month).isoformat() < shown_period_end:
            break
        return make_reading(units, year, month, units_history, url)
    raise NoNewRelease("SIAM: no newer monthly performance release among the latest press releases")
