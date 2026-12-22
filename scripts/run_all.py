"""Run the update for every country, each one on its own. This is what GitHub starts.

Plain-English summary
---------------------
1. Look up which countries are due. The schedule that started the run decides, not the clock, because GitHub often starts
   a run an hour late. A run that a person starts by hand does all countries.
2. Run scripts/update.py for each country as a separate program. A crash in one never touches the others.
3. If a country crashed, put its own files back as they were in git, so nothing half-written goes live.
4. Write logs/alerts.md (all open problems, by country) and logs/report.md (what changed, by country).

Exit codes: 0 = all fine, 2 = something needs a human look (the finished countries can still be published).
The names of crashed countries go to GITHUB_OUTPUT as crashed=...

Run:  python scripts/run_all.py                                  (all countries, light)
      python scripts/run_all.py --full                           (all countries, also the slow files)
      python scripts/run_all.py --schedule "30 23 * * *"         (what this line of the schedule asks for)
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import countries  # noqa: E402

SCHEDULES = {  # the same lines as in .github/workflows/update.yml: (countries, full run)
    "*/30 4-12 * * 1-5": (["ind"], False),
    "0 13 * * 1-5": (["ind"], False),
    "15 13 * * *": (["ind"], True),
    "45 13,14,16 * * 1-5": (["usa", "can"], False),
    "15 19 * * 1-5": (["usa", "can"], False),
    "30 23 * * *": (["usa", "can"], True),
}


def own_files(code: str, tracked: list[str]) -> list[str]:
    """The saved files that belong to one country. India's are the ones outside the folders of the others."""
    slugs = {c: countries.module(c).SLUG for c in countries.CODES}
    inside = tuple(f"{top}/{s}/" for top in ("data", "docs", "reports") for c, s in slugs.items() if s and (c == code or code == "ind"))
    return [f for f in tracked if f.startswith(inside)] if slugs[code] else [f for f in tracked if not f.startswith(inside)]


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout


def restore(code: str) -> None:
    old = own_files(code, git("ls-files", "data", "docs", "reports").splitlines())
    if old:
        git("checkout", "--", *old)
    for f in own_files(code, git("ls-files", "--others", "--exclude-standard", "data", "docs", "reports").splitlines()):
        (ROOT / f).unlink()  # written by the crashed run, not in git


def read(code: str, name: str) -> str:
    slug = countries.module(code).SLUG
    p = ROOT / "reports" / slug / name if slug else ROOT / "reports" / name
    return p.read_text("utf8").strip() if p.exists() else ""


def run(codes: list[str], full: set[str], start=None) -> tuple[int, list[str]]:
    """Returns (exit code, crashed countries). start(code, full) runs one country and returns its exit code."""
    def program(code, whole):
        return subprocess.run([sys.executable, "scripts/update.py", "--country", code, *([] if whole else ["--light"])], cwd=ROOT).returncode
    crashed, report = [], []
    for code in codes:
        print(f"===== {countries.module(code).NAME}", flush=True)
        result = (start or program)(code, code in full)
        if result not in (0, 2):
            crashed.append(code)
            restore(code)
        else:
            report.append(read(code, "last-run.md"))
    problems = []
    for code in countries.CODES:  # also the ones that were not due: their open problems are still open
        name = countries.module(code).NAME
        if code in crashed:
            problems.append(f"**{name}**\n- the update crashed. The site keeps the last good version; see the run log")
        elif (text := read(code, "alerts.md")) and text != "None":
            problems.append(f"**{name}**\n{text}")
    logs = ROOT / "logs"
    logs.mkdir(exist_ok=True)
    (logs / "alerts.md").write_text("\n\n".join(problems) + "\n" if problems else "None\n", "utf8")
    (logs / "report.md").write_text("\n\n".join(report) + "\n", "utf8")
    return (2 if problems else 0), crashed


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--schedule", default="", help="the line of the schedule that started this run")
    ap.add_argument("--full", action="store_true", help="also ask for the slow files")
    args = ap.parse_args()
    if args.schedule and args.schedule not in SCHEDULES:
        print(f"FAILED: scripts/run_all.py does not know the schedule {args.schedule!r}; add it to SCHEDULES", file=sys.stderr)
        return 1
    codes, full = SCHEDULES[args.schedule] if args.schedule else (list(countries.CODES), args.full)
    code, crashed = run(codes, set(codes) if full else set())
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf8") as f:
            f.write(f"code={code}\ncrashed={' '.join(crashed)}\n")
    print((ROOT / "logs" / "alerts.md").read_text("utf8"))
    return code


if __name__ == "__main__":
    sys.exit(main())
