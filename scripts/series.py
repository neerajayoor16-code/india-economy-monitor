"""The list of number series that charts, the time machine and the downloads use.

Plain-English summary: catalog() reads data/history/*.csv and returns, for each series, its name, unit, how often it is
published, its points, which source each stretch of years came from, and any number that was revised after we saved it.
"""
from __future__ import annotations

import history
from countries import cfg

MIN_POINTS = 6


def monthly_last(rows: list[dict]) -> list[dict]:
    """Keep the last row of each month (used for daily series such as the repo rate)."""
    by = {r["period_end"][:7]: r for r in rows}
    return [by[m] for m in sorted(by)]


def catalog() -> tuple[list[dict], list[str]]:
    """(series with enough history, names of the series that are still too short)."""
    out, short = [], []
    for key, (name, unit, digits, freq, ref) in cfg.SERIES.items():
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
