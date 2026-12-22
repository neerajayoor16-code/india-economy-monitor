"""History files: data/history/<series>.csv. One row per period.

Columns
-------
period_end     last day of the period (sorts the file)
value          the latest official value
period_label   how people say it ("Oct 2026", "Q2 FY27")
source         where the row came from ("live" = saved by the update run; other tags are listed in SOURCES)
first_value    the value this site first saw for the period. Empty on backfilled rows, because the
               backfill only gives today's version of old numbers, not what was published at the time.
revised_on     the date this site saw the value change. Empty = never revised since we saved it.

Rule: a revision never deletes the first value. The backfill never overwrites a row.
"""
from __future__ import annotations

import csv
import datetime as dt
from pathlib import Path

import countries

FIELDS = ["period_end", "value", "period_label", "source", "first_value", "revised_on"]
SOURCES = {
    "live": "Saved by this site when the source published it",
    "mospi_2024": "MoSPI, base 2024",
    "mospi_2012": "MoSPI, base 2012",
    "mospi_2012_index": "Computed from MoSPI's index, base 2012 (April and May 2020 were estimated by MoSPI because of the lockdown)",
    "mospi_2223": "MoSPI, base 2022-23",
    "mospi_1112": "MoSPI, base 2011-12",
    "mospi_0405": "MoSPI, base 2004-05",
    "mospi_plfs": "MoSPI labour force survey (the months its data service offers: March 2026, then June 2026 onwards)",
    "oecd": "OECD Data Explorer",
    "oecd_cpi": "OECD's India series, which uses a different price basket. Where both exist it differs from MoSPI's CPI by up to 5.6 points, so do not compare it closely with later years",
    "gstn": "GSTN monthly revenue workbook",
    "siam": "SIAM monthly releases",
    "rbi_survey": "RBI survey, earlier rounds shown in the same report",
    "bis": "Bank for International Settlements, central bank policy rates",
    "bis_credit": "Bank for International Settlements, bank credit to companies and households; growth computed by this site",
    "bls": "US Bureau of Labor Statistics; growth computed by this site",
    "statcan": "Statistics Canada; growth computed by this site",
    "boc": "Bank of Canada",
    "treasury": "US Treasury, par yields on the last day of each month",
    "nyfed": "Survey of Consumer Expectations, New York Fed",
}


def path(key: str, folder: Path | None = None) -> Path:
    return (folder or countries.data_dir() / "history") / f"{key}.csv"


def read(key: str, folder: Path | None = None) -> list[dict]:
    p = path(key, folder)
    if not p.exists():
        return []
    with p.open(newline="", encoding="utf8") as f:
        rows = [{**{c: "" for c in FIELDS}, **r} for r in csv.DictReader(f)]
    for r in rows:
        r["value"] = float(r["value"])
        r["first_value"] = float(r["first_value"]) if r["first_value"] not in ("", None) else None
        r["source"] = r["source"] or "live"
    return sorted(rows, key=lambda r: r["period_end"])


def write(key: str, rows: list[dict], folder: Path | None = None) -> None:
    p = path(key, folder)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        w.writeheader()
        for r in sorted(rows, key=lambda r: r["period_end"]):
            w.writerow({**{c: r.get(c, "") for c in FIELDS}, "value": f"{r['value']:g}" if abs(r["value"]) < 1e5 else r["value"],
                        "first_value": "" if r.get("first_value") is None else f"{r['first_value']:g}"
                        if abs(r["first_value"]) < 1e5 else r["first_value"]})


def upsert(key: str, points: list[tuple[str, float, str]], today: str, folder: Path | None = None) -> list[dict]:
    """Save live points (period_end, value, label). Returns the revisions found:
    [{series, period_label, from, to}]. The file is only written when something changed."""
    rows = {r["period_end"]: r for r in read(key, folder)}
    revisions, changed = [], False
    for end, value, label in points:
        value = float(f"{float(value):g}") if abs(float(value)) < 1e5 else float(value)
        old = rows.get(end)
        if old is None:
            rows[end] = {"period_end": end, "value": value, "period_label": label, "source": "live",
                         "first_value": value, "revised_on": ""}
            changed = True
        elif abs(old["value"] - value) > 1e-9:
            revisions.append({"series": key, "period_label": label, "from": old["value"], "to": value})
            if old["first_value"] is None:
                old["first_value"] = old["value"]
            old["value"], old["revised_on"] = value, today
            changed = True
    if changed:
        write(key, list(rows.values()), folder)
    return revisions


def refresh(key: str, points: list[tuple[str, float, str]], today: str, folder: Path | None = None) -> list[dict]:
    """Like upsert, for a source that works out its whole series again each time (OECD's leading index).
    Backfilled rows take the new value quietly, because nobody saved what was published at the time.
    Rows that this site saved live keep their first value and are reported as revisions."""
    rows = {r["period_end"]: r for r in read(key, folder)}
    quiet = {end for end, r in rows.items() if r["source"] != "live"}
    changed = False
    for end, value, _label in points:
        if end in quiet and abs(rows[end]["value"] - value) > 1e-9:
            rows[end]["value"], changed = value, True
    if changed:
        write(key, list(rows.values()), folder)
    return upsert(key, [p for p in points if p[0] not in quiet], today, folder)


def backfill(key: str, points: list[tuple[str, float, str, str]], folder: Path | None = None) -> int:
    """Add old points (period_end, value, label, source tag). Never touches a row that exists. Returns rows added."""
    rows = {r["period_end"]: r for r in read(key, folder)}
    added = 0
    for end, value, label, source in points:
        if source not in SOURCES:
            raise ValueError(f"unknown source tag {source!r}")
        dt.date.fromisoformat(end)
        if end not in rows:
            rows[end] = {"period_end": end, "value": round(float(value), 4), "period_label": label, "source": source,
                         "first_value": None, "revised_on": ""}
            added += 1
    if added:
        write(key, list(rows.values()), folder)
    return added


def label_to_end(label: str) -> str | None:
    """'Oct 2026' -> '2026-10-31', 'Q2 FY27' -> '2026-09-30' (Indian fiscal year), 'Q2 2026' -> '2026-06-30',
    'Dec 21, 2026' -> '2026-12-21'. None for anything else."""
    import re
    m = re.fullmatch(r"(Q[1-4]) FY(\d{2})", label or "")
    if m:
        fy = 2000 + int(m.group(2))
        return {"Q1": f"{fy - 1}-06-30", "Q2": f"{fy - 1}-09-30", "Q3": f"{fy - 1}-12-31", "Q4": f"{fy}-03-31"}[m.group(1)]
    m = re.fullmatch(r"Q([1-4]) (\d{4})", label or "")
    if m:
        return f"{m[2]}-{('03-31', '06-30', '09-30', '12-31')[int(m[1]) - 1]}"
    m = re.fullmatch(r"[A-Z][a-z]{2} \d{2}, \d{4}", label or "")
    if m:
        return dt.datetime.strptime(label, "%b %d, %Y").date().isoformat()
    try:
        d = dt.datetime.strptime(label or "", "%b %Y")
    except ValueError:
        return None
    return (dt.date(d.year + (d.month == 12), d.month % 12 + 1, 1) - dt.timedelta(days=1)).isoformat()
