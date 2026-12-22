"""Federal Reserve Bank of New York: the Fed's target range, and its monthly survey of households.

The survey file is an Excel workbook. Its licence allows reuse when the attribution in SURVEY_NOTICE is shown.
"""
from __future__ import annotations

import datetime as dt
import html
import io
import re
import zipfile

from .common import FetchError, http_get, to_float
from .points import Point, month

RATE = "https://markets.newyorkfed.org/api/rates/unsecured/effr/last/1.json"
RATE_PAGE = "https://www.newyorkfed.org/markets/reference-rates/effr"
SURVEY = "https://www.newyorkfed.org/medialibrary/interactives/sce/sce/downloads/data/frbny-sce-data.xlsx"
SURVEY_PAGE = "https://www.newyorkfed.org/microeconomics/sce"
SURVEY_NOTICE = ("Source: Survey of Consumer Expectations, © 2013-{year} Federal Reserve Bank of New York (FRBNY). The SCE data are available without charge at "
                 "http://www.newyorkfed.org/microeconomics/sce and may be used subject to license terms posted there. FRBNY disclaims any responsibility for this "
                 "analysis and interpretation of Survey of Consumer Expectations data.")


def target_range() -> tuple[dt.date, float, float]:
    r = http_get(RATE, expect="json").json()["refRates"][0]
    lo, hi = to_float(r["targetRateFrom"], "Fed target, lower"), to_float(r["targetRateTo"], "Fed target, upper")
    if not 0 <= hi - lo <= 1:
        raise FetchError(f"Fed target range {lo} to {hi} is not plausible")
    return dt.date.fromisoformat(r["effectiveDate"]), lo, hi


def sheet(book: bytes, name: str) -> list[dict[str, str]]:
    """One sheet of an Excel file as rows of {column letter: text}."""
    z = zipfile.ZipFile(io.BytesIO(book))
    ids = {html.unescape(n): r for n, r in re.findall(r'<sheet [^>]*?name="([^"]+)"[^>]*?r:id="([^"]+)"', z.read("xl/workbook.xml").decode())}
    if name not in ids:
        raise FetchError(f"New York Fed survey: no sheet {name!r}")
    rel = next(r for r in re.findall(r"<Relationship [^>]*>", z.read("xl/_rels/workbook.xml.rels").decode()) if f'Id="{ids[name]}"' in r)
    target = re.search(r'Target="/?(?:xl/)?([^"]+)"', rel)[1]
    shared = [html.unescape("".join(re.findall(r"<t[^>]*>([^<]*)</t>", x))) for x in re.findall(r"<si>(.*?)</si>", z.read("xl/sharedStrings.xml").decode(), re.S)]
    rows = []
    for row in re.findall(r"<row [^>]*>(.*?)</row>", z.read(f"xl/{target}").decode(), re.S):
        cells = re.findall(r'<c r="([A-Z]+)\d+"([^>]*)>(?:<f[^>]*>.*?</f>)?<v>([^<]*)</v>', row)
        rows.append({col: shared[int(v)] if 't="s"' in attrs else v for col, attrs, v in cells})
    return rows


def parse_outlook(book: bytes) -> list[Point]:
    """100 plus the share of households that expect to be better off in a year, minus the share that expect to be worse off."""
    rows = sheet(book, "Household financial situation")
    head = next((i for i, r in enumerate(rows) if r.get("G") == "Much worse off" and r.get("K") == "Much better off"), None)
    if head is None or rows[head - 1].get("G") != "Year ahead":
        raise FetchError("New York Fed survey: the columns of 'Household financial situation' have changed")
    out = []
    for r in rows[head + 1:]:
        if re.fullmatch(r"\d{6}", r.get("A", "")):
            worse, better = (sum(to_float(r[c], "survey share") for c in cols) for cols in ("GH", "JK"))
            out.append(month(int(r["A"][:4]), int(r["A"][4:]), round(100 + better - worse, 1)))
    return out


def household_outlook() -> list[Point]:
    return parse_outlook(http_get(SURVEY).content)
