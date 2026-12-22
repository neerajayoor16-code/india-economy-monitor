"""The countries this site covers, and the one the program works on right now.

Plain-English summary
---------------------
Each country has one file here (ind.py, usa.py, can.py). It holds everything that differs: the indicators, the limits
behind the signals, the gauges, the score weights, the currency, the map and the texts. The programs in scripts/ hold
no country facts. They ask cfg, which always answers for the active country.

    countries.use("usa")     switch to the United States
    cfg.GAUGES               the gauges of the active country
    countries.data_dir()     data/ for India, data/us/ and data/ca/ for the others

India is the default, so every program works as before when no country is named.
"""
from __future__ import annotations

import importlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CODES = ("ind", "usa", "can")  # in the order of the country switch
_active = "ind"


def use(code: str) -> None:
    global _active
    if code not in CODES:
        raise ValueError(f"unknown country {code!r}; choose from {CODES}")
    _active = code


def active() -> str:
    return _active


def module(code: str | None = None):
    return importlib.import_module(f"countries.{code or _active}")


class _Active:
    """cfg.X is X from the file of the active country. A missing X is an error that names the file."""

    def __getattr__(self, name: str):
        if name.startswith("__"):
            raise AttributeError(name)
        try:
            return getattr(module(), name)
        except AttributeError:
            raise AttributeError(f"countries/{_active}.py has no {name}") from None


cfg = _Active()


def ready(code: str) -> bool:
    """A country has a dashboard only when an update run has written all its numbers."""
    m = module(code)
    folder = ROOT / "data" / m.SLUG if m.SLUG else ROOT / "data"
    return all((folder / f).exists() for f in ("latest.json", "indicators.json", "site.json"))


def data_dir() -> Path:
    return ROOT / "data" / cfg.SLUG if cfg.SLUG else ROOT / "data"


def docs_dir(out: Path | None = None) -> Path:
    out = out or ROOT / "docs"
    return out / cfg.SLUG if cfg.SLUG else out
