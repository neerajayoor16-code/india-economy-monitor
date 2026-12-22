"""One-off (safe to repeat): fill data/history/ with several years of official numbers.

Plain-English summary
---------------------
1. Each job below downloads one long series from its official source.
2. Only missing periods are added. Numbers the site saved itself are never overwritten.
3. A table is printed: rows found, rows added, first and last period. Any job that fails is listed and the
   script ends with exit code 1. It never fills a gap with a guess.

These are today's versions of old numbers (after revisions), not what was published at the time.

Run:  python scripts/backfill.py              (all jobs)
      python scripts/backfill.py cpi wpi      (only these)
      python scripts/backfill.py --country usa   (United States or Canada: everything since 1985)
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import csv
import datetime as dt
import html
import io
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import countries  # noqa: E402
import history  # noqa: E402
from countries import cfg  # noqa: E402
from fetchers import extras, mospi, northam, oecd, rbi, siam  # noqa: E402
from fetchers.common import MONTH_NUM, FetchError, SourceRefused, html_lines, http_get, month_end  # noqa: E402

TODAY = dt.date.today()
OECD = "https://sdmx.oecd.org/public/rest/data/"


def lab(y, m):
    return dt.date(y, m, 1).strftime("%b %Y")


def pmap(fn, items, workers=4):
    with cf.ThreadPoolExecutor(workers) as ex:  # few at a time: these are public servers
        return list(ex.map(fn, items))


def oecd_rows(flow: str, key: str, start: str) -> list[tuple[str, float]]:
    text = http_get(f"{OECD}{flow},/{key}?startPeriod={start}&format=csvfile").text
    return sorted((r["TIME_PERIOD"], float(r["OBS_VALUE"])) for r in csv.DictReader(io.StringIO(text)) if r["OBS_VALUE"])


def monthly(rows, source, digits=2):
    out = []
    for t, v in rows:
        y, m = map(int, t.split("-"))
        out.append((month_end(y, m).isoformat(), round(v, digits), lab(y, m), source))
    return out


# --------------------------------------------------------------------------- MoSPI
def cpi():
    def year(y):
        return mospi._get("/api/cpi/getCPIIndex", base_year="2012", series="Current", year=str(y), state_code=99,
                          group_code=0, sector_code=3, limit=50)["data"]
    idx, infl = {}, {}
    for rows in pmap(year, range(2013, 2026)):
        for r in rows:
            k = (int(r["year"]), MONTH_NUM[r["month"].lower()])
            if r.get("index"):
                idx[k] = float(r["index"])
            if r.get("inflation"):
                infl[k] = float(r["inflation"])
    pts = []
    for (y, m) in sorted(set(idx) | set(infl)):
        if (y, m) in infl:
            pts.append((month_end(y, m).isoformat(), infl[(y, m)], lab(y, m), "mospi_2012"))
        elif (y - 1, m) in idx and (y, m) in idx:
            v = round((idx[(y, m)] / idx[(y - 1, m)] - 1) * 100, 2)
            pts.append((month_end(y, m).isoformat(), v, lab(y, m), "mospi_2012_index"))
    first = min(p[0] for p in pts)
    old = monthly(oecd_rows("OECD.SDD.TPS,DSD_G20_PRICES@DF_G20_PRICES", "IND.M...PA...", "2005-01"), "oecd_cpi")
    new = []
    for y, m in [(2026, k) for k in range(1, 13) if dt.date(2026, k, 1) < TODAY.replace(day=1)]:
        d = mospi._get("/api/cpi/getCPIData", base_year="2024", series="Current", year=str(y), month_code=str(m))
        if d["data"]:
            r = mospi.parse_cpi(d)
            new.append((r.period_end, r.value, r.period_label, "mospi_2024"))
    return {"cpi": [p for p in old if p[0] < first] + pts + new}


def wpi():
    def head(args):
        base, y, m = args
        rows = mospi._get("/api/wpi/getWpiRecords", base_year=base, year=str(y), month_code=str(m), limit=5)["data"]
        for r in rows:
            name = r.get("major_group") or r.get("majorgroup") or ""
            if name.lower() == "wholesale price index" and not r.get("group"):
                return (base, y, m), float(r["index_value"])
        return (base, y, m), None
    months = [("2011-12", y, m) for y in range(2012, 2027) for m in range(1, 13)]
    months += [("2004-05", y, m) for y in range(2005, 2014) for m in range(1, 13)]
    months += [("2022-23", y, m) for y in range(2022, 2027) for m in range(1, 13)]
    months = [x for x in months if dt.date(x[1], x[2], 1) < TODAY.replace(day=1)]
    idx = {k: v for k, v in pmap(head, months, 6) if v}
    pts = {}
    for base, tag in (("2004-05", "mospi_0405"), ("2011-12", "mospi_1112"), ("2022-23", "mospi_2223")):  # newer base wins
        for (b, y, m), v in idx.items():
            if b == base and (b, y - 1, m) in idx:
                pts[(y, m)] = (month_end(y, m).isoformat(), round((v / idx[(b, y - 1, m)] - 1) * 100, 2), lab(y, m), tag)
    return {"wpi": list(pts.values())}


def iip():
    pts = {}
    for base, tag in (("2004-05", "mospi_0405"), ("2011-12", "mospi_1112"), ("2022-23", "mospi_2223")):
        for r in mospi._get("/api/iip/getIipData", base_year=base, frequency="Monthly", type="General", limit=200)["data"]:
            if r.get("category") == "General" and r.get("growth_rate") not in (None, "", "-"):
                y, m = int(r["year"]), MONTH_NUM[r["month"].lower()]
                pts[(y, m)] = (month_end(y, m).isoformat(), float(r["growth_rate"]), lab(y, m), tag)
    return {"iip": list(pts.values())}


def unemployment():
    rows = mospi._get("/api/plfs/getData", indicator_code=3, frequency_code=3, year_type_code=2, limit=200)["data"]
    pts = [(month_end(int(r["year"]), MONTH_NUM[r["month"].lower()]).isoformat(), float(r["value"]),
            lab(int(r["year"]), MONTH_NUM[r["month"].lower()]), "mospi_plfs") for r in rows
           if r.get("state") == "All India" and r.get("AgeGroup") == "15 years and above" and r.get("gender") == "person"
           and r.get("sector") == "rural + urban"]
    return {"unemployment": pts}


def gdp():
    pts = {}
    for t, v in oecd_rows("OECD.SDD.NAD,DSD_NAMAIN1@DF_QNA_EXPENDITURE_GROWTH_G20", "Q..IND...B1GQ......GY.", "2005-Q1"):
        y, q = int(t[:4]), int(t[-1])
        fy, fq = (y, "Q4") if q == 1 else (y + 1, f"Q{q - 1}")
        lb = f"{fq} FY{fy % 100:02d}"
        pts[history.label_to_end(lb)] = (round(v, 1), lb, "oecd")
    for base, tag in (("2011-12", "mospi_1112"), ("2022-23", "mospi_2223")):
        level = {}
        for r in mospi._get("/api/nas/getNASData", base_year=base, series="Current", frequency_code=2, indicator_code=5, limit=100)["data"]:
            if r.get("indicator") == "Gross Domestic Product" and r.get("frequency") == "Quarterly" and r.get("quarter") in mospi._Q_END:
                level[(int(r["year"][:4]), r["quarter"])] = float(r["constant_price"])
        for (s, q), v in level.items():
            if (s - 1, q) in level:
                lb = f"{q} FY{(s + 1) % 100:02d}"
                pts[history.label_to_end(lb)] = (round((v / level[(s - 1, q)] - 1) * 100, 1), lb, tag)
    return {"gdp": [(e, v, lb, tag) for e, (v, lb, tag) in pts.items()]}


# --------------------------------------------------------------------------- OECD
def oecd_cli():
    return {"oecd_cli": monthly(oecd_rows("OECD.SDD.STES,DSD_STES@DF_CLI", "IND.M.LI...AA...H", "2005-01"), "oecd")}


def markets():
    flow = "OECD.SDD.STES,DSD_STES@DF_FINMARK"
    out = {}
    for key, measure, digits in (("usd_inr", "CC", 2), ("share_index", "SHARE", 1), ("bond_10y", "IRLT", 2)):
        out[key] = monthly(oecd_rows(flow, f"IND.M.{measure}......", "2005-01"), "oecd", digits)
    return out


def exports():
    return {"exports": monthly(oecd_rows("OECD.SDD.STES,DSD_KEI@DF_KEI", "IND.M.EX.GR...GY", "2005-01"), "oecd", 1)}


# --------------------------------------------------------------------------- GSTN workbook, SIAM archive, RBI survey tables
def gst():
    raw = http_get("https://tutorial.gst.gov.in/offlineutilities/gst_statistics/Gross_Net_Tax_collection.xlsx").content
    z = zipfile.ZipFile(io.BytesIO(raw))
    strings = [html.unescape("".join(re.findall(r"<t[^>]*>([^<]*)</t>", x)))
               for x in re.findall(r"<si>(.*?)</si>", z.read("xl/sharedStrings.xml").decode("utf8"), re.S)]
    rels = dict(re.findall(r'<Relationship [^>]*?Id="([^"]+)"[^>]*?Target="([^"]+)"', z.read("xl/_rels/workbook.xml.rels").decode("utf8")))
    if not rels:
        raise FetchError("GST workbook: sheet list not readable")
    level, stated = {}, {}
    for name, rid in re.findall(r'<sheet [^>]*?name="([^"]+)"[^>]*?r:id="([^"]+)"', z.read("xl/workbook.xml").decode("utf8")):
        m = re.fullmatch(r"\s*([A-Za-z]{3})[-_ ](\d{2})\s*", name)
        if not m:
            continue
        y, mon = 2000 + int(m.group(2)), MONTH_NUM[m.group(1).lower()]
        sheet = z.read("xl/" + rels[rid].lstrip("/").removeprefix("xl/")).decode("utf8")
        for row in re.findall(r"<row [^>]*>(.*?)</row>", sheet, re.S):
            cells = [(strings[int(v)] if 't="s"' in a else v) for a, v in re.findall(r"<c ([^>]*)>(?:(?!</c>).)*?<v>([^<]*)</v>", row, re.S)]
            if not cells or not re.match(r"(A\.3\. )?(Total )?Gross GST Revenue$", cells[0].strip(), re.I):
                continue
            nums = [float(c) for c in cells[1:] if re.fullmatch(r"-?\d+(\.\d+)?(E-?\d+)?", c)]
            hit = next(((a, b, g) for a, b, g in zip(nums, nums[1:], nums[2:])
                        if a > 50_000 and b > 50_000 and abs(b / a - 1 - g) < 0.002), None)
            if hit:
                level.setdefault((y - 1, mon), hit[0])
                level[(y, mon)] = hit[1]
                stated[(y, mon)] = hit[2] * 100
                break
    if len(stated) < 24:
        raise FetchError(f"GST workbook: only {len(stated)} months could be read")
    return {"gst": [(month_end(y, m).isoformat(), round(g, 1), lab(y, m), "gstn") for (y, m), g in stated.items()],
            "gst_crore": [(month_end(y, m).isoformat(), round(v), lab(y, m), "gstn") for (y, m), v in level.items()]}


def vehicles(first=530):
    last = siam.release_ids(http_get(siam.HOME).text)[0]

    def one(pid):
        try:
            return siam.parse_units(http_get(siam.RELEASE.format(pid=pid), retries=2).text)
        except FetchError as e:
            return str(e)
    got = pmap(one, range(first, last + 1), 6)
    units = {(y, m): u for x in got if isinstance(x, tuple) for u, y, m in [x]}
    for x in got:
        if isinstance(x, str):
            print(f"  note: {x}")
    growth = [(month_end(y, m).isoformat(), round((u / units[(y - 1, m)] - 1) * 100, 1), lab(y, m), "siam")
              for (y, m), u in units.items() if (y - 1, m) in units]
    return {"vehicles_units": [(month_end(y, m).isoformat(), u, lab(y, m), "siam") for (y, m), u in units.items()], "vehicles": growth}


def surveys():
    import json
    readings = json.loads((ROOT / "data" / "latest.json").read_text("utf8"))["readings"]
    out = {}
    page = http_get(readings["industrial_outlook"]["source_url"]).text
    out["industrial_outlook"] = [(e, v, lb, "rbi_survey") for e, v, lb in rbi.industrial_outlook_rounds(page)]
    page = http_get(readings["consumer_confidence"]["source_url"]).text
    out["consumer_confidence"] = [(e, v, lb, "rbi_survey") for e, v, lb in rbi.consumer_confidence_rounds(page)]
    return out


def cpi_details(months=14):
    """Food and rural inflation for the last months (MoSPI, base 2024)."""
    last = dt.date.fromisoformat(history.read("cpi")[-1]["period_end"])
    wanted, y, m = [], last.year, last.month
    for _ in range(months):
        wanted.append((y, m))
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)

    def one(ym):
        try:
            return ym, extras.cpi_breakdown(*ym)
        except (FetchError, KeyError, ValueError) as e:
            print(f"  note: CPI details for {lab(*ym)} not available ({str(e)[:80]})")
            return ym, None
    got = [(ym, b) for ym, b in pmap(one, wanted) if b]
    return {name: [(month_end(*ym).isoformat(), b[part], lab(*ym), "mospi_2024") for ym, b in got]
            for name, part in (("food_inflation", "food"), ("rural_inflation", "rural"))}


JOBS = {f.__name__: f for f in (cpi, wpi, iip, unemployment, gdp, oecd_cli, markets, exports, gst, vehicles, surveys, cpi_details)}


TAGS = {"bls": "bls", "statcan": "statcan", "boc_core": "boc", "boc_survey": "boc", "treasury_curve": "treasury", "nyfed_survey": "nyfed", "bis_bank_credit": "bis_credit", "rate": "bis"}


def northam_jobs(area: str) -> dict:
    """First load for the United States or Canada: the same readers as the update run, from 1985 on."""
    first = cfg.FIRST_YEAR

    def job(group, load):
        return lambda: {k: [(*p, TAGS.get(group, "oecd")) for p in pts if int(p[0][:4]) >= first] for k, pts in load(first).items()}

    def cli():
        r = oecd.fetch_cli(area, f"{first}-01")
        return {"oecd_cli": [(month_end(*map(int, m.split("-"))).isoformat(), v, lab(*map(int, m.split("-"))), "oecd") for m, v in r.details["history"]]}
    jobs = {g: job(g, load) for g, (_, load) in northam.loaders(area).items()}
    if area == "USA":  # OECD has the same three series; they are used only when BLS does not answer
        def bls_or_oecd():
            try:
                return job("bls", northam.us_prices_jobs)()
            except SourceRefused as e:
                print(f"  note: {e}. Inflation, unemployment and jobs come from OECD; core inflation and producer prices are still missing")
                return job("backup", lambda y: northam.second_source("USA", y))()
        jobs["bls"] = bls_or_oecd
    return jobs | {"rate": job("rate", lambda y: northam.rate_history(area, y)), "cli": cli}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--country", choices=countries.CODES, default="ind")
    ap.add_argument("jobs", nargs="*")
    args = ap.parse_args()
    countries.use(args.country)
    if args.country != "ind":
        JOBS.clear()
        JOBS.update(northam_jobs(cfg.CODE))
    names = args.jobs or list(JOBS)
    unknown = set(names) - set(JOBS)
    if unknown:
        print(f"unknown jobs {sorted(unknown)}; choose from {sorted(JOBS)}", file=sys.stderr)
        return 1
    failed = []
    with cf.ThreadPoolExecutor(5) as ex:
        futures = {n: ex.submit(JOBS[n]) for n in names}
    print(f"{'series':22}{'found':>7}{'added':>7}  first       last        lowest     highest")
    for n, fut in futures.items():
        try:
            for key, pts in fut.result().items():
                if not pts:
                    raise FetchError(f"{key}: the source returned no rows")
                added = history.backfill(key, pts)
                ends, vals = [p[0] for p in pts], [p[1] for p in pts]
                print(f"{key:22}{len(pts):>7}{added:>7}  {min(ends)}  {max(ends)}  {min(vals):<10g} {max(vals):g}")
        except Exception as e:
            failed.append(n)
            print(f"{n:22} FAILED: {type(e).__name__}: {e}")
    if failed:
        print(f"\nFAILED jobs: {failed}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
