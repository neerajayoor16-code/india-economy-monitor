"""The page "Prices and rates" of the United States and Canada.

Plain-English summary
---------------------
United States, from the Treasury's daily yields (data/us/yields.csv):
  - every maturity: the newest day, the trading day a week before, the last day of the year before, the highest since 2022
  - slopes: a long yield minus a short one
  - breakevens: the plain yield minus the yield after inflation, for the same number of years
  - "years 6 to 10": what the 10-year and the 5-year number together say about the second five years.
    ((1 + ten)^10 / (1 + five)^5)^(1/5) - 1. Traders call it the 5-year, 5-year forward.
Canada, from OECD's monthly averages and the Bank of Canada's commodity price index.
Both: the detailed price table that scripts/extras_northam.py saved. Nothing on this page changes a signal or the score.
"""
from __future__ import annotations

import datetime as dt
import math

import extras
import extras_northam
import history
from countries import cfg

NAMES = {"1m": "1 month", "2m": "2 months", "3m": "3 months", "4m": "4 months", "6m": "6 months", "1y": "1 year", "2y": "2 years", "3y": "3 years", "5y": "5 years", "7y": "7 years",
         "10y": "10 years", "20y": "20 years", "30y": "30 years"}
REAL = ["5y", "7y", "10y", "20y", "30y"]


def forward(five: float, ten: float) -> float:
    """The yearly rate for years 6 to 10, from the rates for 5 and for 10 years."""
    return (((1 + ten / 100) ** 10 / (1 + five / 100) ** 5) ** (1 / 5) - 1) * 100


def lines() -> dict[str, list[tuple[str, object]]]:
    """{table: [(name, function of one day's yields)]}. A function returns None when a maturity is missing that day."""
    def pick(k):
        return lambda d: d.get(k)

    def minus(a, b):
        return lambda d: d[a] - d[b] if a in d and b in d else None

    def next_five(a, b):
        def f(d):
            x, y = a(d), b(d)
            return None if x is None or y is None else forward(x, y)
        return f
    return {
        "yields": [(n, pick(k)) for k, n in NAMES.items()],
        "slopes": [("10 years minus 2 years", minus("10y", "2y")), ("10 years minus 3 months", minus("10y", "3m"))],
        "real": [(NAMES[k], pick("r" + k)) for k in REAL] + [("Years 6 to 10", next_five(pick("r5y"), pick("r10y")))],
        "breakevens": [(NAMES[k], minus(k, "r" + k)) for k in REAL] + [("Years 6 to 10", next_five(minus("5y", "r5y"), minus("10y", "r10y")))],
    }


def us_tables(rows: dict[str, dict[str, float]], until: str | None = None) -> dict:
    """The four tables as they stood on the last trading day up to `until` (default: the newest one)."""
    days = sorted(d for d in rows if until is None or d <= until)
    if not days:
        raise ValueError("data/us/yields.csv has no days; run scripts/update.py --country usa once")
    now = days[-1]
    week = (dt.date.fromisoformat(now) - dt.timedelta(days=7)).isoformat()
    before = next((d for d in reversed(days) if d <= week), None)
    start = next((d for d in reversed(days) if d < now[:4] + "-01-01"), None)
    if not before or not start:
        raise ValueError(f"the yields start too late to compare {now} with a week and a year before")
    out = {}
    for table, rowset in lines().items():
        out[table] = []
        for name, f in rowset:
            v, w, s = f(rows[now]), f(rows[before]), f(rows[start])
            if v is None:
                continue
            top = max(((round(x, 2), d) for d in days if (x := f(rows[d])) is not None), key=lambda t: t[0])
            r = lambda x: None if x is None else round(x + 0.0, 2)  # noqa: E731
            out[table].append({"name": name, "now": r(v), "week": r(w), "week_change": r(r(v) - r(w)) if w is not None else None, "start": r(s),
                               "year_change": r(r(v) - r(s)) if s is not None else None, "high": top[0], "high_day": top[1]})
    return {"tables": out, "now": now, "week": before, "start": start}


