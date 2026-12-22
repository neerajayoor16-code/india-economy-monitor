"""Statistics Canada's Web Data Service. No key. Open licence: name Statistics Canada as the source.

A number has an address: the table (product id) and a coordinate, one position for each dimension of the table.
"""
from __future__ import annotations

from .common import FetchError, http_get
from .points import Point, month

URL = "https://www150.statcan.gc.ca/t1/wds/rest/getDataFromCubePidCoordAndLatestNPeriods"
TABLE = "https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid={pid}01"


def coordinate(*positions: int) -> str:
    return ".".join(str(p) for p in (*positions, *[0] * (10 - len(positions))))


def parse(reply: list, want: dict[str, tuple]) -> dict[str, list[Point]]:
    by = {}
    for r in reply:
        o = r.get("object")
        if r.get("status") == "SUCCESS" and isinstance(o, dict):
            by[(o["productId"], o["coordinate"])] = [month(int(p["refPer"][:4]), int(p["refPer"][5:7]), float(p["value"]))
                                                     for p in o["vectorDataPoint"] if p["value"] is not None]
    out = {name: sorted(by.get((pid, coordinate(*pos)), [])) for name, (pid, *pos) in want.items()}
    empty = [n for n, v in out.items() if not v]
    if empty:
        raise FetchError(f"Statistics Canada: no numbers for {empty}. The table may have changed")
    return out


def series(want: dict[str, tuple], periods: int) -> dict[str, list[Point]]:
    """want: {our name: (table, position, position, ...)}. Returns the newest `periods` months of each."""
    ask = [{"productId": pid, "coordinate": coordinate(*pos), "latestN": periods} for pid, *pos in want.values()]
    return parse(http_get(URL, send=ask, expect="json").json(), want)
