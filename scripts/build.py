"""Build the website from data/*.json and templates/.

Plain-English summary:
  1. Read the data files (phases, indicators, steps).
  2. Check they have the expected shape. Any problem stops the build with an error.
  3. Put the data into the page template and write docs/index.html.

Every country is built the same way: India in docs/, the others in docs/us/ and docs/ca/. A country without a full set
of numbers is left out. A problem in one country never stops the others; the exit code is then 1.

Run:  python scripts/build.py            (writes docs/ for all countries)
      python scripts/build.py --check    (builds to a temp folder, writes nothing)
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined
from markupsafe import Markup

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [p for p in (str(ROOT), str(ROOT / "scripts")) if p not in sys.path]
import countries  # noqa: E402
from countries import cfg as country  # noqa: E402

TEMPLATES = ROOT / "templates"
OUT = ROOT / "docs"

REQUIRED_INDICATOR_KEYS = {
    "id", "step", "stepLabel", "name", "value", "period", "signal", "signalLabel",
    "summary", "officialSource", "plainEnglishDefinition", "whyItMatters",
    "everydayIndianExample", "goodOrBadVerdict",
}
VALID_STEPS = {"past", "present", "future"}
VALID_SIGNALS = {"good", "watch", "warn", "nodata"}
PHASE_KEYS = {"recovery", "expansion", "slowdown", "contraction"}


class BuildError(Exception):
    """Raised for any data problem. The build must stop, never guess."""


def load_json(name: str):
    path = countries.data_dir() / name
    try:
        return json.loads(path.read_text("utf8"))
    except FileNotFoundError as e:
        raise BuildError(f"missing data file: {path}") from e
    except json.JSONDecodeError as e:
        raise BuildError(f"{path} is not valid JSON: {e}") from e


def check_data(phases: dict, indicators: list, steps: list) -> None:
    if set(phases) != PHASE_KEYS:
        raise BuildError(f"phases.json must have exactly {sorted(PHASE_KEYS)}, got {sorted(phases)}")
    if len(indicators) != 16:
        raise BuildError(f"indicators.json must have 16 indicators, got {len(indicators)}")
    ids = [i.get("id") for i in indicators]
    if len(set(ids)) != len(ids):
        raise BuildError(f"duplicate indicator ids: {ids}")
    for ind in indicators:
        missing = REQUIRED_INDICATOR_KEYS - set(ind)
        if missing:
            raise BuildError(f"indicator {ind.get('id')} is missing {sorted(missing)}")
        if ind["step"] not in VALID_STEPS:
            raise BuildError(f"indicator {ind['id']} has bad step {ind['step']!r}")
        if ind["signal"] not in VALID_SIGNALS:
            raise BuildError(f"indicator {ind['id']} has bad signal {ind['signal']!r}")
        for k in REQUIRED_INDICATOR_KEYS - {"id"}:
            if not isinstance(ind[k], str) or not ind[k].strip():
                raise BuildError(f"indicator {ind['id']} field {k!r} is empty or not text")
    if [s.get("key") for s in steps] != ["past", "present", "future"]:
        raise BuildError("steps.json must list past, present, future in that order")


def js_json(obj) -> Markup:
    """JSON that is safe inside a <script> block (no '</script>' break-out)."""
    text = json.dumps(obj, ensure_ascii=False, indent=2)
    text = text.replace("</", "<\\/").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    # Keep the same 6-space indent as the rest of the script block.
    text = text.replace("\n", "\n      ")
    return Markup(text)


def check_site(site: dict, phases: dict) -> None:
    need = {"asOf", "phaseKey", "phaseHeadline", "verdictSummary", "counts", "gauges", "signposts", "whatsapp", "marker", "youAreHereBadge", "wave",
            "phaseReason", "risks", "evidence", "monthly", "score", "context"}
    missing = need - set(site)
    if missing:
        raise BuildError(f"site.json is missing {sorted(missing)}")
    if site["phaseKey"] not in phases:
        raise BuildError(f"site.json phaseKey {site['phaseKey']!r} is not a phase")
    c = site["counts"]
    if c["good"] + c["watch"] + c["warn"] + c["nodata"] != c["total"]:
        raise BuildError(f"signal counts do not add up: {c}")
    if not str(site["wave"].get("d", "")).startswith("M "):
        raise BuildError("site.json wave.d must be an SVG path text")
    if len(site["gauges"]) != 4:
        raise BuildError("site.json must have 4 gauges")


def site_config() -> dict:
    """data/site_config.json, with the name, description and address of the active country."""
    try:
        conf = json.loads((ROOT / "data" / "site_config.json").read_text("utf8"))
    except (FileNotFoundError, json.JSONDecodeError) as e:
        raise BuildError(f"data/site_config.json: {e}") from e
    if not str(conf.get("base_url", "")).startswith("https://") or conf["base_url"].endswith("/"):
        raise BuildError("site_config.json base_url must start with https:// and must not end with /")
    return conf | country.SITE | ({"base_url": f"{conf['base_url']}/{country.SLUG}"} if country.SLUG else {})


def build(site_dir: Path) -> list[Path]:
    """Build the active country. site_dir is docs/; the shared assets are always written there."""
    out_dir = countries.docs_dir(site_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    phases = load_json("phases.json")
    indicators = load_json("indicators.json")
    steps = load_json("steps.json")
    site = load_json("site.json")
    cfg = site_config()
    check_data(phases, indicators, steps)
    check_site(site, phases)
    phases = {k: dict(v) for k, v in phases.items()}
    phases[site["phaseKey"]]["badge"] = site["youAreHereBadge"]
    phases[site["phaseKey"]]["title"] += country.T["phase_today"]
    if [e for e in phases.values() if "today)" in e["title"]]:
        raise BuildError("phases.json titles must not say 'today': the build adds it to the current phase")

    import pages
    env = Environment(
        loader=FileSystemLoader(TEMPLATES),
        autoescape=True,
        undefined=StrictUndefined,  # a missing value is an error, not an empty string
        keep_trailing_newline=True,
    )
    latest = load_json("latest.json")
    readings = latest.get("readings", {})
    try:
        version = pages.write_assets(site_dir, TEMPLATES / "assets")
        lead, chart = country.lead(readings), pages.tools.home_chart(pages.series.catalog()[0])
    except (ValueError, KeyError, StopIteration) as e:
        raise BuildError(f"{type(e).__name__}: {e}") from e
    html = env.get_template("index.html.j2").render(
        phases_json=js_json(phases),
        indicators_json=js_json(indicators),
        step_meta_json=js_json(steps),
        whatsapp_json=js_json(site["whatsapp"]),
        phase_key_json=js_json(site["phaseKey"]),
        phases=phases, indicators=indicators, step_meta=steps, lead=lead, chart_json=pages.compact_json(chart),
        site=site, cfg=cfg, T=pages.texts(), nav=country.NAV, foot=pages.FOOT, root="./", assets=pages.assets_path(""), places=pages.switch(""), country_json=pages.script_facts(""), path="", wide=True, assets_version=version,
        title=country.T["home_title"].format(phase=site["phaseHeadline"]), description=cfg["description"],
    )
    target = out_dir / "index.html"
    target.write_text(html, "utf8")

    try:
        written = pages.build_pages(env, out_dir, version, indicators, site, cfg, readings)
    except (ValueError, KeyError, StopIteration) as e:
        raise BuildError(f"{type(e).__name__}: {e}") from e
    leftover = [p for p in [target, *written] if p.suffix == ".html" and ("{{" in p.read_text("utf8") or "{%" in p.read_text("utf8"))]
    if leftover:
        raise BuildError(f"unfilled template code in {leftover}")
    return [target, *written]


def build_all(site_dir: Path) -> tuple[list[Path], list[str]]:
    """Build every country that has its numbers. Returns (files, problems)."""
    written, problems, before = [], [], countries.active()
    try:
        for code in countries.CODES:
            if code != "ind" and not countries.ready(code):
                print(f"left out: {code} has no full set of numbers yet")
                continue
            countries.use(code)
            try:
                written += build(site_dir)
            except BuildError as e:
                problems.append(f"{code}: {e}")
    finally:
        countries.use(before)
    return written, problems


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="build into a temp folder only")
    args = ap.parse_args()
    if args.check:
        with tempfile.TemporaryDirectory() as tmp:
            written, problems = build_all(Path(tmp))
        print(f"{'FAILED' if problems else 'OK'}: build check, {len(written)} file(s)")
    else:
        written, problems = build_all(OUT)
        for p in written:
            print(f"wrote {p.relative_to(ROOT)} ({p.stat().st_size:,} bytes)")
    for p in problems:
        print(f"BUILD FAILED: {p}", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
