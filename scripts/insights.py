"""What changed this month.

Plain-English summary
---------------------
For each indicator: the latest value, the value before it, and whether the move is better or worse.
"Better" uses the fixed rules in rules.improvement(): for example, inflation moving closer to 4% is better, and
unemployment going down is better. Interest rates and yields are "neutral": a change is news, but not good or bad by itself.
Daily numbers (repo rate, yield gap, Nifty) are compared with the value about one month earlier.
"""
from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path

import history
import rules

DATA = Path(__file__).resolve().parent.parent / "data"
DAILY = {"repo_rate", "yield_spread", "nifty"}
NEW_WITHIN_DAYS = 31
SHOW = {
    "gst": lambda v: f"{v:+.1f}%", "vehicles": lambda v: f"{v:+.1f}%", "nifty": lambda v: f"{v:,.0f}",
    "yield_spread": lambda v: f"{v:+.0f} bps", "repo_rate": lambda v: f"{v:.2f}%", "oecd_cli": lambda v: f"{v:.2f}",
    "consumer_confidence": lambda v: f"{v:.1f}", "industrial_outlook": lambda v: f"{v:.1f}", "unemployment": lambda v: f"{v:.1f}%",
    "cpi": lambda v: f"{v:.2f}%", "wpi": lambda v: f"{v:.2f}%", "bank_credit": lambda v: f"{v:.2f}%", "gdp": lambda v: f"{v:.1f}%",
}
UNIT = {"nifty": "points", "yield_spread": "bps", "oecd_cli": "points", "consumer_confidence": "points", "industrial_outlook": "points"}


def _show(key, v):
    return SHOW.get(key, lambda x: f"{x:+.1f}%")(v)


def _change(key, old, new):
    d = new - old
    if key == "nifty":
        return f"{(new / old - 1) * 100:+.1f}%"
    if key == "yield_spread":
        return f"{d:+.0f} bps"
    # The difference of the two numbers as printed, so that a reader who checks the sum gets the same answer.
    printed = re.search(r"\.(\d+)", _show(key, new))
    digits = len(printed.group(1)) if printed else 0
    d = round(round(new, digits) - round(old, digits), digits)
    return f"{d:+.{digits}f} {UNIT.get(key, 'points')}" if d else "0"


def previous_point(key: str, rows: list[dict]) -> dict | None:
    if len(rows) < 2:
        return None
    if key in DAILY:
        cutoff = (dt.date.fromisoformat(rows[-1]["period_end"]) - dt.timedelta(days=28)).isoformat()
        past = [r for r in rows if r["period_end"] <= cutoff]
        return past[-1] if past else None
    return rows[-2]


def monthly_changes(state: dict, names: dict, signals: dict, today: dt.date) -> dict:
    rows = []
    for key, name in names.items():
        hist = [r for r in history.read(key) if r["period_end"] <= state["readings"][key]["period_end"]]
        prev = previous_point(key, hist)
        if not prev:
            rows.append({"key": key, "name": name, "move": "nodata", "latest": _show(key, state["readings"][key]["value"]),
                         "latestPeriod": state["readings"][key]["period_label"], "previous": "", "previousPeriod": "", "change": "",
                         "isNew": False, "signal": signals[key]["signal"]})
            continue
        last = hist[-1]
        updated = state["status"].get(key, {}).get("last_updated", "")[:10]
        rows.append({
            "key": key, "name": name, "move": rules.improvement(key, prev["value"], last["value"]),
            "latest": _show(key, last["value"]), "latestPeriod": last["period_label"],
            "previous": _show(key, prev["value"]), "previousPeriod": prev["period_label"],
            "change": _change(key, prev["value"], last["value"]), "signal": signals[key]["signal"],
            "isNew": bool(updated) and (today - dt.date.fromisoformat(updated)).days <= NEW_WITHIN_DAYS,
        })
    fresh = [r for r in rows if r["isNew"]]
    better, worse = [r for r in fresh if r["move"] == "better"], [r for r in fresh if r["move"] == "worse"]
    flat = [r for r in fresh if r["move"] == "neutral"]

    def phrase(r):
        return f"{r['name']} ({r['previous']} to {r['latest']})"
    text = {
        "improved": "; ".join(phrase(r) for r in better) or "No clear improvement in the last 31 days.",
        "worsened": "; ".join(phrase(r) for r in worse) or "No clear worsening in the last 31 days.",
        "watch": "; ".join(f"{x['label']}: {x['reason']}" for x in state.get("risks", [])) or "No risk rule is active.",
        "neutral": "; ".join(phrase(r) for r in flat),
    }
    order = {"worse": 0, "better": 1, "neutral": 2, "same": 3, "nodata": 4}
    rows.sort(key=lambda r: (not r["isNew"], order[r["move"]]))
    revised = []
    for key, name in names.items():
        for r in history.read(key):
            if r["revised_on"] and r["first_value"] is not None and (today - dt.date.fromisoformat(r["revised_on"])).days <= NEW_WITHIN_DAYS \
                    and key != "oecd_cli" and key not in DAILY:
                revised.append({"name": name, "period": r["period_label"], "from": _show(key, r["first_value"]), "to": _show(key, r["value"])})
    return {"rows": rows, "better": len(better), "worse": len(worse), "text": text, "revised": revised}


def log_changes(changes: list, now: dt.datetime) -> None:
    """Rolling list of the last 60 number changes, used by the RSS feed. Card-text changes are left out."""
    p = DATA / "changes.json"
    items = json.loads(p.read_text("utf8")) if p.exists() else []
    # Daily market moves are not news for a feed; a repo rate change is.
    new = [{**c, "time": now.isoformat(timespec="minutes")} for c in changes
           if (c["kind"] in ("new", "updated") or c["kind"].startswith("revised"))
           and c["from"] != c["to"] and c["indicator"] not in ("nifty", "yield_spread", "oecd_cli")]
    if new:
        p.write_text(json.dumps((new + items)[:60], ensure_ascii=False, indent=1) + "\n", "utf8")
