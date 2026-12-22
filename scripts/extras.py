"""Keeps data/extras.json and data/calendar_mospi.json fresh.

Plain-English summary
---------------------
These numbers add background. They never change a signal, the phase or the score, so a problem here is written
in the run report but never stops the update. The old number stays, with its own date shown on the page.
  - inflation by category and by state: fetched again when MoSPI publishes a new CPI month
  - rupee and reserves: every run
  - OECD series, monthly country numbers and MoSPI's release calendar: once a day (full runs)
  - World Bank and BIS country numbers: once a month. BIS also fills months missing in the repo rate history
"""
from __future__ import annotations

import datetime as dt
import json
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import history  # noqa: E402
from fetchers import NoNewRelease, SourceRefused  # noqa: E402
from fetchers import extras as fx  # noqa: E402
from fetchers import rbi, release_calendar  # noqa: E402
from fetchers.common import FetchError, get_once  # noqa: E402

DATA = Path(__file__).resolve().parent.parent / "data"

# key: (name, unit, how to show it, sane range, source, plain meaning)
CONTEXT = {
    "food_inflation": ("Food inflation", "%", "{:.2f}% YoY", (-10, 30), "MoSPI", "How fast food prices are rising. Food is the largest part of most household budgets."),
    "rural_inflation": ("Rural inflation", "%", "{:.2f}% YoY", (-5, 20), "MoSPI", "Retail inflation in villages. When it is above the national rate, rural budgets are squeezed more."),
    "usd_inr": ("Rupees per US dollar", "Rs", "Rs. {:.2f}", (40, 200), "RBI reference rate", "A higher number means a weaker rupee: imports such as fuel cost more."),
    "fx_reserves": ("Foreign exchange reserves", "US$ bn", "US$ {:.1f} bn", (200, 1500), "RBI weekly supplement", "Dollars, gold and other assets RBI holds. More reserves mean more protection in a crisis."),
    "bond_10y": ("10-year government bond yield", "%", "{:.2f}%", (3, 15), "OECD (monthly average)", "The rate the government pays to borrow for 10 years. It guides home loan and company loan rates."),
    "exports": ("Goods exports", "%", "{:+.1f}% YoY", (-90, 300), "OECD (in US dollars)", "Growth of goods sold to other countries. Strong exports support factory jobs."),
}


def load() -> dict:
    p = DATA / "extras.json"
    return json.loads(p.read_text("utf8")) if p.exists() else {}


def save(obj: dict) -> None:
    (DATA / "extras.json").write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", "utf8")


def _add(key: str, points: list[tuple[str, float, str]], today: str) -> None:
    lo, hi = CONTEXT[key][3] if key in CONTEXT else (0, 10_000)
    bad = [p for p in points if not lo <= p[1] <= hi]
    if bad:
        raise FetchError(f"{key}: {len(bad)} values outside the sane range {lo} to {hi}, for example {bad[0]}")
    history.upsert(key, points, today)


def fill_repo_history() -> int:
    """Month-end repo rates since 2005 for months in which this site saved nothing itself. Returns the months added."""
    have = {r["period_end"][:7] for r in history.read("repo_rate")}
    points = []
    for month, value in fx.india_policy_rate():
        if month not in have:
            first = dt.date.fromisoformat(month + "-01")
            end = (first + dt.timedelta(days=32)).replace(day=1) - dt.timedelta(days=1)
            points.append((end.isoformat(), value, first.strftime("%b %Y"), "bis"))
    return history.backfill("repo_rate", points)


def check_names(what: str, got, known) -> None:
    """A renamed state or category is refused here. The last good table stays on the page, and the rest of the site
    still updates. (The build checks the same thing again and stops, but that must never be needed.)"""
    unknown = sorted(set(got) - set(known))
    if unknown:
        raise FetchError(f"MoSPI uses unknown {what}: {unknown}. Add them in scripts/pages_tools.py")


