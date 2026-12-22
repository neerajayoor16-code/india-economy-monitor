"""The words and small sums that the signal rules of every country share. The limits are in each country's file."""
from __future__ import annotations

import datetime as dt

GOOD, WATCH, WARN, NODATA = "good", "watch", "warn", "nodata"
LABEL = {GOOD: "Good", WATCH: "Watch closely", WARN: "Warning sign", NODATA: "Insufficient data"}
INF = float("inf")


def bands(v: float, good: tuple, watch: list[tuple]) -> str:
    """good=(lo, hi) inclusive; watch=list of (lo, hi). Anything else is a warning."""
    if good[0] <= v <= good[1]:
        return GOOD
    if any(lo <= v <= hi for lo, hi in watch):
        return WATCH
    return WARN


def three_months(r: dict, history: list[tuple[str, float]] | None) -> tuple[str, str]:
    """Share prices: the change against the newest value that is at least 90 days older."""
    cutoff = (dt.date.fromisoformat(r["period_end"]) - dt.timedelta(days=90)).isoformat()
    past = [val for d, val in history or [] if d <= cutoff]
    if not past:
        return NODATA, "about 3 months of daily values are needed before the trend can be judged"
    change = r["value"] / past[-1] - 1
    if change >= -0.05:
        return GOOD, f"{change:+.1%} over about 3 months"
    return (WATCH if change >= -0.10 else WARN), f"{change:+.1%} over about 3 months"


def leading_index(r: dict) -> tuple[str, str]:
    """OECD's rule: above or below 100, rising or falling."""
    rising = bool(r.get("details", {}).get("rising"))
    if r["value"] >= 100:
        return (GOOD, "above 100 and rising") if rising else (WATCH, "above 100 but falling")
    return (WATCH, "below 100 but rising") if rising else (WARN, "below 100 and falling")
