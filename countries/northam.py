"""What the United States and Canada share: the same 16 indicators and, where it makes sense, the same limits.

The limits were fixed before the health score was tested against past recessions. They are this site's own choice, except
where an official target exists (the Bank of Canada's 1% to 3% inflation band; the Fed aims for 2%).
usa.py and can.py take everything from here and add their own sources, texts and map.
"""
from __future__ import annotations

import datetime as dt

from .signals import GOOD, INF, NODATA, WARN, WATCH, bands, leading_index, three_months  # noqa: F401

TZ = dt.timezone(dt.timedelta(hours=-5))  # US Eastern standard time, for "data checked" dates
TZ_NAME = "Eastern"
FIRST_YEAR = 1985
CALENDAR_FILES = ("calendar.json",)
CALENDAR_ALERT = "add the new dates to calendar.json"
INDICATOR_IDS = [
    "cpi", "core_cpi", "ppi", "unemployment", "bank_credit", "policy_rate",          # past / lagging
    "factory_output", "retail_sales", "exports", "jobs", "gdp",                      # present / coincident
    "home_building", "share_prices", "yield_spread", "household_outlook", "oecd_cli",  # future / leading
]
POLICY, SHARES = "policy_rate", "share_prices"
INDEX_KEYS = ("oecd_cli", "household_outlook", "yield_spread")
EXTRA_LEVELS: dict = {}
DAILY_CHARTS: dict = {}
NOT_NEWS = ("yield_spread", "oecd_cli", "share_prices")
# These sources work out many old months again at every release. The site follows them, but does not report each one.
QUIET_REVISIONS = {"oecd_cli", "factory_output", "retail_sales", "exports", "home_building", "gdp", "bank_credit", "jobs", "unemployment", "household_outlook", "core_cpi", "ppi", "yield_spread", "share_prices"}
FULL_SERIES = set(INDICATOR_IDS) - {"policy_rate"}

# --------------------------------------------------------------------------- checks before a number goes live
SANE_RANGE = {
    "cpi": (-4, 12), "core_cpi": (-1, 10), "ppi": (-15, 30), "unemployment": (1, 20), "bank_credit": (-15, 35), "policy_rate": (-1, 15),
    "factory_output": (-35, 40), "retail_sales": (-35, 55), "exports": (-60, 90), "jobs": (-20, 20), "gdp": (-20, 20), "home_building": (-70, 110),
    "share_prices": (50, 2000), "yield_spread": (-500, 600), "household_outlook": (-5, 200), "oecd_cli": (90, 110),
}
MAX_JUMP = {
    "cpi": 2, "core_cpi": 1.5, "ppi": 7, "unemployment": 2, "bank_credit": 6, "policy_rate": 1.25, "factory_output": 12, "retail_sales": 14,
    "exports": 30, "jobs": 5, "gdp": 7, "home_building": 40, "yield_spread": 120, "household_outlook": 25, "oecd_cli": 2,
}
MAX_JUMP_RELATIVE = {"share_prices": 0.25}

# --------------------------------------------------------------------------- signals
def unemployment_rise(history: list[tuple[str, float]]) -> float | None:
    """The idea of the Sahm rule: how far the 3-month average stands above its lowest value of the 12 months before.
    A month without a number is left out of the average; two of three must be there."""
    by = {d[:7]: v for d, v in history}

    def before(key, n):
        y, m = int(key[:4]), int(key[5:]) - n
        while m < 1:
            y, m = y - 1, m + 12
        return f"{y}-{m:02d}"

    def mean(key):
        got = [by[k] for k in (before(key, i) for i in range(3)) if k in by]
        return sum(got) / len(got) if len(got) >= 2 else None
    if not by:
        return None
    last = max(by)
    past = [x for x in (mean(before(last, n)) for n in range(1, 13)) if x is not None]
    now = mean(last)
    return None if now is None or len(past) < 10 else round(max(now - min(past), 0), 2)


SCORE_FROM_HISTORY = {"unemployment": unemployment_rise}


