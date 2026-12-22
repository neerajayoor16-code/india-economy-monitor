"""Validation limits, signal rules and the phase rule. All judgment calls live in this one file.

Plain-English summary
---------------------
validate_reading(): a new number is accepted only if
  1. it is a real number inside a sane range for that indicator,
  2. its period is not older than the number we already show, and
  3. it did not jump more than a set limit since the last accepted number.
  A failed check stops that one indicator from updating and raises an alert.

signal_for(): turns a number into Good / Watch closely / Warning sign with fixed thresholds.
  Sources of the thresholds: the existing gauges (RBI 2-6% inflation band, credit 12-16% healthy,
  OECD CLI 100 line) and, for the rest, the site owner's stated judgment (see methodology page).
  If a rule cannot be applied (for example, not enough history), the status is "Insufficient data".
  It is never shown as Good, Watch closely or Warning sign.

risks_for(): the DIRECTION of each risk (too hot or too cold), because a Watch closely signal alone
  does not say which side of the healthy band the number is on.

phase_for(): the OECD four-phase rule on the CLI. "Late-stage" is added only for overheating risks.
evidence_for(): which indicators support the phase and which disagree with it.
improvement(): did a number move in a better or a worse direction?
"""
from __future__ import annotations

import datetime as dt
import math
from dataclasses import dataclass

# --------------------------------------------------------------------------- validation
SANE_RANGE = {  # (min, max) of the main value
    "cpi": (-5, 20), "wpi": (-15, 30), "unemployment": (1, 15), "bank_credit": (-5, 40),
    "repo_rate": (2, 12), "core_industries": (-20, 30), "iip": (-25, 30), "rail_freight": (-30, 40),
    "gst": (-30, 60), "vehicles": (-50, 80), "gdp": (-25, 25), "nifty": (5_000, 100_000),
    "yield_spread": (-300, 600), "consumer_confidence": (50, 160), "industrial_outlook": (50, 160),
    "oecd_cli": (90, 110),
}
MAX_JUMP = {  # largest allowed change since the last accepted value (same unit as the value)
    "cpi": 3, "wpi": 6, "unemployment": 2, "bank_credit": 6, "repo_rate": 1.0, "core_industries": 15,
    "iip": 15, "rail_freight": 20, "gst": 30, "vehicles": 40, "gdp": 8, "yield_spread": 150,
    "consumer_confidence": 20, "industrial_outlook": 25, "oecd_cli": 2,
}
MAX_JUMP_RELATIVE = {"nifty": 0.15}  # 15% move


@dataclass
class Verdict:
    accept: bool
    reason: str
    revised: bool = False


def validate_reading(new: dict, old: dict | None) -> Verdict:
    key = new.get("indicator")
    if key not in SANE_RANGE:
        return Verdict(False, f"unknown indicator {key!r}")
    v = new.get("value")
    if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v):
        return Verdict(False, f"value is not a finite number: {v!r}")
    lo, hi = SANE_RANGE[key]
    if not lo <= v <= hi:
        return Verdict(False, f"value {v} outside the sane range {lo} to {hi}")
    try:
        new_end = dt.date.fromisoformat(new["period_end"])
    except (KeyError, TypeError, ValueError):
        return Verdict(False, f"bad period_end {new.get('period_end')!r}")
    if not old:
        return Verdict(True, "first reading")
    old_end = dt.date.fromisoformat(old["period_end"])
    if new_end < old_end:
        return Verdict(False, f"period {new_end} is older than the one shown ({old_end})")
    ov = old["value"]
    if key in MAX_JUMP_RELATIVE:
        if ov and abs(v / ov - 1) > MAX_JUMP_RELATIVE[key]:
            return Verdict(False, f"moved {abs(v / ov - 1):.0%} since last value {ov} (limit {MAX_JUMP_RELATIVE[key]:.0%})")
    elif abs(v - ov) > MAX_JUMP[key]:
        return Verdict(False, f"moved {abs(v - ov):g} since last value {ov} (limit {MAX_JUMP[key]:g})")
    if new_end == old_end:
        if v == ov:
            return Verdict(True, "unchanged")
        return Verdict(True, f"revised from {ov} to {v}", revised=True)
    return Verdict(True, "new period")


# --------------------------------------------------------------------------- signals
GOOD, WATCH, WARN, NODATA = "good", "watch", "warn", "nodata"
LABEL = {GOOD: "Good", WATCH: "Watch closely", WARN: "Warning sign", NODATA: "Insufficient data"}


