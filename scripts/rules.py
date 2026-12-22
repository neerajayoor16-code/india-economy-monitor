"""Checks, risks and the phase rule. The limits themselves are in each country's file (countries/).

Plain-English summary
---------------------
validate_reading(): a new number is accepted only if
  1. it is a real number inside a sane range for that indicator,
  2. its period is not older than the number we already show, and
  3. it did not jump more than a set limit since the last accepted number.
  A failed check stops that one indicator from updating and raises an alert.

signal_for(): turns a number into Good / Watch closely / Warning sign with fixed thresholds.
  Each country has its own limits: official targets where they exist, and the site owner's stated judgment
  for the rest (see the methodology page).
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

from countries import cfg
from countries.signals import GOOD, LABEL, NODATA, WARN, WATCH  # noqa: F401

# --------------------------------------------------------------------------- validation


@dataclass
class Verdict:
    accept: bool
    reason: str
    revised: bool = False


def validate_reading(new: dict, old: dict | None) -> Verdict:
    key = new.get("indicator")
    if key not in cfg.SANE_RANGE:
        return Verdict(False, f"unknown indicator {key!r}")
    v = new.get("value")
    if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v):
        return Verdict(False, f"value is not a finite number: {v!r}")
    lo, hi = cfg.SANE_RANGE[key]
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
    if key in cfg.MAX_JUMP_RELATIVE:
        if ov and abs(v / ov - 1) > cfg.MAX_JUMP_RELATIVE[key]:
            return Verdict(False, f"moved {abs(v / ov - 1):.0%} since last value {ov} (limit {cfg.MAX_JUMP_RELATIVE[key]:.0%})")
    elif abs(v - ov) > cfg.MAX_JUMP[key]:
        return Verdict(False, f"moved {abs(v - ov):g} since last value {ov} (limit {cfg.MAX_JUMP[key]:g})")
    if new_end == old_end:
        if v == ov:
            return Verdict(True, "unchanged")
        return Verdict(True, f"revised from {ov} to {v}", revised=True)
    return Verdict(True, "new period")


# --------------------------------------------------------------------------- signals
signal_for = lambda *a: cfg.signal_for(*a)  # noqa: E731  (each country's file has its own limits)


# --------------------------------------------------------------------------- risks (with a direction)
OVERHEATING = {"inflation_up", "credit_hot"}


def risks_for(readings: dict[str, dict], signals: dict[str, str]) -> list[dict]:
    """Active risks as [{key, label, level: moderate|high, reason}]. An empty list means none is active."""
    out = []

    def add(key, label, level, reason):
        out.append({"key": key, "label": label, "level": level, "reason": reason})
    lim = cfg.RISK
    cpi, credit = (readings.get(k, {}).get("value") for k in ("cpi", "bank_credit"))
    main = lim["hot"][0][2]
    slow, healthy_lo, healthy_hi, fast = lim["credit"]
    hot = [f"{name} is {readings[k]['value']:g}%" for k, limit, name in lim["hot"] if readings.get(k, {}).get("value") is not None and readings[k]["value"] > limit]
    if hot:
        add("inflation_up", "Inflationary pressure", "high" if cpi is not None and cpi > lim["very_hot"] else "moderate", " and ".join(hot))
    if cpi is not None and cpi < lim["low"]:
        add("inflation_down", "Weak price growth", "high" if cpi < lim["very_low"] else "moderate", f"{main} is only {cpi:g}%")
    if credit is not None and credit > healthy_hi:
        add("credit_hot", "Credit overheating", "high" if credit > fast else "moderate", f"bank credit is growing {credit:g}%")
    if credit is not None and credit < healthy_lo:
        add("credit_slow", "Credit slowdown", "high" if credit < slow else "moderate", f"bank credit is growing only {credit:g}%")
    weak = [k for k in cfg.ACTIVITY if signals.get(k) in (WATCH, WARN)]
    warn = [k for k in weak if signals[k] == WARN]
    if len(weak) >= lim["weak"]:
        add("demand_weak", "Weak demand", "high" if len(weak) >= lim["very_weak"] or len(warn) >= 2 else "moderate",
            f"{len(weak)} of {len(cfg.ACTIVITY)} activity indicators are not in good shape")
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


def evidence_for(phase_key: str, signals: dict[str, str]) -> dict[str, list[str]]:
    """Which other indicators agree with the phase? The CLI itself is left out, because it sets the phase.
    Good readings support an improving economy; the rest support a weakening one. No data counts for neither side."""
    improving = phase_key in ("expansion", "recovery")
    out = {"supports": [], "conflicts": [], "unknown": []}
    for k in cfg.EVIDENCE_KEYS:
        sig = signals.get(k, NODATA)
        if sig == NODATA:
            out["unknown"].append(k)
        else:
            out["supports" if (sig == GOOD) == improving else "conflicts"].append(k)
    return out


# --------------------------------------------------------------------------- better or worse?


SMALL_MOVE_DEFAULT = 0.5  # growth rates in %


def improvement(key: str, old: float, new: float) -> str:
    """'better', 'worse', 'same' (little changed) or 'neutral'."""
    if new == old or (key not in cfg.NO_DIRECTION and abs(new - old) < cfg.SMALL_MOVE.get(key, SMALL_MOVE_DEFAULT) - 1e-9):
        return "same"
    if key in cfg.NO_DIRECTION:
        return "neutral"
    if key in cfg.TARGET:
        a, b = abs(old - cfg.TARGET[key]), abs(new - cfg.TARGET[key])
        return "same" if abs(a - b) < 1e-9 else ("better" if b < a else "worse")
    return "better" if (new > old) != (key in cfg.LOWER_IS_BETTER) else "worse"
