"""Economic health score, 0 to 100. EXPERIMENTAL: see the backtest at the bottom and the score page.

Plain-English summary
---------------------
1. Each indicator gets 0 to 100 points from a fixed line between the points in ANCHORS. The lines meet the signal
   rules: 70 points is the border between Good and Watch closely, 40 is the border between Watch closely and Warning sign.
2. Points are averaged with the fixed WEIGHTS into five sub-scores, and into one overall score.
3. An indicator that is too old or cannot be judged is left out, never guessed. "Coverage" says how much of the total
   weight had usable data. Below MIN_COVERAGE no overall score is shown.
4. backtest() rebuilds the score for past months with the series that have a long history, and checks it against
   known bad periods and against later GDP growth. The result is published as it is, good or bad.
The weights are the site's own choice. They are not official.
"""
from __future__ import annotations

import datetime as dt
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from countries import cfg  # noqa: E402

MIN_COVERAGE = 70


def weights() -> dict[str, int]:
    return {k: w for _, _, g in cfg.SCORE_GROUPS for k, w in g.items()}


def points(key: str, x: float) -> float:
    a = cfg.ANCHORS[key]
    if x <= a[0][0]:
        return float(a[0][1])
    for (x0, y0), (x1, y1) in zip(a, a[1:]):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return float(a[-1][1])


def label(v: float) -> str:
    return "Strong" if v >= 70 else "Mixed" if v >= 55 else "Weak" if v >= 40 else "Poor"


def combine(inputs: dict[str, float | None]) -> dict:
    """inputs: indicator -> number to score, or None when it cannot be used."""
    groups, used, total = [], 0, 0.0
    for gid, name, members in cfg.SCORE_GROUPS:
        parts = [(k, w, points(k, inputs[k])) for k, w in members.items() if inputs.get(k) is not None]
        w = sum(p[1] for p in parts)
        s = sum(p[1] * p[2] for p in parts)
        used, total = used + w, total + s
        groups.append({"id": gid, "name": name, "weight": sum(members.values()), "coverage": round(w / sum(members.values()) * 100),
                       "score": round(s / w) if w else None})
    cov = used  # weights add up to 100
    return {"groups": groups, "coverage": cov, "score": round(total / used) if used and cov >= MIN_COVERAGE else None,
            "raw": total / used if used else None}


def current(readings: dict, signals: dict, stale: dict, read) -> dict:
    """read(key) returns the saved history as [(period end, value)]."""
    inputs, detail, weight = {}, [], weights()
    for key in weight:
        r, x, why = readings.get(key), None, ""
        if not r:
            why = "no data"
        elif stale.get(key):
            why = "too old"
        elif signals.get(key) in (None, "nodata"):
            why = "not enough history"
        elif key == cfg.POLICY:
            x = round(r["value"] - readings["cpi"]["value"], 2)
        elif key in cfg.SCORE_FROM_HISTORY:
            x = cfg.SCORE_FROM_HISTORY[key](read(key))
            why = "" if x is not None else "not enough history"
        elif key == cfg.SHARES:
            cutoff = (dt.date.fromisoformat(r["period_end"]) - dt.timedelta(days=90)).isoformat()
            past = [v for d, v in read(key) if d <= cutoff]
            x = round((r["value"] / past[-1] - 1) * 100, 1) if past else None
            why = "" if past else "not enough history"
        else:
            x = r["value"]
        inputs[key] = x
        detail.append({"key": key, "weight": weight[key], "input": x, "points": None if x is None else round(points(key, x)), "why": why,
                       "note": cfg.SCORE_NOTE.get(key, "")})
    out = combine(inputs)
    out.pop("raw")
    out["detail"] = detail
    out["label"] = label(out["score"]) if out["score"] is not None else "Not shown"
    return out


# --------------------------------------------------------------------------- backtest


def _ranks(xs):
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    out, i = [0.0] * len(xs), 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        for k in range(i, j + 1):
            out[order[k]] = (i + j) / 2
        i = j + 1
    return out


def spearman(a, b):
    return statistics.correlation(_ranks(a), _ranks(b)) if len(a) > 2 else float("nan")