def refresh(cpi: dict | None, today: dt.date, light: bool, log: list, bank_credit_url: str = "") -> None:
    import pages_tools  # here, because pages_tools itself imports this file
    state, iso = load(), today.isoformat()

    def step(name, fn):
        t0 = time.monotonic()
        try:
            fn()
            log.append({"group": f"extra_{name}", "outcome": "ok"})
        except SourceRefused as e:
            log.append({"group": f"extra_{name}", "outcome": "refused", "message": str(e)})
        except NoNewRelease as e:
            log.append({"group": f"extra_{name}", "outcome": "no_new_release", "message": str(e)})
        except FetchError as e:
            log.append({"group": f"extra_{name}", "outcome": "error", "message": str(e)})
        except Exception as e:
            log.append({"group": f"extra_{name}", "outcome": "bug", "message": f"{type(e).__name__}: {e}", "trace": traceback.format_exc(limit=3)})
        log[-1]["seconds"] = round(time.monotonic() - t0, 1)
        print(f"  {log[-1]['seconds']:>6}s  extra_{name}: {log[-1]['outcome']}", file=sys.stderr, flush=True)

    if cpi:
        end, label = cpi["period_end"], cpi["period_label"]
        year, month = int(end[:4]), int(end[5:7])

        def breakdown():
            b = fx.cpi_breakdown(year, month)
            if abs(b["headline"] - cpi["value"]) > 0.005:
                raise FetchError(f"category table says {b['headline']}%, the headline is {cpi['value']}%")
            check_names("price categories", b["divisions"], pages_tools.EXAMPLE_SPEND)
            state["breakdown"] = {**b, "period_end": end, "period": label}
            _add("food_inflation", [(end, b["food"], label)], iso)
            _add("rural_inflation", [(end, b["rural"], label)], iso)

        def states():
            values = fx.state_cpi(year, month)
            check_names("states", values, pages_tools.STATES)
            state["states"] = {"values": values, "period_end": end, "period": label}
        if (state.get("breakdown") or {}).get("period_end") != end:
            step("cpi_categories", breakdown)
        if (state.get("states") or {}).get("period_end") != end:
            step("cpi_states", states)

    step("rupee", lambda: _add("usd_inr_daily", [fx.parse_usd_inr(get_once(rbi.HOME).text)], iso))

    def reserves():
        link = rbi.find_in_feed(r"Weekly Statistical Supplement")
        if not link and not history.read("fx_reserves"):  # first run: use the supplement that bank credit came from
            link = bank_credit_url if "BS_PressRelease" in bank_credit_url else None
        if not link:
            raise NoNewRelease("weekly supplement not in RBI's latest press releases")
        _add("fx_reserves", [fx.parse_reserves(get_once(link).text)], iso)
    step("reserves", reserves)

    if not light:
        def series():
            for k, pts in fx.oecd_series(f"{today.year - 1}-{today.month:02d}").items():
                _add(k, pts, iso)

        def world():
            state["world_monthly"] = {**fx.world_monthly(today), "checked": iso}

        def cal():
            events = release_calendar.fetch_calendar()
            (DATA / "calendar_mospi.json").write_text(json.dumps({"events": events}, ensure_ascii=False, indent=2) + "\n", "utf8")
        step("oecd_series", series)
        step("world_monthly", world)
        step("release_calendar", cal)
        # Yearly numbers change a few times a year, so they are asked for once a month. Each source is its own step:
        # if one says no, the others still work and the page simply leaves that row out.
        for name, fn in (("world_bank", fx.world_bank), ("world_debt", fx.world_debt), ("world_rates", fx.world_rates)):
            if (state.get(name) or {}).get("checked", "")[:7] != iso[:7]:
                step(name, lambda name=name, fn=fn: state.__setitem__(name, {**fn(), "checked": iso}))
                if name == "world_rates":
                    step("repo_rate history", fill_repo_history)
    save(state)


def context_rows() -> list[dict]:
    """The background numbers for the home page: latest value, date, and the value before it."""
    out = []
    for key, (name, unit, fmt, _, source, meaning) in CONTEXT.items():
        rows = history.read(key)
        if key == "usd_inr":  # the newest daily rate, compared with the last full month's average
            rows = rows[-1:] + history.read("usd_inr_daily")[-1:]
        if not rows:
            continue
        last, prev = rows[-1], rows[-2] if len(rows) > 1 else None
        out.append({"key": key, "name": name, "unit": unit, "display": fmt.format(last["value"]), "period": last["period_label"],
                    "previous": fmt.format(prev["value"]) if prev else "", "previousPeriod": prev["period_label"] if prev else "",
                    "source": source, "meaning": meaning})
    return out


def calendar() -> dict:
    """Hand-kept dates (data/calendar.json: RBI) plus MoSPI's own calendar, sorted, without duplicates."""
    events = []
    for name in ("calendar.json", "calendar_mospi.json"):
        p = DATA / name
        if p.exists():
            events += json.loads(p.read_text("utf8"))["events"]
    seen, out = set(), []
    for e in sorted(events, key=lambda e: (e["start"], e["title"])):
        k = (e["start"], e["title"])
        if k not in seen:
            seen.add(k)
            out.append(e)
    return {"events": out}
