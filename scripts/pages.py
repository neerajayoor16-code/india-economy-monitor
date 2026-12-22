"""All pages except the home page.

Plain-English summary
---------------------
build_pages() writes, inside docs/:
  indicators/ (one page per indicator, with its history chart), reviews/ (one page a month; older months stay as they were),
  compare/, time-machine/, score/, affects-me/, world/, states/, data/ (downloads), hi/ (Hindi), methodology/, about/,
  assets/ (style and scripts), feed.xml, calendar.ics, sitemap.xml, robots.txt and .nojekyll.
Every page gets a title, a description and a canonical address for search engines.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import re
import shutil
from pathlib import Path

from jinja2 import Environment
from markupsafe import Markup

import history
import pages_tools as tools
import rules
import series

STEPS = [("past", "Step 1: Past / lagging"), ("present", "Step 2: Present / coincident"), ("future", "Step 3: Future / leading")]
NAV = [("", "Dashboard"), ("indicators/", "Indicators"), ("compare/", "Compare"), ("time-machine/", "Time machine"), ("score/", "Health score"),
       ("affects-me/", "How it affects me"), ("world/", "Globe"), ("states/", "States"), ("data/", "Data")]
FOOT = [("reviews/", "Monthly reviews"), ("methodology/", "Methodology"), ("about/", "About"), ("data/", "Downloads"),
        ("feed.xml", "News feed (RSS)"), ("calendar.ics", "Release calendar"), ("hi/", "हिन्दी")]
DAILY = {"nifty": ("Nifty 50", "", 0, "daily", None), "yield_spread": ("10-year bond yield minus repo rate", "bps", 0, "daily", (0, "Zero: a warning below"))}


def svg_chart(rows: list[dict], unit: str = "") -> str:
    """A still picture of the history, for readers without JavaScript and for search engines. Needs 2 or more points."""
    if len(rows) < 2:
        return ""
    w, h, pl, pr, pt, pb = 480, 240, 70, 12, 18, 40  # small viewBox + 16px text = readable on phones
    vals = [r["value"] for r in rows]
    lo, hi = min(vals), max(vals)
    if hi == lo:
        lo, hi = lo - 1, hi + 1
    pad = (hi - lo) * 0.1
    lo, hi = lo - pad, hi + pad
    days = [dt.date.fromisoformat(r["period_end"]).toordinal() for r in rows]

    def x(i):
        return pl + (w - pl - pr) * ((days[i] - days[0]) / ((days[-1] - days[0]) or 1))

    def y(v):
        return pt + (h - pt - pb) * (1 - (v - lo) / (hi - lo))
    pts = " ".join(f"{x(i):.1f},{y(v):.1f}" for i, v in enumerate(vals))
    dots = "" if len(rows) > 30 else "".join(
        f'<circle cx="{x(i):.1f}" cy="{y(v):.1f}" r="4" fill="var(--series)"><title>{rows[i]["period_label"]}: {v:g}{unit}</title></circle>'
        for i, v in enumerate(vals))
    fmt = (lambda v: f"{v:,.0f}") if abs(hi) >= 1000 else (lambda v: f"{v:.1f}")
    ink = 'font-size="16" fill="var(--muted)"'
    return (
        f'<svg class="chart" viewBox="0 0 {w} {h}" role="img" aria-label="History chart, {rows[0]["period_label"]} to {rows[-1]["period_label"]}">'
        f'<line x1="{pl}" y1="{h - pb}" x2="{w - pr}" y2="{h - pb}" stroke="var(--grid)"/>'
        f'<text x="{pl - 8}" y="{pt + 4}" text-anchor="end" {ink}>{fmt(hi)}</text>'
        f'<text x="{pl - 8}" y="{h - pb}" text-anchor="end" {ink}>{fmt(lo)}</text>'
        f'<text x="{pl}" y="{h - 12}" {ink}>{rows[0]["period_label"]}</text>'
        f'<text x="{w - pr}" y="{h - 12}" text-anchor="end" {ink}>{rows[-1]["period_label"]}</text>'
        f'<polyline points="{pts}" fill="none" stroke="var(--series)" stroke-width="2" stroke-linejoin="round"/>{dots}</svg>'
    )


def compact_json(obj) -> Markup:
    """Small JSON that is safe inside a <script> block."""
    import json
    text = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    return Markup(text.replace("</", "<\\/").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))


def write_assets(out: Path, assets: Path, readings: dict) -> str:
    """Copy the style, scripts, fonts and map shapes, and write the numbers for the globe. Returns the version of the whole set."""
    folder = out / "assets"
    folder.mkdir(parents=True, exist_ok=True)
    keep, digest = {"world.json"}, hashlib.sha256()
    for f in sorted(assets.iterdir()):
        shutil.copyfile(f, folder / f.name)
        digest.update(f.read_bytes())
        keep.add(f.name)
    numbers = tools.world_json(readings)
    (folder / "world.json").write_text(numbers, "utf8")
    digest.update(numbers.encode("utf8"))
    for old in folder.iterdir():  # files of an earlier design
        if old.name not in keep:
            old.unlink()
    return digest.hexdigest()[:10]  # a new address when a file changes, so browsers never use an old copy


def old_review(html: str) -> dict:
    """The words of a finished monthly review, taken out of its page, so that the page can get today's frame.
    The review itself is a record: not one word of it changes."""
    text = re.search(r"<!--review-->(.*)<!--/review-->", html, re.S) or re.search(r"<main[^>]*>(.*)</main>", html, re.S)
    title, desc = re.search(r"<title>(.*?) \| ", html, re.S), re.search(r'<meta name="description" content="([^"]*)"', html)
    if not (text and title and desc):
        raise ValueError("a saved monthly review has lost its title, description or text")
    return {"content": Markup(text.group(1).strip("\n").rstrip()), "title": Markup(title.group(1)), "description": Markup(desc.group(1))}


def build_pages(env: Environment, out: Path, version: str, indicators: list[dict], site: dict, cfg: dict, readings: dict) -> list[Path]:
    written: list[Path] = []
    today = dt.date.today()
    names = {i["key"]: i["name"] for i in indicators}

    def write(path: str, template: str = "pages.html.j2", **ctx):
        html = env.get_template(template).render(cfg=cfg, site=site, root="../" * path.count("/") or "./", path=path, steps=STEPS,
                                                 nav=NAV, foot=FOOT, assets_version=version, **ctx)
        target = out / path / "index.html"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(html, "utf8")
        written.append(target)

    for ind in indicators:
        key = ind["key"]
        name, unit, digits, freq, ref = (series.SERIES | DAILY)[key]
        hist = history.read(key)
        chart = {"name": name, "unit": unit, "digits": digits, "freq": freq, "points": [[r["period_end"], r["value"]] for r in hist],
                 "refs": [{"value": ref[0], "label": ref[1]}] if ref else []}
        rows = [{**r, "text": f"{r['value']:,.{digits}f}", "first": f"{r['first_value']:,.{digits}f}"
                 if r["first_value"] is not None and abs(r["first_value"] - r["value"]) > 1e-9 else ""} for r in reversed(hist)]
        write(f"indicators/{key}/", kind="indicator", ind=ind, title=f"{ind['name']}: {ind['value']} ({ind['period']})",
              description=f"{ind['name']} in India: {ind['value']} for {ind['period']}. {ind['signalLabel']}. "
                          f"What it means, why it matters, and its history, from {ind['officialSource']}.",
              chart=svg_chart(hist, "%" if unit == "%" else ""), chart_json=compact_json(chart), chart_name=name, history=rows,
              unit=unit, rule=rules.RULES_DOC[key], download=key not in series.NOT_OFFERED and key in series.SERIES,
              source_notes=[history.SOURCES[t] for t in dict.fromkeys(r["source"] for r in hist)])
    write("indicators/", kind="indicators", wide=True, indicators=indicators, context=site["context"], title="All indicators",
          description="India's 16 key economic indicators with their latest official values and signals, plus background numbers.")

    month_slug, month_label = today.strftime("%Y-%m"), today.strftime("%B %Y")
    write(f"reviews/{month_slug}/", kind="review", indicators=indicators, month_label=month_label,
          title=f"India's economy in {month_label}", description=f"{month_label}: {site['phaseHeadline']}. {site['verdictSummary'][:140]}")
    reviews = sorted((p.name for p in (out / "reviews").iterdir() if p.is_dir()), reverse=True)
    for slug in reviews:
        if slug != month_slug:
            write(f"reviews/{slug}/", kind="old_review", **old_review((out / "reviews" / slug / "index.html").read_text("utf8")))
    write("reviews/", kind="reviews", title="Monthly reviews", description="Monthly reviews of India's business cycle.",
          reviews=[{"slug": s, "label": dt.datetime.strptime(s, "%Y-%m").strftime("%B %Y")} for s in reviews])

    data = tools.tools_data()
    sources_json = compact_json(data["sources"])
    write("compare/", "compare.html.j2", wide=True, title="Compare indicators over time",
          description="Put up to four of India's economic indicators on one time line, back to 2005: GDP, inflation, factory output, the rupee and more.",
          series_json=compact_json(data["catalog"]), sources_json=sources_json, short=data["short"], min_points=series.MIN_POINTS)
    sc = tools.score_page(site, names, readings)
    write("time-machine/", "time_machine.html.j2", wide=True, title="Economic time machine",
          description="Pick any month since 2005 and compare India's economy with today: the 2008 crisis, demonetisation, GST, the lockdown and the 2022 inflation surge.",
          series_json=compact_json([s for s in data["catalog"]]), sources_json=sources_json, events_json=compact_json(tools.EVENTS),
          score_json=compact_json(sc["b"]["series"]))
    write("score/", "score.html.j2", wide=True, title="Economic health score (experimental)",
          description="One number from 0 to 100 for India's economy, with its weights, its data coverage and an open test against past crises.",
          model_json=compact_json(sc["model"]), bt_series_json=compact_json(sc["bt_series"]), bands_json=compact_json(sc["bands"]), **{
              k: sc[k] for k in ("s", "b", "detail", "bt_first", "bt_last", "min_coverage")})
    write("affects-me/", "affects_me.html.j2", wide=True, title="How does this affect me?",
          description="Work out your real raise, your home loan payment after a repo rate change, your own inflation rate and more. Runs on your device.",
          facts=tools.facts(readings, site), personas=tools.PERSONAS)
    write("world/", "world.html.j2", wide=True, title="India and the world",
          description="India next to China, Indonesia, Vietnam, Brazil and the United States: growth, inflation and more, with the period of every number.",
          **tools.world_page(readings))
    states = tools.states_page(readings)
    write("states/", "states.html.j2", wide=True, title="Inflation by state", description="A 3D map of retail inflation in every Indian state and union territory, from MoSPI, with the full list.",
          states_json=compact_json(states.pop("map")), **states)
    write("data/", "data.html.j2", title="Download the data", description="Free CSV files of India's main economic indicators, back to 2005, with their sources.",
          files=tools.write_downloads(out, indicators))
    write("hi/", "hindi.html.j2", lang="hi", title="भारत की अर्थव्यवस्था: आज की स्थिति",
          description="भारत के 16 आधिकारिक आर्थिक संकेतक सरल हिंदी में।", **tools.hindi_page(site, indicators))

    write("methodology/", kind="methodology", indicators=indicators, rules_doc=rules.RULES_DOC, phase_doc=rules.PHASE_DOC, risk_doc=rules.RISK_DOC,
          title="Methodology", description="Where every number comes from, how it is checked, and how the signals are decided.")
    write("about/", kind="about", title="About", description=cfg["description"])

    (out / "feed.xml").write_text(tools.feed_xml(cfg, names), "utf8")
    (out / "calendar.ics").write_bytes(tools.calendar_ics(cfg, today).encode("utf8"))
    urls = [""] + sorted(str(p.parent.relative_to(out)).replace("\\", "/") + "/" for p in written)
    sitemap = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    sitemap += [f"  <url><loc>{cfg['base_url']}/{u}</loc><lastmod>{today.isoformat()}</lastmod></url>" for u in urls]
    sitemap.append("</urlset>")
    (out / "sitemap.xml").write_text("\n".join(sitemap) + "\n", "utf8")
    (out / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {cfg['base_url']}/sitemap.xml\n", "utf8")
    (out / ".nojekyll").write_text("", "utf8")
    return written + [out / f for f in ("sitemap.xml", "robots.txt", "feed.xml", "calendar.ics")]
