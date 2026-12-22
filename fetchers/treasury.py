"""US Treasury: daily par yields and real yields, from its XML feed. Public, no key."""
from __future__ import annotations

import datetime as dt

from .common import FetchError, http_get, parse_xml, to_float

URL = "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml?data={feed}&field_tdr_date_value{span}={when}"
PAGE = "https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_yield_curve"
_M = "{http://schemas.microsoft.com/ado/2007/08/dataservices/metadata}properties"
FEEDS = {
    "nominal": ("daily_treasury_yield_curve", {"BC_1MONTH": "1m", "BC_2MONTH": "2m", "BC_3MONTH": "3m", "BC_4MONTH": "4m", "BC_6MONTH": "6m", "BC_1YEAR": "1y", "BC_2YEAR": "2y",
                                               "BC_3YEAR": "3y", "BC_5YEAR": "5y", "BC_7YEAR": "7y", "BC_10YEAR": "10y", "BC_20YEAR": "20y", "BC_30YEAR": "30y"}),
    "real": ("daily_treasury_real_yield_curve", {"TC_5YEAR": "r5y", "TC_7YEAR": "r7y", "TC_10YEAR": "r10y", "TC_20YEAR": "r20y", "TC_30YEAR": "r30y"}),
}


def parse(raw: bytes, feed: str) -> dict[dt.date, dict[str, float]]:
    """{date: {'10y': 4.98, ...}}. A maturity that did not exist on a day is left out."""
    names, out = FEEDS[feed][1], {}
    for p in parse_xml(raw, f"Treasury {feed} yields").iter(_M):
        row = {c.tag.split("}")[1]: (c.text or "").strip() for c in p}
        if row.get("NEW_DATE"):
            out[dt.date.fromisoformat(row["NEW_DATE"][:10])] = {names[k]: to_float(v, f"Treasury {k}") for k, v in row.items() if k in names and v}
    return out


def year(y: int, feed: str) -> dict[dt.date, dict[str, float]]:
    return parse(http_get(URL.format(feed=FEEDS[feed][0], span="", when=y)).content, feed)


def recent(feed: str, today: dt.date | None = None) -> dict[dt.date, dict[str, float]]:
    """This month and the one before it, so that the first days of a month are never empty."""
    today, out = today or dt.date.today(), {}
    for d in (today.replace(day=1) - dt.timedelta(days=1), today):
        out |= parse(http_get(URL.format(feed=FEEDS[feed][0], span="_month", when=f"{d:%Y%m}")).content, feed)
    if not out:
        raise FetchError(f"Treasury: no {feed} yields for the last two months")
    return dict(sorted(out.items()))
