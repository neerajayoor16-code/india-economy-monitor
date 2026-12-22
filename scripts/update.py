"""The update pipeline: fetch -> check -> signal -> text -> save -> report -> build.

Plain-English summary
---------------------
1. Read what the site shows now (data/latest.json).
2. Ask every source for new numbers. A source that fails keeps its old number.
3. Check each new number (rules.validate_reading). A failed check keeps the old number.
4. Recompute every signal and the economic phase from the numbers.
5. Write card text for numbers that changed: AI text if enabled and it passes all checks,
   otherwise plain fill-in text. Unchanged numbers keep their text.
6. Save data files, add new points to data/history/, write logs/run-<time>.json and
   reports/last-run.md (the "what changed" report), then rebuild the site.

Exit codes: 0 = all fine, 2 = finished but something needs a human look (alerts), 1 = crashed.

Run:  python scripts/update.py                 (all sources, AI text if ANTHROPIC_API_KEY is set)
      python scripts/update.py --no-ai         (fill-in text only)
      python scripts/update.py --light         (skip the slow survey search; used on most runs)
      python scripts/update.py --offline       (no fetching; recompute and rebuild from saved data)
      python scripts/update.py --country usa   (United States; can = Canada; ind = India, the default)
GitHub starts scripts/run_all.py, which runs all countries that are due.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import countries  # noqa: E402
import cyclecurve  # noqa: E402
import extras  # noqa: E402
import history  # noqa: E402
import insights  # noqa: E402
import rules  # noqa: E402
import score  # noqa: E402
import textgen  # noqa: E402
from countries import cfg  # noqa: E402
from fetchers import FetchError, NoNewRelease, SourceRefused  # noqa: E402

LOGS = ROOT / "logs"
REPORTS = ROOT / "reports"  # India; the other countries have a folder of their own in it


def load(name, default):
    p = countries.data_dir() / name
    return json.loads(p.read_text("utf8")) if p.exists() else default


def save(name, obj):
    (countries.data_dir() / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", "utf8")


def read_history(key: str) -> list[tuple[str, float]]:
    return [(r["period_end"], r["value"]) for r in history.read(key)]


def fingerprint(r: dict) -> str:
    return f"{r['value']}|{r['period_end']}|{r.get('previous')}"


# --------------------------------------------------------------------------- steps
def fetch_all(state: dict, light: bool, log: list) -> dict[str, dict]:
    """Return new readings by indicator. Sources are asked side by side (4 at a time), so one slow site does not
    hold up the others. Every source's outcome and time in seconds goes into the log."""
    if light:
        os.environ["IEM_SKIP_PROBE"] = "1"  # light runs only read the feeds; the full survey search runs once a day

    def one(item):
        name, fn = item
        t0 = time.monotonic()
        entry, readings = {"group": name}, {}
        try:
            readings = fn(state.get("readings", {}))
            entry.update(outcome="ok", indicators=sorted(readings))
        except NoNewRelease as e:
            entry.update(outcome="no_new_release", message=str(e))
        except SourceRefused as e:
            entry.update(outcome="refused", message=str(e))
        except FetchError as e:
            entry.update(outcome="error", message=str(e))
        except Exception as e:  # a bug, not a source problem: record it loudly
            entry.update(outcome="bug", message=f"{type(e).__name__}: {e}", trace=traceback.format_exc(limit=3))
        entry["seconds"] = round(time.monotonic() - t0, 1)
        print(f"  {entry['seconds']:>6}s  {name}: {entry['outcome']}", file=sys.stderr, flush=True)
        return entry, readings
    found = {}
    with ThreadPoolExecutor(4) as ex:
        for entry, readings in ex.map(one, cfg.GROUPS.items()):
            log.append(entry)
            for k, r in readings.items():
                found[k] = r.to_dict()
    return found


