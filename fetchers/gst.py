"""Monthly GST revenue report (PDF) published by GSTN.

The PDF's file name changes from month to month. GSTN's public news feed links to each report,
so the feed is asked first; the file names seen before are only a backup.
"""
from __future__ import annotations

import datetime as dt
import io
import itertools
import re

import pdfplumber

from .common import MONTH_NUM, FetchError, NoNewRelease, Reading, http_get, month_end

BASE = "https://tutorial.gst.gov.in/downloads/news/"
NEWS_FEED = "https://www.gst.gov.in/fomessage/newsupdates/"
REPORT_DUE_DAY = 5  # the report normally comes out on the 1st
NAME_PATTERNS = [
    "final_monthly_gst_data_for_{mon}_{year}_for_publishing.pdf",
    "gst_revenue_report_final_for_publishing_{mon}_{year}.pdf",
    "final_gst_revenue_report_for_publishing_monthly_{mon}_{year}.pdf",
    "final_gst_revenue_report_for_publishing_{mon}_{year}.pdf",
    "gst_revenue_report_for_publishing_{mon}_{year}.pdf",
]


def _indian_numbers(fragment: str) -> list[list[float]]:
    """PDF text sometimes splits a number with a space ('5 0,796'). Return every way of
    reading the fragment as numbers in Indian format, so the caller can keep the one that
    matches the stated growth."""
    toks = fragment.split()
    results = []
    for cuts in itertools.product([False, True], repeat=max(len(toks) - 1, 0)):
        nums, cur = [], toks[0]
        for joined, tok in zip(cuts, toks[1:]):
            if joined:
                cur += tok
            else:
                nums.append(cur)
                cur = tok
        nums.append(cur)
        if all(re.fullmatch(r"\d{1,2}(,\d{2})*,\d{3}|\d{1,3}", n) for n in nums):
            results.append([float(n.replace(",", "")) for n in nums])
    return results


def parse_gst(pdf_bytes: bytes, url: str = "") -> Reading:
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        text = pdf.pages[0].extract_text() or ""
    head = re.search(r"GST Collections (\w{3})-(\d{2}) (\w{3})-(\d{2}) % Growth", text)
    row = re.search(r"Total Gross GST Revenue (.+?) (-?\d+(?:\.\d+)?)%", text)
    if not head or not row:
        raise FetchError("GST PDF: header or 'Total Gross GST Revenue' row not found")
    month = MONTH_NUM.get(head.group(3).lower())
    year = 2000 + int(head.group(4))
    if not month:
        raise FetchError(f"GST PDF: unknown month {head.group(3)!r}")
    stated = float(row.group(2))
    matches = []
    for nums in _indian_numbers(row.group(1)):
        if len(nums) == 2 and nums[0] > 0:
            if abs((nums[1] / nums[0] - 1) * 100 - stated) <= 0.1:
                matches.append(nums)
    if len(matches) != 1:
        raise FetchError(f"GST PDF: could not read the two monthly totals unambiguously from {row.group(1)!r}")
    ago, now = matches[0]
    lakh_crore = round(now / 100000, 2)
    return Reading(
        indicator="gst", value=stated, unit="%", display=f"Rs. {lakh_crore:.2f} Lakh Cr",
        period_label=dt.date(year, month, 1).strftime("%b %Y"), period_end=month_end(year, month).isoformat(),
        source_name="GSTN monthly revenue report", source_url=url,
        details={"gross_crore": now, "gross_crore_year_ago": ago, "growth_pct": stated, "lakh_crore": lakh_crore},
    )


def report_links(feed: dict) -> dict[tuple[int, int], str]:
    """{(year, month): PDF address} from GSTN's news feed (items titled 'Gross and Net GST revenue collections ...')."""
    items = feed.get("data")
    if not isinstance(items, list) or not items:
        raise FetchError("GST news feed: no items (its format may have changed)")
    out = {}
    for it in items:
        m = re.search(r"GST revenue collections? for the month of ([A-Za-z]+),? (\d{4})", it.get("title") or "", re.I)
        link = re.search(r"https://tutorial\.gst\.gov\.in/downloads/news/[^\s\"'<>]+\.pdf", (it.get("content") or "") + " " + (it.get("linkURl") or ""))
        month = m and MONTH_NUM.get(m.group(1).lower())
        if month and link:
            out[(int(m.group(2)), month)] = link.group(0)
    return out


def fetch_gst(today: dt.date | None = None) -> Reading:
    """1. GSTN's own news feed names each month's report. 2. If last month is not in it, try the known file names.
    A missing report is normal in the first days of a month and an error after REPORT_DUE_DAY."""
    today = today or dt.date.today()
    first = today.replace(day=1)
    want = first - dt.timedelta(days=1)
    try:
        url = report_links(http_get(NEWS_FEED, expect="json-bom").json()).get((want.year, want.month))
        feed_problem = ""
    except FetchError as e:
        url, feed_problem = None, f" News feed problem: {e}."
    if url:
        r = parse_gst(http_get(url, expect="pdf").content, url)
        if r.period_end != want.isoformat():
            raise FetchError(f"GST: the feed says {want:%b %Y}, but the PDF is for {r.period_label}")
        return r
    mon = want.strftime("%b").lower()
    for pat in NAME_PATTERNS:
        url = BASE + pat.format(mon=mon, year=want.year)
        try:
            return parse_gst(http_get(url, retries=2, expect="pdf").content, url)
        except FetchError as e:
            if "HTTP 404" not in str(e):
                raise
    msg = f"GST report for {want:%b %Y} is not in GSTN's news feed or under a known file name.{feed_problem}"
    raise (FetchError if today.day >= REPORT_DUE_DAY else NoNewRelease)(msg)