def curve_svg(rows: list[dict], now: str, start: str) -> str:
    """The yield curve today (bright line) and at the start of the year (dashed). Every point has equal space, as in the table."""
    w, h, left, right, top, bottom = 960, 330, 52, 118, 20, 46
    pts = [r for r in rows if r["start"] is not None]
    every = [v for r in pts for v in (r["now"], r["start"])]
    lo, hi = math.floor(min(every) * 2) / 2, math.ceil(max(every) * 2) / 2
    x = lambda i: left + (w - left - right) * i / (len(pts) - 1)  # noqa: E731
    y = lambda v: top + (h - top - bottom) * (1 - (v - lo) / ((hi - lo) or 1))  # noqa: E731
    short = {"month": "m", "months": "m", "year": "y", "years": "y"}
    ink = 'font-size="15" fill="var(--ink-2)"'
    out = [f'<svg class="chart curve" viewBox="0 0 {w} {h}" role="img" aria-label="Yield curve: from {pts[0]["now"]:.2f}% for {pts[0]["name"]} to {pts[-1]["now"]:.2f}% for {pts[-1]["name"]}. The table below has all numbers.">']
    v = lo
    while v <= hi + 1e-9:
        out.append(f'<line x1="{left}" x2="{w - right}" y1="{y(v):.1f}" y2="{y(v):.1f}" stroke="var(--grid-2)"/><text x="{left - 8}" y="{y(v) + 5:.1f}" text-anchor="end" {ink}>{v:.1f}%</text>')
        v += 0.5
    for i, r in enumerate(pts):
        n, unit = r["name"].split(" ")
        out.append(f'<text x="{x(i):.1f}" y="{h - 16}" text-anchor="middle" {ink}>{n}{short[unit]}</text>')
    for key, style in (("start", 'stroke="var(--muted)" stroke-width="2" stroke-dasharray="7 6"'), ("now", 'stroke="var(--ink)" stroke-width="2.6"')):
        out.append(f'<polyline fill="none" {style} points="{" ".join(f"{x(i):.1f},{y(r[key]):.1f}" for i, r in enumerate(pts))}"/>')
    out += [f'<circle cx="{x(i):.1f}" cy="{y(r["now"]):.1f}" r="4" fill="var(--ink)"><title>{r["name"]}: {r["now"]:.2f}%</title></circle>' for i, r in enumerate(pts)]
    a, b = y(pts[-1]["now"]), y(pts[-1]["start"])
    if abs(a - b) < 20:
        a, b = (min(a, b) - 4, min(a, b) + 16) if a <= b else (max(a, b) + 14, max(a, b) - 6)
    day = lambda d: dt.date.fromisoformat(d).strftime("%-d %b %Y")  # noqa: E731
    out.append(f'<text x="{w - right + 10}" y="{a + 5:.1f}" font-size="15" fill="var(--ink)" font-weight="600">{day(now)}</text><text x="{w - right + 10}" y="{b + 5:.1f}" {ink}>{day(start)}</text></svg>')
    return "".join(out)


def ca_rates() -> list[dict]:
    """Policy rate, 3-month and 10-year rate: now, one month and one year before."""
    bond, spread = ({r["period_end"]: r for r in history.read(k)} for k in ("bond_10y", "yield_spread"))
    series = {"Bank of Canada policy rate": [(r["period_end"], r["value"], r["period_label"]) for r in history.read("policy_rate")],
              "3-month rate": [(e, round(b["value"] - spread[e]["value"] / 100, 2), b["period_label"]) for e, b in sorted(bond.items()) if e in spread],
              "10-year government bond": [(e, b["value"], b["period_label"]) for e, b in sorted(bond.items())]}
    out = []
    for name, pts in series.items():
        end, v, label = pts[-1]
        back = lambda days: next((x for d, x, _ in reversed(pts) if d <= (dt.date.fromisoformat(end) - dt.timedelta(days=days)).isoformat()), None)  # noqa: E731,B023
        out.append({"name": name, "now": v, "period": label, "month": back(28), "year": back(364)})
    return out


def page() -> dict:
    ex = extras.load()
    prices = ex.get("prices")
    if not prices:
        raise ValueError(f"extras.json of {cfg.NAME} has no price table; run scripts/update.py once")
    ctx = {"prices": prices, "period": prices[0]["year"]["period"], "us": None, "curve": "", "rates": [], "commodities": ex.get("commodities") or []}
    if cfg.CODE == "USA":
        us = us_tables(extras_northam.read_yields())
        ctx |= {"us": us, "curve": curve_svg(us["tables"]["yields"], us["now"], us["start"])}
    else:
        ctx["rates"] = ca_rates()
    return ctx