def _bands(v: float, good: tuple, watch: list[tuple]) -> str:
    """good=(lo, hi) inclusive; watch=list of (lo, hi). Anything else is a warning."""
    if good[0] <= v <= good[1]:
        return GOOD
    if any(lo <= v <= hi for lo, hi in watch):
        return WATCH
    return WARN


INF = float("inf")


def signal_for(key: str, r: dict, latest: dict[str, dict], history: list[tuple[str, float]] | None = None) -> tuple[str | None, str]:
    """Return (signal or None, reason in plain English)."""
    v = r["value"]
    if key == "cpi":
        return _bands(v, (2, 4.5), [(4.5, 6), (-INF, 2)]), "RBI target 4%, tolerance band 2% to 6%"
    if key == "wpi":
        return _bands(v, (-1, 4), [(4, 8), (-INF, -1)]), "wholesale inflation above 8% feeds into retail prices"
    if key == "unemployment":
        prev = r.get("previous")
        rising = prev is not None and v - prev >= 0.3
        if v > 7 or (prev is not None and v - prev >= 0.8):
            return WARN, "high or sharply rising unemployment"
        return (WATCH, "unemployment rose 0.3 points or more") if rising or v > 5.5 else (GOOD, "low and not rising")
    if key == "bank_credit":
        return _bands(v, (12, 16), [(16, 20), (8, 12)]), "healthy credit growth band 12% to 16%"
    if key == "repo_rate":
        cpi = latest.get("cpi", {}).get("value")
        if cpi is None:
            return NODATA, "needs CPI to judge the real policy rate"
        real = round(v - cpi, 2)
        if 0.5 <= real <= 2.5:
            return GOOD, f"real policy rate {real:+.2f} points (repo minus CPI) in the 0.5 to 2.5 band"
        if -1 <= real <= 4:
            return WATCH, f"real policy rate {real:+.2f} points (repo minus CPI) outside the 0.5 to 2.5 band"
        return WARN, f"real policy rate {real:+.2f} points (repo minus CPI) far from neutral"
    if key in ("core_industries", "iip"):
        return _bands(v, (4, INF), [(0, 4)]), "growth of 4% or more is healthy; below zero is a contraction"
    if key == "rail_freight":
        return _bands(v, (3, INF), [(0, 3)]), "freight growth of 3% or more signals active trade"
    if key == "gst":
        return _bands(v, (8, INF), [(0, 8)]), "gross GST growth of 8% or more signals strong spending"
    if key == "vehicles":
        return _bands(v, (5, INF), [(0, 5)]), "sales growth of 5% or more signals strong demand"
    if key == "gdp":
        return _bands(v, (6.5, INF), [(5, 6.5)]), "real growth of 6.5% or more is India's recent trend pace"
    if key == "nifty":
        if not history:
            return NODATA, "about 3 months of daily values are needed before the trend can be judged"
        cutoff = (dt.date.fromisoformat(r["period_end"]) - dt.timedelta(days=90)).isoformat()
        past = [val for d, val in history if d <= cutoff]
        if not past:
            return NODATA, "about 3 months of daily values are needed before the trend can be judged"
        change = v / past[-1] - 1
        if change >= -0.05:
            return GOOD, f"{change:+.1%} over about 3 months"
        return (WATCH if change >= -0.10 else WARN), f"{change:+.1%} over about 3 months"
    if key == "yield_spread":
        return _bands(v, (100, INF), [(0, 100)]), "a 10-year yield well above the repo rate signals normal growth expectations; below zero (inversion) is a warning"
    if key in ("consumer_confidence", "industrial_outlook"):
        return _bands(v, (110, INF), [(100, 110)]), "index above 100 means more optimists than pessimists; 110 or more is clearly positive"
    if key == "oecd_cli":
        rising = bool(r.get("details", {}).get("rising"))
        if v >= 100:
            return (GOOD, "above 100 and rising") if rising else (WATCH, "above 100 but falling")
        return (WATCH, "below 100 but rising") if rising else (WARN, "below 100 and falling")
    return None, "no rule"


