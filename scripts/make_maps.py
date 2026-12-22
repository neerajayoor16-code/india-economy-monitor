"""Make the map files of the United States and Canada (run by hand, once; the results are saved in templates/assets/).

Plain-English summary
---------------------
usa.svg     from the package us-atlas 3 (states-albers-10m.json): state shapes of the US Census Bureau, free of rights.
            Alaska and Hawaii stand at the lower left. Every border is stored once and simplified once, so two
            neighbours always share exactly the same line.
canada.svg  from the package @svg-maps/canada 2 (MapSVG, CC BY 4.0). That map uses the Mercator view, which blows up the
            Arctic. It is changed here to the view of Statistics Canada's own maps (Lambert conformal conic), then simplified.

Run:  python scripts/make_maps.py <states-albers-10m.json> <canada.svg>
"""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from countries import can, usa  # noqa: E402

OUT = ROOT / "templates" / "assets"


def simplify(pts: list, tolerance: float) -> list:
    """Drop points that lie closer than the tolerance to the line between their neighbours (Douglas-Peucker)."""
    if len(pts) < 3:
        return pts
    (ax, ay), (bx, by) = pts[0], pts[-1]
    length = math.hypot(bx - ax, by - ay)

    def far(p):
        return math.hypot(p[0] - ax, p[1] - ay) if length < 1e-9 else abs((by - ay) * p[0] - (bx - ax) * p[1] + bx * ay - by * ax) / length
    i = max(range(1, len(pts) - 1), key=lambda k: far(pts[k]))
    if far(pts[i]) <= tolerance:
        return [pts[0], pts[-1]]
    return simplify(pts[:i + 1], tolerance)[:-1] + simplify(pts[i:], tolerance)


def area(r: list) -> float:
    return abs(sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(r, r[1:] + r[:1]))) / 2


def path(rings: list, smallest: float) -> str:
    big = sorted(rings, key=area, reverse=True)
    keep = [r for i, r in enumerate(big) if len(r) > 3 and (i == 0 or area(r) >= smallest)]
    return "".join("M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in r[:-1]) + "Z" for r in keep)


def write(name: str, view: tuple, shapes: dict[str, tuple[str, str]], credit: str) -> None:
    body = "\n".join(f'  <path id="{code}" aria-label="{label}" d="{d}"/>' for code, (label, d) in shapes.items())
    (OUT / name).write_text(f'<!-- {credit} -->\n<svg xmlns="http://www.w3.org/2000/svg" viewBox="{" ".join(map(str, view))}">\n{body}\n</svg>\n', "utf8")
    print(f"{name}: {len(shapes)} shapes, {(OUT / name).stat().st_size:,} bytes")


def make_usa(source: Path) -> None:
    topo, scale = json.loads(source.read_text("utf8")), 0.72
    (kx, ky), (tx, ty) = topo["transform"]["scale"], topo["transform"]["translate"]
    arcs = []
    for arc in topo["arcs"]:
        x = y = 0
        pts = []
        for dx, dy in arc:
            x, y = x + dx, y + dy
            pts.append(((x * kx + tx) * scale, (y * ky + ty) * scale))
        closed = pts[0] == pts[-1] and len(pts) > 4
        half = len(pts) // 2
        arcs.append(simplify(pts[:half + 1], 0.4)[:-1] + simplify(pts[half:], 0.4) if closed else simplify(pts, 0.4))

    def ring(ids):
        out = []
        for i in ids:
            pts = arcs[i] if i >= 0 else arcs[~i][::-1]
            out += pts if not out else pts[1:]
        return out
    shapes = {}
    for g in topo["objects"]["states"]["geometries"]:
        if g["id"] in usa.STATES:
            code, name = usa.STATES[g["id"]]
            polys = g["arcs"] if g["type"] == "MultiPolygon" else [g["arcs"]]
            shapes[code.lower()] = (name, path([ring(p[0]) for p in polys], 6))
    missing = {c.lower() for c, _ in usa.STATES.values()} - set(shapes)
    if missing:
        raise SystemExit(f"no shape for {missing}")
    write("usa.svg", (0, 0, 702, 439), dict(sorted(shapes.items())), "State shapes: US Census Bureau, by way of us-atlas (ISC licence); simplified")


def mercator(lat: float) -> float:
    return math.degrees(math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)))