def apply_readings(state: dict, found: dict, now_iso: str, changes: list, alerts: list) -> None:
    readings, status = state.setdefault("readings", {}), state.setdefault("status", {})
    for key, new in found.items():
        st = status.setdefault(key, {})
        st["last_checked"] = now_iso
        old = readings.get(key)
        verdict = rules.validate_reading(new, old)
        if not verdict.accept:
            st["last_error"] = f"rejected: {verdict.reason}"
            alerts.append(f"{key}: new value rejected ({verdict.reason}); the old value stays on the site")
            continue
        st.pop("last_error", None)
        if old and fingerprint(old) == fingerprint(new):
            continue  # nothing new
        readings[key] = new
        st["last_updated"] = now_iso
        what = "revised" if verdict.revised else ("new" if not old else "updated")
        changes.append({"indicator": key, "kind": what, "from": old and old["display"], "to": new["display"],
                        "period": new["period_label"]})


def ensure_history(state: dict, today: str) -> list[dict]:
    """Save every shown reading, the source's current version of the previous period, and any series the source
    returns in full (OECD CLI: all months since 2005; unemployment: 6 months). Returns the revisions found.
    A revision keeps the first value we saw (see scripts/history.py)."""
    revisions = []
    for key, r in state.get("readings", {}).items():
        points = []
        for label, value in (r.get("details") or {}).get("history") or []:
            if key == "oecd_cli":  # "2026-10"
                y, m = map(int, label.split("-"))
                label = dt.date(y, m, 1).strftime("%b %Y")
            end = history.label_to_end(label)
            if end:
                points.append((end, round(float(value), 2), label))
        prev_end = history.label_to_end(r.get("previous_label") or "")
        if prev_end and r.get("previous") is not None:
            points.append((prev_end, r["previous"], r["previous_label"]))
        points.append((r["period_end"], r["value"], r["period_label"].replace(" (expected)", "")))
        found = (history.refresh if key in cfg.FULL_SERIES else history.upsert)(key, points, today)
        revisions += [x for x in found if key not in cfg.QUIET_REVISIONS or key == "oecd_cli" or x["period_label"] == r.get("previous_label")]
        if key in cfg.EXTRA_LEVELS:
            name, field = cfg.EXTRA_LEVELS[key]
            level = (r.get("details") or {}).get(field)
            if level:
                history.upsert(name, [(r["period_end"], level, r["period_label"])], today)
    return revisions


def compute_signals(state: dict) -> dict[str, dict]:
    readings, out = state["readings"], {}
    for key in cfg.INDICATOR_IDS:
        r = readings.get(key)
        if r:
            sig, reason = rules.signal_for(key, r, readings, read_history(key))
            out[key] = {"signal": sig, "reason": reason}
    return out


def stale_flags(state: dict, today: dt.date, alerts: list) -> dict[str, str]:
    flags = {}
    for key in cfg.INDICATOR_IDS:
        r = state["readings"].get(key)
        if not r:
            flags[key] = "no data yet"
            alerts.append(f"{key}: no reading at all")
            continue
        age = (today - dt.date.fromisoformat(r["period_end"])).days
        if age > cfg.MAX_AGE_DAYS[key]:
            flags[key] = f"older than expected ({age} days since the period ended)"
            alerts.append(f"{key}: too old, the last period ended {r['period_end']} (limit {cfg.MAX_AGE_DAYS[key]} days); "
                          f"last error: {state['status'].get(key, {}).get('last_error', 'none')}")
    return flags


def write_texts(state: dict, explainers: dict, signals: dict, use_ai: bool, alerts: list, changes: list) -> None:
    texts = state.setdefault("texts", {})
    writer = None
    if use_ai:
        try:
            import write_text
            writer = write_text.AIWriter()
        except Exception as e:
            alerts.append(f"AI text is on but could not start ({type(e).__name__}: {e}); fill-in text used")
    for key in cfg.INDICATOR_IDS:
        r = state["readings"].get(key)
        if not r:
            continue
        fp = fingerprint(r) + "|" + signals[key]["signal"] + "|" + textgen.TEXT_VERSION + ("|ai" if writer else "")
        if texts.get(key, {}).get("fingerprint") == fp:
            continue
        ex = explainers[key]
        result, source = None, "template"
        if writer:
            try:
                result, problems = writer.write(key, ex, r, signals[key])
                if problems:
                    alerts.append(f"{key}: AI text rejected ({'; '.join(problems)}); fill-in text used")
                    result = None
                else:
                    source = "ai"
            except Exception as e:
                alerts.append(f"{key}: AI text failed ({type(e).__name__}: {e}); fill-in text used")
                result = None
        if result is None:
            result = textgen.template_texts(key, ex["name"], r, signals[key]["signal"], signals[key]["reason"], ex["exampleGeneric"])
        texts[key] = {**result, "fingerprint": fp, "writer": source}
        changes.append({"indicator": key, "kind": f"text ({source})", "to": result["summary"]})