def make_signal(gdp_good: float, survey_good: float, survey_warn: float, inflation: str, survey: str, unit: str):
    """signal_for() of one country."""
    fmt = f"{{:g}}{unit}"

    def signal_for(key: str, r: dict, latest: dict, history: list[tuple[str, float]] | None = None) -> tuple[str | None, str]:
        v = r["value"]
        if key in ("cpi", "core_cpi"):
            return bands(v, (1, 3), [(3, 4), (0, 1)]), inflation
        if key == "ppi":
            return bands(v, (0, 4), [(4, 8), (-3, 0)]), "producer price rises above 4% reach the shops later; a rise above 8% is a warning"
        if key == "unemployment":
            up = unemployment_rise(history or [])
            if up is None:
                return NODATA, "about a year of monthly numbers is needed before the rise can be judged"
            why = f"the 3-month average is {up:g} points above its lowest value of the past year; a rise of 0.5 points has come with past recessions"
            return (GOOD if up < 0.3 else WATCH if up < 0.5 else WARN), why
        if key == "bank_credit":
            return bands(v, (3, 8), [(0, 3), (8, 12)]), "lending growth of 3% to 8% is healthy; much faster is risky, and a fall is a credit squeeze"
        if key == "policy_rate":
            cpi = latest.get("cpi", {}).get("value")
            if cpi is None:
                return NODATA, "needs inflation to judge the real policy rate"
            real = round(v - cpi, 2)
            s = bands(real, (0, 2), [(-1, 0), (2, 3)])
            return s, f"after inflation the rate is {real:+.2f} points, {'inside' if s == GOOD else 'outside'} the 0 to 2 range that neither pushes nor brakes hard"
        if key in ("factory_output", "retail_sales"):
            return bands(v, (1, INF), [(-1, 1)]), "growth of 1% or more is healthy; below -1% is a clear fall"
        if key == "exports":
            return bands(v, (2, INF), [(-3, 2)]), "growth of 2% or more is healthy; below -3% is a clear fall"
        if key == "jobs":
            return bands(v, (1, INF), [(0, 1)]), "job growth of 1% or more keeps pace with the workforce; below zero means fewer people at work than a year ago"
        if key == "gdp":
            return bands(v, (gdp_good, INF), [(0, gdp_good)]), f"real growth of {gdp_good:g}% or more is a normal pace for this economy"
        if key == "home_building":
            return bands(v, (0, INF), [(-10, 0)]), "home building turns early: a fall of more than 10% often comes before a slowdown"
        if key == "share_prices":
            return three_months(r, history)
        if key == "yield_spread":
            return bands(v, (100, INF), [(0, 100)]), "a 10-year yield well above the 3-month rate signals normal growth; below zero (inversion) came before past recessions"
        if key == "household_outlook":
            return bands(v, (survey_good, INF), [(survey_warn, survey_good)]), f"{survey}; {fmt.format(survey_good)} or more is close to normal, below {fmt.format(survey_warn)} is unusually weak"
        if key == "oecd_cli":
            return leading_index(r)
        return None, "no rule"
    return signal_for


def make_rules_doc(gdp_good: float, survey_good: float, survey_warn: float, target: str) -> dict[str, str]:
    """The same limits in words, for the methodology page."""
    prices = f"Good 1% to 3%. Watch closely 0% to 1% or 3% to 4%. Warning sign below 0% or above 4% ({target})."
    return {
        "cpi": prices, "core_cpi": prices,
        "ppi": "Good 0% to 4%. Watch closely 4% to 8%, or -3% to 0%. Warning sign outside -3% to 8%.",
        "unemployment": "Judged on its rise, not its level: the 3-month average against its lowest value of the 12 months before (the idea of the Sahm rule). Good below 0.3 points. Watch closely 0.3 to 0.5. Warning sign at 0.5 points or more.",
        "bank_credit": "Good 3% to 8%. Watch closely 0% to 3% or 8% to 12%. Warning sign below 0% or above 12%.",
        "policy_rate": "Judged on the real policy rate (policy rate minus consumer inflation). Good 0 to 2 points. Watch closely -1 to 0 or 2 to 3 points. Warning sign outside -1 to 3 points.",
        "factory_output": "Good at 1% growth or more. Watch closely -1% to 1%. Warning sign below -1%.",
        "retail_sales": "Good at 1% growth or more, after inflation. Watch closely -1% to 1%. Warning sign below -1%.",
        "exports": "Good at 2% growth or more. Watch closely -3% to 2%. Warning sign below -3%.",
        "jobs": "Good at 1% growth or more. Watch closely 0% to 1%. Warning sign below 0%.",
        "gdp": f"Good at {gdp_good:g}% real growth or more. Watch closely 0% to {gdp_good:g}%. Warning sign below 0%.",
        "home_building": "Housing starts, 3-month average against a year earlier. Good at 0% or more. Watch closely -10% to 0%. Warning sign below -10%.",
        "share_prices": "Judged on the change over about 3 months. Good when down less than 5% (or up). Watch closely when down 5% to 10%. Warning sign when down more than 10%.",
        "yield_spread": "10-year government yield minus the 3-month rate. Good at 100 basis points or more. Watch closely 0 to 100. Warning sign below 0 (an inverted curve).",
        "household_outlook": f"Limits come from the survey's own history. Good at {survey_good:g} or more. Watch closely {survey_warn:g} to {survey_good:g}. Warning sign below {survey_warn:g}.",
        "oecd_cli": "Good when above 100 and rising. Watch closely when above 100 but falling, or below 100 but rising. Warning sign when below 100 and falling.",
    }


