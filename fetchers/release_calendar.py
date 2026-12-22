"""MoSPI's Advance Release Calendar (PDF): the official dates of the next CPI, jobs, factory output and GDP releases.

Plain-English summary
---------------------
1. Ask MoSPI's site which calendar PDF is the newest one.
2. Read the table "Date of release | Data release". Keep only the releases this site uses.
3. MoSPI says: "In case of holidays, reports release on next working day". So a Saturday or Sunday date moves to Monday.
   (Checked: CPI was listed for Saturday 12 December 2026 and came out on Monday 14 December.)
Public holidays on weekdays are not known here, so a date can still move by a day.
"""
from __future__ import annotations

import datetime as dt
import io
import re
from urllib.parse import quote

import pdfplumber

from .common import MONTH_NUM, FetchError, http_get

LATEST = "https://www.mospi.gov.in/api/documents/get-latest-release-calender"
FILES = "https://www.mospi.gov.in/"


def _month_before(d: dt.date) -> str:
    return (d.replace(day=1) - dt.timedelta(days=1)).strftime("%B")


def _event(text: str, listed: dt.date) -> tuple[str, str] | None:
    """(title, description) for a release this site uses, or None."""
    if re.search(r"Consumer Price Index", text, re.I):
        return f"Retail inflation (CPI) for {_month_before(listed)}", "Shows how fast household prices are rising. RBI's target is 4%, with a 2% to 6% band."
    if re.search(r"Monthly Bulletin of PLFS", text, re.I):
        return f"Unemployment rate for {_month_before(listed)}", "Shows the share of people who want work and cannot find it."
    if re.search(r"Index of Industrial", text, re.I):
        return f"Factory output (IIP) for {_month_before(listed)}", "Shows whether factories, mines and power plants produced more than a year ago."
    m = re.search(r"Quarterly Estimates of\s+GDP\s+for\s+(Q\d),?\s+FY\s+(\d{4})-(\d{2})", text, re.I)
    if m:
        return f"GDP growth for {m.group(1)} FY{m.group(3)}", "The main measure of how fast the whole economy grew in the quarter."
    m = re.search(r"(First|Second) Advance\s+Estimates of\s+GDP\s+for\s+FY\s+(\d{4})-(\d{2})", text, re.I)
    if m:
        return f"{m.group(1)} advance estimate of GDP for FY{m.group(3)}", "The government's early estimate of growth for the full financial year."
    return None


def parse_calendar(pdf_bytes: bytes) -> list[dict]:
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        head = re.search(r"ADVANCE RELEASE CALENDAR \((\d{4})-(\d{2})\)", pdf.pages[0].extract_text() or "")
        if not head:
            raise FetchError("MoSPI calendar: title with the financial year not found")
        first_year, out = int(head.group(1)), []
        for page in pdf.pages:
            for table in page.extract_tables():
                for row in table:
                    cells = [re.sub(r"\s+", " ", c or "").strip() for c in row]
                    at = next((i for i, c in enumerate(cells) if re.fullmatch(r"\d{1,2} ?(st|nd|rd|th) ?[A-Za-z]{3,9}", c)), None)
                    if at is None:
                        continue
                    d, mon = re.match(r"(\d{1,2}) ?\w\w ?([A-Za-z]+)", cells[at]).groups()
                    month = MONTH_NUM.get(mon.lower()[:3])
                    if not month:
                        raise FetchError(f"MoSPI calendar: unknown month in {cells[at]!r}")
                    listed = dt.date(first_year if month >= 4 else first_year + 1, month, int(d))
                    text = " ".join(cells[at + 1:])
                    found = _event(text, listed)
                    if not found:
                        continue
                    day = listed + dt.timedelta(days={5: 2, 6: 1}.get(listed.weekday(), 0))
                    out.append({"start": day.isoformat(), "end": day.isoformat(), "title": found[0], "desc": found[1],
                                "source": f"MoSPI Advance Release Calendar {first_year}-{(first_year + 1) % 100:02d}"})
    if len(out) < 12:
        raise FetchError(f"MoSPI calendar: only {len(out)} known releases found; the table layout may have changed")
    return sorted(out, key=lambda e: (e["start"], e["title"]))


def fetch_calendar() -> list[dict]:
    info = http_get(LATEST, expect="json").json().get("data") or {}
    path = info.get("url") or ""
    if not path.lower().endswith(".pdf"):
        raise FetchError(f"MoSPI calendar: no PDF link in the reply ({str(info)[:120]})")
    return parse_calendar(http_get(FILES + quote(path), expect="pdf").content)