def conic(lon: float, lat: float) -> tuple[float, float]:
    """Lambert conformal conic with Statistics Canada's settings: parallels 49 and 77 north, centre 91.867 west, 63.39 north."""
    p1, p2, p0, l0 = (math.radians(d) for d in (49, 77, 63.390675, -91.866667))

    def f(p):
        return math.tan(math.pi / 4 + p / 2)
    n = math.log(math.cos(p1) / math.cos(p2)) / math.log(f(p2) / f(p1))
    k = math.cos(p1) * f(p1) ** n / n
    r, turn = k / f(math.radians(lat)) ** n, n * (math.radians(lon) - l0)
    return r * math.sin(turn), r * math.cos(turn) - k / f(p0) ** n  # y grows to the south, as on a screen


def make_canada(source: Path) -> None:
    raw: dict[str, list] = {}
    for code, d in re.findall(r'<path\s+id="([a-z]{2})"\s+aria-label="[^"]*"\s+d="([^"]+)"', source.read_text("utf8")):
        rings, cur, x, y, start, cmd = [], None, 0.0, 0.0, (0.0, 0.0), ""
        t = re.findall(r"[a-zA-Z]|-?\d*\.?\d+(?:e-?\d+)?", d)
        i = 0
        while i < len(t):
            if t[i].isalpha():
                cmd = t[i]
                i += 1
                if cmd in "zZ":
                    rings.append(cur + [cur[0]])
                    cur, (x, y) = None, start
                elif cmd not in "mMlL":
                    raise SystemExit(f"{code}: this map uses the drawing command {cmd!r}, which this program does not know")
                continue
            nx, ny = float(t[i]), float(t[i + 1])
            i += 2
            x, y = (x + nx, y + ny) if cmd in "ml" else (nx, ny)
            if cmd in "mM":
                start, cur, cmd = (x, y), [(x, y)], "l" if cmd == "m" else "L"
            else:
                cur.append((x, y))
        raw[code] = rings
    if len(raw) != 13:
        raise SystemExit(f"expected 13 provinces and territories, found {sorted(raw)}")

    # Four known lines give the scale: Alberta lies between 49 and 60 north and ends at 110 west; Yukon starts at 141 west.
    ab, yt = [p for r in raw["ab"] for p in r], [p for r in raw["yt"] for p in r]
    west, east, south, north = min(p[0] for p in yt), max(p[0] for p in ab), max(p[1] for p in ab), min(p[1] for p in ab)
    unit, unit_y = (east - west) / 31, (south - north) / (mercator(60) - mercator(49))
    if abs(unit / unit_y - 1) > 0.01:
        raise SystemExit(f"this map is not in the Mercator view: {unit:.3f} against {unit_y:.3f} units a degree")

    def place(p):
        lat = math.degrees(2 * math.atan(math.exp(math.radians(mercator(49) + (south - p[1]) / unit))) - math.pi / 2)
        return conic(-141 + (p[0] - west) / unit, lat)

    def bend(r):  # a long straight border on the old map is a curve on the new one, so it gets points in between
        out = []
        for a, b in zip(r, r[1:]):
            n = max(1, math.ceil(math.hypot(b[0] - a[0], b[1] - a[1]) / (2 * unit)))
            out += [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(n)]
        return out + [r[-1]]
    placed = {c: [[place(p) for p in bend(r)] for r in rings] for c, rings in raw.items()}
    every = [p for rings in placed.values() for r in rings for p in r]
    left, top, wide, high = min(p[0] for p in every), min(p[1] for p in every), max(p[0] for p in every), max(p[1] for p in every)
    scale = 640 / (wide - left)
    names, shapes = {c.lower(): n for c, n in can.STATES.values()}, {}
    for code, rings in placed.items():
        small = []
        for r in rings:
            r = [((x - left) * scale, (y - top) * scale) for x, y in r]
            half = len(r) // 2
            small.append(simplify(r[:half + 1], 0.35)[:-1] + simplify(r[half:], 0.35))
        shapes[code] = (names[code], path(small, 8))
    write("canada.svg", (0, 0, 640, round((high - top) * scale)), dict(sorted(shapes.items())), "Map: MapSVG (mapsvg.com/maps/canada), CC BY 4.0; view changed from Mercator to conic, simplified")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    make_usa(Path(sys.argv[1]))
    make_canada(Path(sys.argv[2]))