def compose_page_data(state: dict, explainers: dict, signals: dict, stale: dict) -> list[dict]:
    """The list the page script uses (same fields as before, plus a few new ones)."""
    out = []
    for key in cfg.INDICATOR_IDS:
        ex, r, t, s = explainers[key], state["readings"].get(key), state["texts"].get(key, {}), signals.get(key)
        if not r or not s:
            raise SystemExit(f"cannot build: {key} has no reading or signal")
        out.append({
            "id": ex["id"], "key": key, "step": ex["step"], "stepLabel": textgen.STEP_LABEL[ex["step"]],
            "name": ex["name"], "value": r["display"], "period": r["period_label"],
            "signal": s["signal"], "signalLabel": rules.LABEL[s["signal"]],
            "summary": t["summary"], "officialSource": r["source_name"], "sourceUrl": r["source_url"],
            "plainEnglishDefinition": ex["plainEnglishDefinition"], "whyItMatters": ex["whyItMatters"],
            "everydayIndianExample": t["everydayIndianExample"], "goodOrBadVerdict": t["goodOrBadVerdict"],
            "periodEnd": r["period_end"], "lastChecked": state["status"].get(key, {}).get("last_checked", "")[:10],
            "stale": stale.get(key, ""),
        })
    return out


# "You are here" marker: only the x position of each phase is chosen here (middle of the phase zone;
# late expansion sits just before the peak). The height always comes from the curve itself.
MARKER_X = {"recovery": 160, "expansion": 334, "late_expansion": 386, "slowdown": 510, "contraction": 684}


def marker_xy(phase: str) -> tuple[int, float]:
    x = MARKER_X[phase]
    return x, round(cyclecurve.curve_y(x), 2)
STEP_HEAD = {"past": "🔎 *Past / lagging:*", "present": "⚡ *Present / coincident:*", "future": "🔦 *Future / leading:*"}


