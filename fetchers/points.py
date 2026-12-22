"""Small sums on official series, shared by the readers for the United States and Canada.

A point is (last day of the period, value, label), for example ("2026-11-30", 2.4, "Nov 2026"). A series is a list of
points, oldest first. A month without a number is simply not in the list: nothing here fills a gap or guesses.
"""
from __future__ import annotations

import datetime as dt

from .common import FetchError, Reading, month_end

Point = tuple[str, float, str]
MONTHS_KEPT = 24  # how many recent points travel with a reading, so that the site also sees revisions


def month(y: int, m: int, v: float) -> Point:
    return month_end(y, m).isoformat(), v, dt.date(y, m, 1).strftime("%b %Y")


def quarter(y: int, q: int, v: float) -> Point:
    return month_end(y, q * 3).isoformat(), v, f"Q{q} {y}"


def day(d: dt.date, v: float) -> Point:
    return d.isoformat(), v, d.strftime("%b %d, %Y")


def earlier(end: str, months: int) -> str:
    """The month end that lies this many months before."""
    y, m = int(end[:4]), int(end[5:7]) - months
    while m < 1:
        y, m = y - 1, m + 12
    return month_end(y, m).isoformat()


def growth(points: list[Point], months: int = 12, digits: int = 1) -> list[Point]:
    """Change in % against the same period `months` earlier. The partner is found by its date, never by its place in the
    list, so a missing month gives a missing growth rate and not a wrong one."""
    by = {p[0]: p[1] for p in points}
    out = []
    for end, v, label in points:
        base = by.get(earlier(end, months))
        if base:
            out.append((end, round((v / base - 1) * 100, digits), label))
    return out


def average(points: list[Point], months: int = 3) -> list[Point]:
    """Mean of this month and the ones before it. A month is left out when one of them is missing."""
    by = {p[0]: p[1] for p in points}
    out = []
    for end, _, label in points:
        window = [by.get(earlier(end, k)) for k in range(months)]
        if None not in window:
            out.append((end, sum(window) / months, label))
    return out


def reading(key: str, points: list[Point], unit: str, show: str, source: str, url: str, *, previous: bool = True, details: dict | None = None) -> Reading:
    if len(points) < 2:
        raise FetchError(f"{key}: need at least 2 periods, got {len(points)}")
    points = sorted(points)
    (_, pv, pl), (end, v, label) = points[-2:]
    return Reading(indicator=key, value=v, unit=unit, display=show.format(v), period_label=label, period_end=end, source_name=source, source_url=url,
                   previous=pv if previous else None, previous_label=pl if previous else None,
                   details={**(details or {}), "history": [[lab, val] for _, val, lab in points[-MONTHS_KEPT:]]})
