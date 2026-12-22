"""Three countries, one run: a crash in one must never touch the others, and nothing half-written may stay."""
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import run_all  # noqa: E402


@pytest.fixture
def repo(tmp_path, monkeypatch):
    for f in ("data/latest.json", "data/us/latest.json", "data/ca/latest.json", "docs/index.html", "docs/us/index.html", "docs/ca/index.html", "reports/alerts.md", "reports/ca/alerts.md"):
        (tmp_path / f).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / f).write_text("None" if f.endswith(".md") else "good")
    for cmd in (["init", "-q"], ["add", "."], ["-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false", "commit", "-q", "-m", "x"]):
        subprocess.run(["git", *cmd], cwd=tmp_path, check=True)
    monkeypatch.setattr(run_all, "ROOT", tmp_path)
    return tmp_path


def test_a_crash_in_one_country_leaves_the_others_alone(repo):
    folder = {"ind": "", "usa": "us/", "can": "ca/"}

    def start(code, full):
        (repo / f"data/{folder[code]}latest.json").write_text(f"new {code}")
        (repo / f"docs/{folder[code]}half.html").write_text("half")
        return 1 if code == "usa" else 0
    code, crashed = run_all.run(["ind", "usa", "can"], set(), start)
    assert (code, crashed) == (2, ["usa"])
    assert (repo / "data/latest.json").read_text() == "new ind" and (repo / "data/ca/latest.json").read_text() == "new can"
    assert (repo / "data/us/latest.json").read_text() == "good" and not (repo / "docs/us/half.html").exists()
    assert (repo / "docs/half.html").exists() and "United States" in (repo / "logs/alerts.md").read_text()


def test_a_crash_in_india_does_not_undo_the_others(repo):
    def start(code, full):
        (repo / ("data/latest.json" if code == "ind" else "data/ca/latest.json")).write_text("new " + code)
        return 1 if code == "ind" else 0
    assert run_all.run(["can", "ind"], set(), start)[1] == ["ind"]
    assert (repo / "data/latest.json").read_text() == "good" and (repo / "data/ca/latest.json").read_text() == "new can"


def test_open_problems_of_a_country_that_was_not_due_stay_open(repo):
    (repo / "reports/ca/alerts.md").write_text("- cpi: too old\n")
    assert run_all.run(["ind"], set(), lambda c, f: 0) == (2, [])
    assert "**Canada**\n- cpi: too old" in (repo / "logs/alerts.md").read_text()


def test_the_schedule_is_the_same_in_the_workflow_and_in_the_program():
    lines = re.findall(r'- cron: "([^"]+)"', (ROOT / ".github/workflows/update.yml").read_text("utf8"))
    assert lines == list(run_all.SCHEDULES)
    assert {c for codes, full in run_all.SCHEDULES.values() if full for c in codes} == {"ind", "usa", "can"}  # each gets one full run


def test_an_unknown_schedule_stops_loudly(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["run_all.py", "--schedule", "1 1 1 1 1"])
    assert run_all.main() == 1 and "does not know the schedule" in capsys.readouterr().err