def monthly_scores(hist: dict[str, dict[str, float]]) -> list[tuple[str, float]]:
    """[(month 'YYYY-MM', score)] using only BACKTEST_SERIES. GDP of a quarter is used for its three months."""
    q_end = {1: 3, 2: 3, 3: 3, 4: 6, 5: 6, 6: 6, 7: 9, 8: 9, 9: 9, 10: 12, 11: 12, 12: 12}
    monthly = [k for k in cfg.BACKTEST_SERIES if k != "gdp"]
    months = sorted(set.intersection(*(set(hist[k]) for k in monthly)))
    out = []
    for m in months:
        y, mm = int(m[:4]), int(m[5:])
        g = hist["gdp"].get(f"{y}-{q_end[mm]:02d}")
        if g is None:
            continue
        inputs = {k: None for k in weights()} | {k: hist[k][m] for k in monthly} | {"gdp": g}
        out.append((m, combine(inputs)["raw"]))
    return out


def backtest(read) -> dict:
    """read(key) returns history rows. Tests were fixed before looking at the result:
    1. In each known bad period, is the average score at least 10 points below the median of all months?
    2. Does the score go together with GDP growth two quarters later, better than GDP growth itself does?"""
    hist = {k: {r["period_end"][:7]: r["value"] for r in read(k)} for k in cfg.BACKTEST_SERIES}
    for k in cfg.SCORE_FROM_HISTORY:  # judged as in current(), with what was known up to each month
        rows = sorted(hist[k].items())
        judged = {m: cfg.SCORE_FROM_HISTORY[k]([(d + "-28", v) for d, v in rows[max(0, i - 15):i + 1]]) for i, (m, _) in enumerate(rows)}
        hist[k] = {m: v for m, v in judged.items() if v is not None}
    scores = monthly_scores(hist)
    if len(scores) < 100:
        raise ValueError(f"backtest needs at least 100 months, got {len(scores)}")
    vals = dict(scores)
    med = statistics.median(vals.values())
    events = []
    for name, a, b, shock in cfg.STRESS:
        inside = [v for m, v in scores if a <= m <= b]
        if inside:
            avg = statistics.mean(inside)
            events.append({"name": name, "from": a, "to": b, "average": round(avg), "gap": round(avg - med),
                           "expected": shock, "flagged": avg <= med - 10})
    quarters = [m for m, _ in scores if m[5:] in ("03", "06", "09", "12")]

    def ahead(m, q):
        y, mm = int(m[:4]), int(m[5:]) + 3 * q
        return f"{y + (mm - 1) // 12}-{(mm - 1) % 12 + 1:02d}"

    def relation(skip_covid):
        pairs = [(vals[m], hist["gdp"][m], hist["gdp"][ahead(m, 2)]) for m in quarters if ahead(m, 2) in hist["gdp"]
                 and not (skip_covid and ("2019-09" <= m <= "2021-06"))]
        return {"quarters": len(pairs), "score": round(spearman([p[0] for p in pairs], [p[2] for p in pairs]), 2),
                "gdp": round(spearman([p[1] for p in pairs], [p[2] for p in pairs]), 2)}
    rel, rel_calm = relation(False), relation(True)
    caught = [e for e in events if e["expected"] and e["flagged"]]
    expected = [e for e in events if e["expected"]]
    passed_events = len(caught) == len(expected)
    passed_lead = rel_calm["score"] >= 0.3 and rel_calm["score"] > rel_calm["gdp"]
    return {
        "months": len(scores), "first": scores[0][0], "last": scores[-1][0], "median": round(med),
        "weightTested": sum(weights()[k] for k in cfg.BACKTEST_SERIES), "events": events, "caught": len(caught), "expected": len(expected),
        "relation": rel, "relationWithoutCovid": rel_calm, "passedEvents": passed_events, "passedLead": passed_lead,
        "series": [[m, round(v, 1)] for m, v in scores],
    }


if __name__ == "__main__":
    import history
    b = backtest(history.read)
    print({k: v for k, v in b.items() if k not in ("series", "events")})
    for e in b["events"]:
        print(e)