RISK = {"hot": [("cpi", 3, "consumer inflation"), ("ppi", 8, "producer price inflation")], "very_hot": 4, "low": 1, "very_low": 0,
        "credit": (0, 3, 8, 12), "weak": 2, "very_weak": 4}
RISK_DOC = [
    ("Inflationary pressure", "Moderate when consumer inflation is above 3% or producer prices rise more than 8%. High when consumer inflation is above 4%."),
    ("Weak price growth", "Moderate when consumer inflation is below 1%. High when it is below 0%."),
    ("Credit overheating", "Moderate when bank credit grows by more than 8%. High above 12%."),
    ("Credit slowdown", "Moderate when bank credit grows by less than 3%. High below 0%."),
    ("Weak demand", "Counts activity signals that are not Good (GDP, factory output, retail sales, exports, home building). Moderate at 2, high at 4 or when 2 are Warning signs."),
    ("Employment deterioration", "Moderate when the unemployment signal is Watch closely, high when it is a Warning sign."),
]
ACTIVITY = ["gdp", "factory_output", "retail_sales", "exports", "home_building"]
EVIDENCE_KEYS = [*ACTIVITY, "jobs", "unemployment", "household_outlook", "yield_spread", "share_prices"]
TARGET = {"cpi": 2.0, "core_cpi": 2.0, "ppi": 2.0, "bank_credit": 5.5}
LOWER_IS_BETTER = {"unemployment"}
NO_DIRECTION = {"policy_rate", "yield_spread"}

# --------------------------------------------------------------------------- how numbers are printed
_pct, _signed = (lambda v: f"{v:.1f}%"), (lambda v: f"{v:+.1f}%")
SHOW = {k: _signed for k in ("factory_output", "retail_sales", "exports", "jobs", "home_building")} | {k: _pct for k in ("cpi", "core_cpi", "ppi", "unemployment", "bank_credit", "gdp")} | {
    "policy_rate": lambda v: f"{v:.2f}%", "yield_spread": lambda v: f"{v:+.0f} bps", "share_prices": lambda v: f"{v:.1f}", "oecd_cli": lambda v: f"{v:.2f}"}
CHANGE_UNIT = {"yield_spread": "bps"}


def series(rate: str, survey: tuple, target: str) -> dict:
    """key: (short name, unit, digits, frequency, reference line or None)"""
    return {
        "gdp": ("GDP growth", "%", 1, "quarterly", None), "cpi": ("Consumer inflation", "%", 1, "monthly", (2, target)), "core_cpi": ("Core inflation", "%", 1, "monthly", (2, target)),
        "ppi": ("Producer price inflation", "%", 1, "monthly", None), "unemployment": ("Unemployment rate", "%", 1, "monthly", None), "jobs": ("Job growth", "%", 1, "monthly", None),
        "factory_output": ("Factory output growth", "%", 1, "monthly", None), "retail_sales": ("Retail sales growth, after inflation", "%", 1, "monthly", None), "exports": ("Goods exports growth", "%", 1, "monthly", None),
        "home_building": ("Housing starts growth", "%", 1, "monthly", None), "bank_credit": ("Bank credit growth", "%", 1, "quarterly", None), "policy_rate": (rate, "%", 2, "monthly", None),
        "yield_spread": ("10-year yield minus 3-month rate", "bps", 0, "monthly", (0, "Zero: a warning below")), "share_prices": ("Share price index (2015 = 100)", "", 1, "monthly", None),
        "household_outlook": survey, "oecd_cli": ("OECD leading index", "", 2, "monthly", (100, "Long-term trend 100")),
    }