def compose_site(state: dict, explainers: dict, signals: dict, calendar: dict, today: dt.date, alerts: list,
                 stale: dict | None = None) -> dict:
    readings, phase = state["readings"], state["phase"]
    names = {k: explainers[k]["name"] for k in cfg.INDICATOR_IDS}
    by = {s: [k for k in cfg.INDICATOR_IDS if signals.get(k, {}).get("signal") == s] for s in ("good", "watch", "warn", "nodata")}
    counts = {**{s: len(by[s]) for s in by}, "total": len(cfg.INDICATOR_IDS)}
    summary = (f"{phase['reason'][0].upper() + phase['reason'][1:]}. {counts['good']} of {counts['total']} indicators are in good shape."
               + (f" Warning signs: {', '.join(names[k] for k in by['warn'])}." if by["warn"] else "")
               + (f" Watch closely: {', '.join(names[k] for k in by['watch'])}." if by["watch"] else "")
               + (f" Not enough data to judge: {', '.join(names[k] for k in by['nodata'])}." if by["nodata"] else ""))
    flat = {k: v["signal"] for k, v in signals.items()}
    evidence = {side: [{"key": k, "name": names[k], "signal": flat.get(k, rules.NODATA)} for k in keys]
                for side, keys in rules.evidence_for(phase["key"], flat).items()}

    def pct(x, g):
        return round(min(max((x - g["min"]) / (g["max"] - g["min"]) * 100, 0), 100), 1)
    gauges = []
    for g in cfg.GAUGES:
        r, s = readings[g["key"]], signals[g["key"]]["signal"]
        gauges.append({
            "id": explainers[g["key"]]["id"], "name": names[g["key"]], "signal": s, "signalLabel": rules.LABEL[s],
            "period": f"{r['period_label']} ({cfg.SOURCE_SHORT.get(r['source_name'], r['source_name'].split(' ')[0].rstrip(','))})", "display": r["display"].replace(" YoY", ""),
            "zoneLeft": pct(g["zone"][0], g), "zoneWidth": round(pct(g["zone"][1], g) - pct(g["zone"][0], g), 1),
            "refLeft": pct(g["ref"], g), "refTitle": g["refTitle"], "dotLeft": pct(r["value"], g), "axis": g["axis"],
        })

    upcoming = [e for e in calendar["events"] if dt.date.fromisoformat(e["end"]) >= today - dt.timedelta(days=2)]
    if len(upcoming) < 4:
        alerts.append(f"calendar: only {len(upcoming)} upcoming release dates known; {cfg.CALENDAR_ALERT}")
    signposts = []
    for e in upcoming[:4]:
        s, en = dt.date.fromisoformat(e["start"]), dt.date.fromisoformat(e["end"])
        label = s.strftime("%b %-d, %Y") if s == en else f"{s.strftime('%b %-d')} to {en.strftime('%-d, %Y')}"
        signposts.append({**e, "dateLabel": label})

    mk = "late_expansion" if phase["headline"] == "Late-stage expansion" else phase["key"]
    mx, my = marker_xy(mk)
    pill_x = min(max(mx - 71, 60), 640)
    as_of = today.strftime("%B %-d, %Y")
    wa = [f"{cfg.T['share_head']} ({today.strftime('%b %-d, %Y')})", "",
          f"📍 *Verdict: {phase['headline']}*", phase["reason"][0].upper() + phase["reason"][1:] + ".", "",
          f"📊 *Scorecard:* {counts['good']} Good | {counts['watch']} Watch closely | {counts['warn']} Warning signs"
          + (f" | {counts['nodata']} Insufficient data" if counts["nodata"] else "")]
    for step in ("past", "present", "future"):
        wa += ["", STEP_HEAD[step]]
        wa += [f"- {names[k]}: {readings[k]['display']} ({rules.LABEL[signals[k]['signal']]})"
               for k in cfg.INDICATOR_IDS if explainers[k]["step"] == step and k in readings]
    if signposts:
        wa += ["", "🗓️ *Watch next:* " + " | ".join(f"{p['dateLabel']} {p['title']}" for p in signposts)]
    return {
        "asOf": as_of, "phaseKey": phase["key"], "phaseHeadline": phase["headline"], "verdictSummary": summary,
        "counts": counts, "gauges": gauges, "signposts": signposts, "whatsapp": "\n".join(wa),
        "wave": {"d": cyclecurve.path_d()},
        "marker": {"x": mx, "y": my, "pillX": pill_x, "lineX": pill_x + 71, "label": f"You are here: {phase['headline']}"},
        "youAreHereBadge": f"You are here ({today.strftime('%b %Y')})",
        "phaseReason": phase["reason"][0].upper() + phase["reason"][1:] + ".",
        "risks": state.get("risks", []), "evidence": evidence,
        "monthly": insights.monthly_changes(state, names, signals, today),
        "score": score.current(state["readings"], flat, stale or {}, read_history),
        "context": extras.context_rows(),
    }


def reports_dir() -> Path:
    p = REPORTS / cfg.SLUG if cfg.SLUG else REPORTS
    p.mkdir(parents=True, exist_ok=True)
    return p


def write_alerts(alerts: list) -> None:
    """reports/alerts.md holds only what is wrong now, without dates or counters. The workflow posts to GitHub
    only when this file changes, and closes the alert issue when it says None."""
    (reports_dir() / "alerts.md").write_text("\n".join(f"- {a}" for a in sorted(set(alerts))) + "\n" if alerts else "None\n", "utf8")