# Plain-English version of signal_for(), shown on the methodology page. Keep it next to the code above
# and change both together.
RULES_DOC = {
    "cpi": "Good 2% to 4.5%. Watch closely 4.5% to 6%, or below 2%. Warning sign above 6% (RBI target 4%, tolerance band 2% to 6%).",
    "wpi": "Good -1% to 4%. Watch closely 4% to 8%, or below -1%. Warning sign above 8%.",
    "unemployment": "Good when 5.5% or lower and not rising by 0.3 points or more. Watch closely when above 5.5% or rising by 0.3 points or more. Warning sign above 7% or rising by 0.8 points or more.",
    "bank_credit": "Good 12% to 16%. Watch closely 8% to 12% or 16% to 20%. Warning sign below 8% or above 20%.",
    "repo_rate": "Judged on the real policy rate (repo rate minus CPI inflation). Good 0.5 to 2.5 points. Watch closely -1 to 0.5 or 2.5 to 4 points. Warning sign outside -1 to 4 points.",
    "core_industries": "Good at 4% growth or more. Watch closely 0% to 4%. Warning sign below 0%.",
    "iip": "Good at 4% growth or more. Watch closely 0% to 4%. Warning sign below 0%.",
    "rail_freight": "Good at 3% growth or more. Watch closely 0% to 3%. Warning sign below 0%.",
    "gst": "Judged on gross GST growth. Good at 8% or more. Watch closely 0% to 8%. Warning sign below 0%.",
    "vehicles": "Judged on sales growth. Good at 5% or more. Watch closely 0% to 5%. Warning sign below 0%.",
    "gdp": "Good at 6.5% real growth or more. Watch closely 5% to 6.5%. Warning sign below 5%.",
    "nifty": "Judged on the change over about 3 months. Good when down less than 5% (or up). Watch closely when down 5% to 10%. Warning sign when down more than 10%. Needs 3 months of history; until then it shows Insufficient data.",
    "yield_spread": "10-year government bond yield minus the repo rate. Good at 100 basis points or more. Watch closely 0 to 100. Warning sign below 0 (an inverted curve).",
    "consumer_confidence": "Good at 110 or more. Watch closely 100 to 110. Warning sign below 100 (more pessimists than optimists).",
    "industrial_outlook": "Good at 110 or more. Watch closely 100 to 110. Warning sign below 100.",
    "oecd_cli": "Good when above 100 and rising. Watch closely when above 100 but falling, or below 100 but rising. Warning sign when below 100 and falling.",
}
PHASE_DOC = ("The phase follows the OECD's rule on its composite leading indicator (CLI) for India: above 100 and rising means "
             "expansion; above 100 and falling means slowdown; below 100 and falling means contraction; below 100 and rising "
             "means recovery. An expansion is called late-stage only when there is an overheating risk: inflationary pressure or "
             "credit overheating. Weak prices or slow credit never count as overheating.")
RISK_DOC = [
    ("Inflationary pressure", "Moderate when retail inflation is above 4.5% or wholesale inflation is above 8%. High when retail inflation is above 6%."),
    ("Weak price growth", "Moderate when retail inflation is below 2%. High when it is below 0%."),
    ("Credit overheating", "Moderate when bank credit grows by more than 16%. High above 20%."),
    ("Credit slowdown", "Moderate when bank credit grows by less than 12%. High below 8%."),
    ("Weak demand", "Counts activity signals that are not Good (GDP, factory output, core industries, railway freight, GST, vehicles). Moderate at 2, high at 4 or when 2 are Warning signs."),
    ("Employment deterioration", "Moderate when the unemployment signal is Watch closely, high when it is a Warning sign."),
]


# --------------------------------------------------------------------------- risks (with a direction)
ACTIVITY = ["gdp", "iip", "core_industries", "rail_freight", "gst", "vehicles"]
OVERHEATING = {"inflation_up", "credit_hot"}