NOT_OFFERED = {"share_prices": "share prices come from the stock exchanges"}
HOME_CHART = ["cpi", "gdp", "factory_output", "oecd_cli"]
MAIN_GAUGE = "Consumer inflation (CPI)"

# --------------------------------------------------------------------------- health score
SCORE_GROUPS = [
    ("growth", "Economic growth", {"gdp": 10, "factory_output": 8, "exports": 3, "oecd_cli": 6}),
    ("jobs", "Employment", {"unemployment": 12, "jobs": 6}),
    ("prices", "Inflation", {"cpi": 12, "core_cpi": 6, "ppi": 4}),
    ("markets", "Financial conditions", {"bank_credit": 4, "policy_rate": 3, "yield_spread": 5, "share_prices": 3}),
    ("demand", "Consumer demand", {"retail_sales": 10, "household_outlook": 4, "home_building": 4}),
]


def anchors(gdp_good: float, survey: list) -> dict:
    """(value, points). 70 points is the border between Good and Watch closely, 40 the border to Warning sign."""
    prices = [(-3, 0), (0, 40), (1, 70), (1.75, 100), (2.25, 100), (3, 70), (4, 40), (8, 0)]
    return {
        "gdp": [(-4, 0), (0, 40), (gdp_good, 70), (gdp_good + 2, 100)], "factory_output": [(-8, 0), (-1, 40), (1, 70), (5, 100)], "exports": [(-20, 0), (-3, 40), (2, 70), (10, 100)],
        "oecd_cli": [(97, 0), (99, 40), (100, 70), (102, 100)], "unemployment": [(0, 100), (0.3, 70), (0.5, 40), (2, 0)], "jobs": [(-4, 0), (0, 40), (1, 70), (2.5, 100)],
        "cpi": prices, "core_cpi": prices, "ppi": [(-8, 0), (-3, 40), (0, 70), (1.5, 100), (2.5, 100), (4, 70), (8, 40), (16, 0)],
        "bank_credit": [(-6, 0), (0, 40), (3, 70), (4.5, 100), (6.5, 100), (8, 70), (12, 40), (20, 0)], "policy_rate": [(-4, 0), (-1, 40), (0, 70), (0.5, 100), (1.5, 100), (2, 70), (3, 40), (6, 0)],
        "yield_spread": [(-100, 0), (0, 40), (100, 70), (200, 100)], "share_prices": [(-25, 0), (-10, 40), (-5, 70), (5, 100)],
        "retail_sales": [(-8, 0), (-1, 40), (1, 70), (5, 100)], "household_outlook": survey, "home_building": [(-30, 0), (-10, 40), (0, 70), (15, 100)],
    }


SCORE_NOTE = {"policy_rate": "policy rate minus consumer inflation, in points", "share_prices": "% change over about 3 months", "unemployment": "rise of the 3-month average above its 12-month low, in points"}
SCORE_NAMES = {"unemployment": "Rise in unemployment"}
SLIDERS = {"gdp", "cpi", "ppi", "unemployment", "factory_output", "bank_credit", "retail_sales", "policy_rate"}
POLICY_RANGE = [0, 8]
BACKTEST_SERIES = ["gdp", "factory_output", "exports", "oecd_cli", "cpi", "jobs", "unemployment"]  # the ones with official history back to 1985

PERSONAS = [("salaried", "I earn a salary"), ("loan", "I have a mortgage"), ("student", "I am a student or parent"),
            ("business", "I run a small business"), ("retiree", "I am retired"), ("investor", "I save or invest")]
NAV = [("", "Dashboard"), ("indicators/", "Indicators"), ("compare/", "Compare"), ("time-machine/", "Time machine"), ("score/", "Health score"),
       ("affects-me/", "How it affects me"), ("world/", "Globe"), ("prices/", "Prices"), ("states/", "States"), ("data/", "Data")]


def growth_words(readings: dict, signal_for) -> str:
    g = readings["gdp"]["value"]
    word = {GOOD: "solid", WATCH: "slow", WARN: "negative"}[signal_for("gdp", readings["gdp"], readings)[0]]
    return f"The economy is {abs(g):.1f}% smaller than a year ago." if g < 0 else f"Growth is {word} at {g:.1f}%."
