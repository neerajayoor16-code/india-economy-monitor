"""US Bureau of Labor Statistics: prices and jobs, from its public data service.

One request brings all series. With a free key (environment variable BLS_API_KEY) the limit is 500 requests a day.
Without a key it is 25, shared by everyone on the same network address, so on GitHub's machines it is often used up.
A key must be renewed once a year. The key is sent in the body of the request and never written in a message.
"""
from __future__ import annotations

import datetime as dt
import os

from .common import FetchError, SourceRefused, http_get, to_float
from .points import Point, month

URL = "https://api.bls.gov/publicAPI/{v}/timeseries/data/"
NOTICE = "BLS.gov cannot vouch for the data or analyses derived from these data after the data have been retrieved from BLS.gov."


def parse(reply: dict) -> dict[str, list[Point]]:
    """{series id: points}. BLS marks a month that it could not measure with "-" (October 2025): it is left out."""
    if reply.get("status") != "REQUEST_SUCCEEDED":
        text = " ".join(reply.get("message") or []).lower()
        if "threshold" in text:
            raise SourceRefused("BLS: the daily limit of requests is used up. It is asked again in the next run")
        if "key" in text and "invalid" in text:
            raise FetchError("BLS does not accept the key in the secret BLS_API_KEY. A key must be renewed once a year at data.bls.gov/registrationEngine")
        raise FetchError(f"BLS: status {reply.get('status')!r}")
    got = {}
    for s in reply["Results"]["series"]:
        got[s["seriesID"]] = sorted(month(int(p["year"]), int(p["period"][1:]), to_float(p["value"], s["seriesID"])) for p in s["data"]
                                    if p["period"][0] == "M" and p["period"] != "M13" and p["value"].strip() not in ("-", ""))
    return got


def series(ids: list[str], first_year: int, today: dt.date | None = None) -> dict[str, list[Point]]:
    """All months from first_year on. The service gives at most 20 years a request with a key, and 10 without."""
    key, last = os.environ.get("BLS_API_KEY", "").strip(), (today or dt.date.today()).year
    span, out = (20 if key else 10), {i: [] for i in ids}
    for a in range(first_year, last + 1, span):
        body = {"seriesid": ids, "startyear": str(a), "endyear": str(min(a + span - 1, last))} | ({"registrationkey": key} if key else {})
        for i, pts in parse(http_get(URL.format(v="v2" if key else "v1"), send=body, expect="json").json()).items():
            out[i] += pts
    empty = [i for i, pts in out.items() if not pts]  # a series can start later than first_year, but it cannot be empty
    if empty:
        raise FetchError(f"BLS: no numbers for {empty}")
    return out