def write_report(now: dt.datetime, log: list, changes: list, alerts: list, phase: tuple) -> Path:
    lines = [f"# {cfg.NAME}: update run {now.strftime('%d %b %Y, %H:%M')} {cfg.TZ_NAME}", "",
             f"Phase: **{phase[1]}** ({phase[2]})", ""]
    lines += ["## Changes", ""] + ([f"- {c['indicator']}: {c['kind']}: {c.get('from') or ''} → {c['to']}" for c in changes] or ["- None"])
    lines += ["", "## Alerts (need a human look)", ""] + ([f"- {a}" for a in alerts] or ["- None"])
    lines += ["", "## Sources", ""] + [f"- {x['group']}: {x['outcome']}" + (f" ({x.get('message', '')[:160]})" if x.get("message") else "") for x in log]
    lines += ["", "To undo this run: revert its commit in GitHub (Commits → this commit → Revert)."]
    p = reports_dir() / "last-run.md"
    p.write_text("\n".join(lines) + "\n", "utf8")
    return p


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-ai", action="store_true")
    ap.add_argument("--light", action="store_true")
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--country", choices=countries.CODES, default="ind")
    args = ap.parse_args()
    countries.use(args.country)

    now = dt.datetime.now(cfg.TZ)
    # Saved check times are dates only, so a run that finds nothing new changes no committed file
    # (exact times are in the run log).
    today = now.date()
    now_iso = today.isoformat()
    state = load("latest.json", {"readings": {}, "status": {}, "texts": {}, "signals": {}})
    explainers = load("explainers.json", None)
    if not explainers or set(explainers) != set(cfg.INDICATOR_IDS):
        print(f"FAILED: {countries.data_dir()}/explainers.json must describe exactly the {len(cfg.INDICATOR_IDS)} indicators", file=sys.stderr)
        return 1

    log, changes, alerts = [], [], []
    if not args.offline:
        found = fetch_all(state, args.light, log)
        apply_readings(state, found, now_iso, changes, alerts)
        for x in log:
            if x["outcome"] in ("error", "refused", "bug"):
                for k in cfg.GROUP_INDICATORS[x["group"]]:
                    st = state["status"].setdefault(k, {})
                    st["last_error"], st["last_checked"] = x["message"], now_iso
        cfg.refresh(state, today, args.light, log)
    for rv in ensure_history(state, now_iso):
        changes.append({"indicator": rv["series"], "kind": f"revised for {rv['period_label']}", "from": rv["from"], "to": rv["to"]})
    missing = [f"the number for {k}" for k in cfg.INDICATOR_IDS if k not in state["readings"]] + cfg.waiting()
    if missing:  # a new country goes live only when everything is there; a page with holes helps nobody
        alerts.append(f"{cfg.NAME} is not shown yet. Still missing: {'; '.join(missing)}")
        alerts += [f"{x['group']}: {x['message'][:200]}" for x in log if x["outcome"] in ("error", "refused", "bug") and not x["group"].startswith("extra_")]
        state["last_run"] = now_iso
        save("latest.json", state)
        for name in ("indicators.json", "site.json"):  # without them countries.ready() says no, and no page links to this country
            (countries.data_dir() / name).unlink(missing_ok=True)
        write_alerts(alerts)
        print("\n".join(alerts), file=sys.stderr)
        return 2
    signals = compute_signals(state)
    state["signals"] = signals
    stale = stale_flags(state, today, alerts)
    risks = rules.risks_for(state["readings"], {k: v["signal"] for k, v in signals.items()})
    phase = rules.phase_for(state["readings"].get("oecd_cli"), risks)
    state["risks"] = risks
    use_ai = not args.no_ai and bool(os.environ.get("ANTHROPIC_API_KEY"))
    write_texts(state, explainers, signals, use_ai, alerts, changes)
    state["phase"] = {"key": phase[0], "headline": phase[1], "reason": phase[2]}
    state["last_run"] = now_iso

    for x in log:
        if x["outcome"] == "bug":
            alerts.append(f"BUG in {x['group']}: {x['message']}")
        elif x["outcome"] == "error" and not x["group"].startswith("extra_"):
            alerts.append(f"{x['group']}: {x['message'][:200]}")
    save("latest.json", state)
    save("indicators.json", compose_page_data(state, explainers, signals, stale))
    save("site.json", compose_site(state, explainers, signals, extras.calendar(), today, alerts, stale))
    insights.log_changes(changes, now)
    write_alerts(alerts)
    LOGS.mkdir(exist_ok=True)
    (LOGS / f"run-{countries.active()}-{now.strftime('%Y%m%d-%H%M')}.json").write_text(
        json.dumps({"time": now_iso, "sources": log, "changes": changes, "alerts": alerts}, ensure_ascii=False, indent=1), "utf8")
    report = write_report(now, log, changes, alerts, phase)

    import build
    try:
        build.build(build.OUT)
    except build.BuildError as e:
        print(f"BUILD FAILED: {e}", file=sys.stderr)
        return 1
    print(report.read_text("utf8"))
    return 2 if alerts else 0


if __name__ == "__main__":
    sys.exit(main())
