"""The list of number series that charts, the time machine and the downloads use.

Plain-English summary: catalog() reads data/history/*.csv and returns, for each series, its name, unit, how often it is
published, its points, which source each stretch of years came from, and any number that was revised after we saved it.
"""
from __future__ import annotations

import history

# key: (short name, unit, digits, frequency, reference line or None)
SERIES = {
    "gdp": ("GDP growth", "%", 1, "quarterly", None),
    "cpi": ("Retail inflation (CPI)", "%", 2, "monthly", (4, "RBI target 4%")),
    "wpi": ("Wholesale inflation (WPI)", "%", 2, "monthly", None),
    "food_inflation": ("Food inflation", "%", 2, "monthly", None),
    "rural_inflation": ("Rural inflation", "%", 2, "monthly", None),
    "iip": ("Factory output growth (IIP)", "%", 1, "monthly", None),
    "gst": ("GST collections growth", "%", 1, "monthly", None),
    "vehicles": ("Car sales growth", "%", 1, "monthly", None),
    "unemployment": ("Unemployment rate", "%", 1, "monthly", None),
    "oecd_cli": ("OECD leading index", "", 2, "monthly", (100, "Long-term trend 100")),
    "consumer_confidence": ("Consumer confidence (RBI)", "", 1, "two-monthly", (100, "Neutral 100")),
    "industrial_outlook": ("Business expectations (RBI)", "", 1, "quarterly", (100, "Neutral 100")),
    "repo_rate": ("RBI repo rate", "%", 2, "monthly", None),
    "bond_10y": ("10-year bond yield", "%", 2, "monthly", None),
    "usd_inr": ("Rupees per US dollar", "Rs", 2, "monthly", None),
    "fx_reserves": ("Foreign exchange reserves", "US$ bn", 1, "weekly", None),
    "exports": ("Goods exports growth", "%", 1, "monthly", None),
    "share_index": ("Share price index (2015 = 100)", "", 1, "monthly", None),
    "bank_credit": ("Bank credit growth", "%", 2, "fortnightly", None),
    "core_industries": ("Core industries growth", "%", 1, "monthly", None),
    "rail_freight": ("Railway freight growth", "%", 2, "monthly", None),
}
# Shown on the site, but not offered as files: the owners sell or restrict this data.
NOT_OFFERED = {"nifty": "Nifty 50 levels belong to NSE Indices", "vehicles": "sales figures belong to SIAM", "vehicles_units": "sales figures belong to SIAM"}
MIN_POINTS = 6


def monthly_last(rows: list[dict]) -> list[dict]:
    """Keep the last row of each month (used for daily series such as the repo rate)."""
    by = {r["period_end"][:7]: r for r in rows}
    return [by[m] for m in sorted(by)]


def catalog() -> tuple[list[dict], list[str]]:
    """(series with enough history, names of the series that are still too short)."""
    out, short = [], []
    for key, (name, unit, digits, freq, ref) in SERIES.items():
        rows = history.read(key)
        if freq == "monthly":
            rows = monthly_last(rows)
        if len(rows) < MIN_POINTS:
            short.append(name)
            continue
        stretches = []
        for r in rows:
            if not stretches or stretches[-1][1] != r["source"]:
                stretches.append([r["period_end"], r["source"]])
        out.append({
            "key": key, "name": name, "unit": unit, "digits": digits, "freq": freq,
            "points": [[r["period_end"], round(r["value"], 2)] for r in rows],
            "sources": stretches, "refs": [{"value": ref[0], "label": ref[1]}] if ref else [],
            "revised": {r["period_end"]: r["first_value"] for r in rows
                        if r["first_value"] is not None and abs(r["first_value"] - r["value"]) > 1e-9},
        })
    return out, short