def risks_for(readings: dict[str, dict], signals: dict[str, str]) -> list[dict]:
    """Active risks as [{key, label, level: moderate|high, reason}]. An empty list means none is active."""
    out = []

    def add(key, label, level, reason):
        out.append({"key": key, "label": label, "level": level, "reason": reason})
    cpi, wpi, credit = (readings.get(k, {}).get("value") for k in ("cpi", "wpi", "bank_credit"))
    hot = []
    if cpi is not None and cpi > 4.5:
        hot.append(f"retail inflation is {cpi:g}%")
    if wpi is not None and wpi > 8:
        hot.append(f"wholesale inflation is {wpi:g}%")
    if hot:
        add("inflation_up", "Inflationary pressure", "high" if cpi is not None and cpi > 6 else "moderate", " and ".join(hot))
    if cpi is not None and cpi < 2:
        add("inflation_down", "Weak price growth", "high" if cpi < 0 else "moderate", f"retail inflation is only {cpi:g}%")
    if credit is not None and credit > 16:
        add("credit_hot", "Credit overheating", "high" if credit > 20 else "moderate", f"bank credit is growing {credit:g}%")
    if credit is not None and credit < 12:
        add("credit_slow", "Credit slowdown", "high" if credit < 8 else "moderate", f"bank credit is growing only {credit:g}%")
    weak = [k for k in ACTIVITY if signals.get(k) in (WATCH, WARN)]
    warn = [k for k in weak if signals[k] == WARN]
    if len(weak) >= 2:
        add("demand_weak", "Weak demand", "high" if len(weak) >= 4 or len(warn) >= 2 else "moderate",
            f"{len(weak)} of {len(ACTIVITY)} activity indicators are not in good shape")
    if signals.get("unemployment") in (WATCH, WARN):
        add("jobs", "Employment deterioration", "high" if signals["unemployment"] == WARN else "moderate",
            f"unemployment is {readings['unemployment']['value']:g}%")
    return out


# --------------------------------------------------------------------------- phase
def phase_for(cli: dict | None, risks: list[dict]) -> tuple[str, str, str]:
    """Return (phase key, headline, reason). OECD rule on the CLI level (vs 100) and direction.
    Only overheating risks (not weak prices or slow credit) make an expansion "late-stage"."""
    if not cli:
        raise ValueError("phase needs the OECD CLI reading")
    v, rising = cli["value"], bool(cli.get("details", {}).get("rising"))
    if v >= 100 and rising:
        key = "expansion"
    elif v >= 100:
        key = "slowdown"
    elif rising:
        key = "recovery"
    else:
        key = "contraction"
    reason = f"OECD leading index {v:.2f} is {'above' if v >= 100 else 'below'} 100 and {'rising' if rising else 'falling'}"
    headline = {"expansion": "Expansion", "slowdown": "Slowdown", "recovery": "Recovery", "contraction": "Contraction"}[key]
    heat = [r for r in risks if r["key"] in OVERHEATING]
    if key == "expansion" and heat:
        headline = "Late-stage expansion"
        reason += "; overheating signs: " + ", ".join(r["reason"] for r in heat)
    return key, headline, reason


EVIDENCE_KEYS = ACTIVITY + ["unemployment", "consumer_confidence", "industrial_outlook", "yield_spread", "nifty"]


def evidence_for(phase_key: str, signals: dict[str, str]) -> dict[str, list[str]]:
    """Which other indicators agree with the phase? The CLI itself is left out, because it sets the phase.
    Good readings support an improving economy; the rest support a weakening one. No data counts for neither side."""
    improving = phase_key in ("expansion", "recovery")
    out = {"supports": [], "conflicts": [], "unknown": []}
    for k in EVIDENCE_KEYS:
        sig = signals.get(k, NODATA)
        if sig == NODATA:
            out["unknown"].append(k)
        else:
            out["supports" if (sig == GOOD) == improving else "conflicts"].append(k)
    return out


# --------------------------------------------------------------------------- better or worse?
TARGET = {"cpi": 4.0, "wpi": 2.0, "bank_credit": 14.0}   # closer to the middle of the healthy band is better
LOWER_IS_BETTER = {"unemployment"}
NO_DIRECTION = {"repo_rate", "yield_spread"}             # a change is news, but not good or bad by itself


SMALL_MOVE = {  # moves smaller than this are "little changed": they are inside normal month-to-month noise
    "cpi": 0.1, "wpi": 0.2, "unemployment": 0.1, "gdp": 0.2, "oecd_cli": 0.05,
    "consumer_confidence": 1.0, "industrial_outlook": 1.0, "nifty": 250.0,
}
SMALL_MOVE_DEFAULT = 0.5  # growth rates in %


def improvement(key: str, old: float, new: float) -> str:
    """'better', 'worse', 'same' (little changed) or 'neutral'."""
    if new == old or (key not in NO_DIRECTION and abs(new - old) < SMALL_MOVE.get(key, SMALL_MOVE_DEFAULT) - 1e-9):
        return "same"
    if key in NO_DIRECTION:
        return "neutral"
    if key in TARGET:
        a, b = abs(old - TARGET[key]), abs(new - TARGET[key])
        return "same" if abs(a - b) < 1e-9 else ("better" if b < a else "worse")
    return "better" if (new > old) != (key in LOWER_IS_BETTER) else "worse"
