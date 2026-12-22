"""India: everything the programs need to know about this country. See countries/__init__.py.

Indicators and their sources, checks, signal limits, risks, gauges, health score, charts, tools and texts.
"""
from __future__ import annotations

import datetime as dt

from fetchers import GROUP_INDICATORS, GROUPS, INDICATOR_IDS  # noqa: F401

from .signals import GOOD, INF, NODATA, WARN, WATCH, bands, leading_index, three_months

CODE, SLUG, NAME = "IND", "", "India"
TZ, TZ_NAME = dt.timezone(dt.timedelta(hours=5, minutes=30)), "IST"
SITE = {}  # India uses data/site_config.json as it is
CALENDAR_FILES = ("calendar.json", "calendar_mospi.json")
CALENDAR_ALERT = "MoSPI's calendar may not list the next year yet"
FIRST_YEAR = 2005

# Which indicator plays which part
POLICY, SHARES = "repo_rate", "nifty"                       # judged against inflation; judged over three months
INDEX_KEYS = ("oecd_cli", "consumer_confidence", "industrial_outlook")  # plain index numbers, no % sign
QUIET_REVISIONS = {"oecd_cli"}                              # worked out again at every release; not listed one by one
FULL_SERIES = {"oecd_cli"}                                  # the source sends all months again: refresh them all
SCORE_FROM_HISTORY: dict = {}                               # indicators that the score judges on their history
SOURCE_SHORT: dict = {}                                     # short source names for the gauges
NOT_NEWS = ("nifty", "yield_spread", "oecd_cli")            # they move all the time, so they are left out of the news feed
MAIN_GAUGE = "CPI Retail Inflation"

# Limits of the risk rules (scripts/rules.py: risks_for). RISK_DOC below says the same in words.
RISK = {"hot": [("cpi", 4.5, "retail inflation"), ("wpi", 8, "wholesale inflation")], "very_hot": 6, "low": 2, "very_low": 0,
        "credit": (8, 12, 16, 20), "weak": 2, "very_weak": 4}
POLICY_RANGE = [3, 10]                                      # slider on the score page
SCORE_NAMES = {"gst": "GST collections growth"}


def waiting() -> list[str]:
    """What must still arrive before this country can be shown. India has everything."""
    return []


def refresh(state: dict, today: dt.date, light: bool, log: list) -> None:
    """Background numbers (scripts/extras.py). They never stop the update."""
    import extras
    readings = state["readings"]
    extras.refresh(readings.get("cpi"), today, light, log, (readings.get("bank_credit") or {}).get("source_url", ""))

# --------------------------------------------------------------------------- from scripts/rules.py
SANE_RANGE = {  # (min, max) of the main value
    "cpi": (-5, 20), "wpi": (-15, 30), "unemployment": (1, 15), "bank_credit": (-5, 40),
    "repo_rate": (2, 12), "core_industries": (-20, 30), "iip": (-25, 30), "rail_freight": (-30, 40),
    "gst": (-30, 60), "vehicles": (-50, 80), "gdp": (-25, 25), "nifty": (5_000, 100_000),
    "yield_spread": (-300, 600), "consumer_confidence": (50, 160), "industrial_outlook": (50, 160),
    "oecd_cli": (90, 110),
}
MAX_JUMP = {  # largest allowed change since the last accepted value (same unit as the value)
    "cpi": 3, "wpi": 6, "unemployment": 2, "bank_credit": 6, "repo_rate": 1.0, "core_industries": 15,
    "iip": 15, "rail_freight": 20, "gst": 30, "vehicles": 40, "gdp": 8, "yield_spread": 150,
    "consumer_confidence": 20, "industrial_outlook": 25, "oecd_cli": 2,
}
MAX_JUMP_RELATIVE = {"nifty": 0.15}  # 15% move


def signal_for(key: str, r: dict, latest: dict[str, dict], history: list[tuple[str, float]] | None = None) -> tuple[str | None, str]:
    """Return (signal or None, reason in plain English)."""
    v = r["value"]
    if key == "cpi":
        return bands(v, (2, 4.5), [(4.5, 6), (-INF, 2)]), "RBI target 4%, tolerance band 2% to 6%"
    if key == "wpi":
        return bands(v, (-1, 4), [(4, 8), (-INF, -1)]), "wholesale inflation above 8% feeds into retail prices"
    if key == "unemployment":
        prev = r.get("previous")
        rising = prev is not None and v - prev >= 0.3
        if v > 7 or (prev is not None and v - prev >= 0.8):
            return WARN, "high or sharply rising unemployment"
        return (WATCH, "unemployment rose 0.3 points or more") if rising or v > 5.5 else (GOOD, "low and not rising")
    if key == "bank_credit":
        return bands(v, (12, 16), [(16, 20), (8, 12)]), "healthy credit growth band 12% to 16%"
    if key == "repo_rate":
        cpi = latest.get("cpi", {}).get("value")
        if cpi is None:
            return NODATA, "needs CPI to judge the real policy rate"
        real = round(v - cpi, 2)
        if 0.5 <= real <= 2.5:
            return GOOD, f"real policy rate {real:+.2f} points (repo minus CPI) in the 0.5 to 2.5 band"
        if -1 <= real <= 4:
            return WATCH, f"real policy rate {real:+.2f} points (repo minus CPI) outside the 0.5 to 2.5 band"
        return WARN, f"real policy rate {real:+.2f} points (repo minus CPI) far from neutral"
    if key in ("core_industries", "iip"):
        return bands(v, (4, INF), [(0, 4)]), "growth of 4% or more is healthy; below zero is a contraction"
    if key == "rail_freight":
        return bands(v, (3, INF), [(0, 3)]), "freight growth of 3% or more signals active trade"
    if key == "gst":
        return bands(v, (8, INF), [(0, 8)]), "gross GST growth of 8% or more signals strong spending"
    if key == "vehicles":
        return bands(v, (5, INF), [(0, 5)]), "sales growth of 5% or more signals strong demand"
    if key == "gdp":
        return bands(v, (6.5, INF), [(5, 6.5)]), "real growth of 6.5% or more is India's recent trend pace"
    if key == "nifty":
        return three_months(r, history)
    if key == "yield_spread":
        return bands(v, (100, INF), [(0, 100)]), "a 10-year yield well above the repo rate signals normal growth expectations; below zero (inversion) is a warning"
    if key in ("consumer_confidence", "industrial_outlook"):
        return bands(v, (110, INF), [(100, 110)]), "index above 100 means more optimists than pessimists; 110 or more is clearly positive"
    if key == "oecd_cli":
        return leading_index(r)
    return None, "no rule"

# Plain-English version of signal_for(), shown on the methodology page. Keep it next to the code above
# and change both together.
RULES_DOC = {
    "cpi": "Good 2% to 4.5%. Watch closely 4.5% to 6%, or below 2%. Warning sign above 6% (RBI target 4%, tolerance band 2% to 6%).",
    "wpi": "Good -1% to 4%. Watch closely 4% to 8%, or below -1%. Warning sign above 8%.",
    "unemployment": "Good when 5.5% or lower and not rising by 0.3 points or more. Watch closely when above 5.5% or rising by 0.3 points or more. Warning sign above 7% or rising by 0.8 points or more.",
    "bank_credit": "Good 12% to 16%. Watch closely 8% to 12% or 16% to 20%. Warning sign below 8% or above 20%.",
    "repo_rate": "Judged on the real policy rate (repo rate minus CPI inflation). Good 0.5 to 2.5 points. Watch closely -1 to 0.5 or 2.5 to 4 points. Warning sign outside -1 to 4 points.",
    "core_industries": "Good at 4% growth or more. Watch closely 0% to 4%. Warning sign below 0%.",
    "iip": "Good at 4% growth or more. Watch closely 0% to 4%. Warning sign below 0%.",
    "rail_freight": "Good at 3% growth or more. Watch closely 0% to 3%. Warning sign below 0%.",
    "gst": "Judged on gross GST growth. Good at 8% or more. Watch closely 0% to 8%. Warning sign below 0%.",
    "vehicles": "Judged on sales growth. Good at 5% or more. Watch closely 0% to 5%. Warning sign below 0%.",
    "gdp": "Good at 6.5% real growth or more. Watch closely 5% to 6.5%. Warning sign below 5%.",
    "nifty": "Judged on the change over about 3 months. Good when down less than 5% (or up). Watch closely when down 5% to 10%. Warning sign when down more than 10%. Needs 3 months of history; until then it shows Insufficient data.",
    "yield_spread": "10-year government bond yield minus the repo rate. Good at 100 basis points or more. Watch closely 0 to 100. Warning sign below 0 (an inverted curve).",
    "consumer_confidence": "Good at 110 or more. Watch closely 100 to 110. Warning sign below 100 (more pessimists than optimists).",
    "industrial_outlook": "Good at 110 or more. Watch closely 100 to 110. Warning sign below 100.",
    "oecd_cli": "Good when above 100 and rising. Watch closely when above 100 but falling, or below 100 but rising. Warning sign when below 100 and falling.",
}
PHASE_DOC = ("The phase follows the OECD's rule on its composite leading indicator (CLI) for India: above 100 and rising means "
             "expansion; above 100 and falling means slowdown; below 100 and falling means contraction; below 100 and rising "
             "means recovery. An expansion is called late-stage only when there is an overheating risk: inflationary pressure or "
             "credit overheating. Weak prices or slow credit never count as overheating.")
RISK_DOC = [
    ("Inflationary pressure", "Moderate when retail inflation is above 4.5% or wholesale inflation is above 8%. High when retail inflation is above 6%."),
    ("Weak price growth", "Moderate when retail inflation is below 2%. High when it is below 0%."),
    ("Credit overheating", "Moderate when bank credit grows by more than 16%. High above 20%."),
    ("Credit slowdown", "Moderate when bank credit grows by less than 12%. High below 8%."),
    ("Weak demand", "Counts activity signals that are not Good (GDP, factory output, core industries, railway freight, GST, vehicles). Moderate at 2, high at 4 or when 2 are Warning signs."),
    ("Employment deterioration", "Moderate when the unemployment signal is Watch closely, high when it is a Warning sign."),
]
ACTIVITY = ["gdp", "iip", "core_industries", "rail_freight", "gst", "vehicles"]
EVIDENCE_KEYS = ACTIVITY + ["unemployment", "consumer_confidence", "industrial_outlook", "yield_spread", "nifty"]
TARGET = {"cpi": 4.0, "wpi": 2.0, "bank_credit": 14.0}   # closer to the middle of the healthy band is better
LOWER_IS_BETTER = {"unemployment"}
NO_DIRECTION = {"repo_rate", "yield_spread"}             # a change is news, but not good or bad by itself
SMALL_MOVE = {  # moves smaller than this are "little changed": they are inside normal month-to-month noise
    "cpi": 0.1, "wpi": 0.2, "unemployment": 0.1, "gdp": 0.2, "oecd_cli": 0.05,
    "consumer_confidence": 1.0, "industrial_outlook": 1.0, "nifty": 250.0,
}

# --------------------------------------------------------------------------- from scripts/update.py
# Days after the end of a reading's period before the card is marked stale and an alert is raised.
MAX_AGE_DAYS = {
    "cpi": 50, "wpi": 50, "unemployment": 50, "bank_credit": 35, "repo_rate": 10, "core_industries": 55,
    "iip": 75, "rail_freight": 40, "gst": 40, "vehicles": 50, "gdp": 160, "nifty": 10, "yield_spread": 10,
    "consumer_confidence": 100, "industrial_outlook": 130, "oecd_cli": 70,
}
EXTRA_LEVELS = {"vehicles": ("vehicles_units", "units"), "gst": ("gst_crore", "gross_crore")}
GAUGES = [  # the four "key health gauges": scale, healthy zone, reference line
    {"key": "gdp", "min": 3, "max": 10, "zone": [6.5, 7.0], "ref": 6.75, "refTitle": "Long-term trend 6.5% to 7.0%",
     "axis": ["3%", "Trend: 6.5% to 7.0%", "10%"]},
    {"key": "cpi", "min": 0, "max": 8, "zone": [2, 6], "ref": 6, "refTitle": "RBI upper limit 6.0%",
     "axis": ["0%", "RBI limit: 6.0%", "8%"]},
    {"key": "bank_credit", "min": 5, "max": 25, "zone": [12, 16], "ref": 16, "refTitle": "Upper healthy limit 16%",
     "axis": ["5%", "Healthy: 12% to 16%", "25%"]},
    {"key": "oecd_cli", "min": 98, "max": 103, "zone": [100, 103], "ref": 100, "refTitle": "Normal trend line 100.0",
     "axis": ["98.0", "Normal line: 100.0", "103.0"]},
]

# --------------------------------------------------------------------------- from scripts/score.py
SCORE_GROUPS = [
    ("growth", "Economic growth", {"gdp": 8, "iip": 5, "core_industries": 5, "rail_freight": 3, "industrial_outlook": 4, "oecd_cli": 5}),
    ("jobs", "Employment", {"unemployment": 15}),
    ("prices", "Inflation", {"cpi": 14, "wpi": 6}),
    ("markets", "Financial conditions", {"bank_credit": 5, "repo_rate": 3, "yield_spread": 4, "nifty": 3}),
    ("demand", "Consumer demand", {"gst": 8, "vehicles": 6, "consumer_confidence": 6}),
]
ANCHORS = {  # (value, points). Between two points the line is straight; outside the ends it is flat.
    "gdp": [(0, 0), (5, 40), (6.5, 70), (8.5, 100)],
    "iip": [(-6, 0), (0, 40), (4, 70), (10, 100)],
    "core_industries": [(-6, 0), (0, 40), (4, 70), (10, 100)],
    "rail_freight": [(-6, 0), (0, 40), (3, 70), (8, 100)],
    "industrial_outlook": [(80, 0), (100, 40), (110, 70), (130, 100)],
    "oecd_cli": [(97, 0), (99, 40), (100, 70), (102, 100)],
    "unemployment": [(4, 100), (5.5, 70), (7, 40), (10, 0)],
    "cpi": [(-3, 0), (0, 40), (2, 70), (3, 100), (4, 100), (4.5, 70), (6, 40), (10, 0)],
    "wpi": [(-8, 0), (-4, 40), (-1, 70), (1, 100), (2.5, 100), (4, 70), (8, 40), (16, 0)],
    "bank_credit": [(2, 0), (8, 40), (12, 70), (13, 100), (15, 100), (16, 70), (20, 40), (30, 0)],
    "repo_rate": [(-4, 0), (-1, 40), (0.5, 70), (1, 100), (2, 100), (2.5, 70), (4, 40), (7, 0)],   # real rate: repo minus CPI
    "yield_spread": [(-100, 0), (0, 40), (100, 70), (200, 100)],
    "nifty": [(-25, 0), (-10, 40), (-5, 70), (5, 100)],                                              # % change over 3 months
    "gst": [(-10, 0), (0, 40), (8, 70), (15, 100)],
    "vehicles": [(-15, 0), (0, 40), (5, 70), (15, 100)],
    "consumer_confidence": [(80, 0), (100, 40), (110, 70), (125, 100)],
}
SCORE_NOTE = {"repo_rate": "repo rate minus retail inflation, in points", "nifty": "% change over about 3 months"}
BACKTEST_SERIES = ["gdp", "iip", "oecd_cli", "cpi", "wpi"]  # the ones with official history back to 2006
STRESS = [
    ("Global financial crisis", "2008-10", "2009-06", True),
    ("Demonetisation", "2016-11", "2017-06", False),
    ("COVID-19 lockdown", "2020-04", "2020-09", True),
    ("Inflation surge of 2022", "2022-04", "2022-09", True),
]

# --------------------------------------------------------------------------- from scripts/series.py
# key: (short name, unit, digits, frequency, reference line or None)
SERIES = {
    "gdp": ("GDP growth", "%", 1, "quarterly", None),
    "cpi": ("Retail inflation (CPI)", "%", 2, "monthly", (4, "RBI target 4%")),
    "wpi": ("Wholesale inflation (WPI)", "%", 2, "monthly", None),
    "food_inflation": ("Food inflation", "%", 2, "monthly", None),
    "rural_inflation": ("Rural inflation", "%", 2, "monthly", None),
    "iip": ("Factory output growth (IIP)", "%", 1, "monthly", None),
    "gst": ("GST collections growth", "%", 1, "monthly", None),
    "vehicles": ("Car sales growth", "%", 1, "monthly", None),
    "unemployment": ("Unemployment rate", "%", 1, "monthly", None),
    "oecd_cli": ("OECD leading index", "", 2, "monthly", (100, "Long-term trend 100")),
    "consumer_confidence": ("Consumer confidence (RBI)", "", 1, "two-monthly", (100, "Neutral 100")),
    "industrial_outlook": ("Business expectations (RBI)", "", 1, "quarterly", (100, "Neutral 100")),
    "repo_rate": ("RBI repo rate", "%", 2, "monthly", None),
    "bond_10y": ("10-year bond yield", "%", 2, "monthly", None),
    "usd_inr": ("Rupees per US dollar", "Rs", 2, "monthly", None),
    "fx_reserves": ("Foreign exchange reserves", "US$ bn", 1, "weekly", None),
    "exports": ("Goods exports growth", "%", 1, "monthly", None),
    "share_index": ("Share price index (2015 = 100)", "", 1, "monthly", None),
    "bank_credit": ("Bank credit growth", "%", 2, "fortnightly", None),
    "core_industries": ("Core industries growth", "%", 1, "monthly", None),
    "rail_freight": ("Railway freight growth", "%", 2, "monthly", None),
}
# Shown on the site, but not offered as files: the owners sell or restrict this data.
NOT_OFFERED = {"nifty": "Nifty 50 levels belong to NSE Indices", "vehicles": "sales figures belong to SIAM", "vehicles_units": "sales figures belong to SIAM"}

# --------------------------------------------------------------------------- from scripts/insights.py
DAILY_KEYS = {"repo_rate", "yield_spread", "nifty"}
SHOW = {
    "gst": lambda v: f"{v:+.1f}%", "vehicles": lambda v: f"{v:+.1f}%", "nifty": lambda v: f"{v:,.0f}",
    "yield_spread": lambda v: f"{v:+.0f} bps", "repo_rate": lambda v: f"{v:.2f}%", "oecd_cli": lambda v: f"{v:.2f}",
    "consumer_confidence": lambda v: f"{v:.1f}", "industrial_outlook": lambda v: f"{v:.1f}", "unemployment": lambda v: f"{v:.1f}%",
    "cpi": lambda v: f"{v:.2f}%", "wpi": lambda v: f"{v:.2f}%", "bank_credit": lambda v: f"{v:.2f}%", "gdp": lambda v: f"{v:.1f}%",
}
CHANGE_UNIT = {"nifty": "points", "yield_spread": "bps", "oecd_cli": "points", "consumer_confidence": "points", "industrial_outlook": "points"}

# --------------------------------------------------------------------------- from scripts/pages.py
NAV = [("", "Dashboard"), ("indicators/", "Indicators"), ("compare/", "Compare"), ("time-machine/", "Time machine"), ("score/", "Health score"),
       ("affects-me/", "How it affects me"), ("world/", "Globe"), ("states/", "States"), ("data/", "Data")]
DAILY_CHARTS = {"nifty": ("Nifty 50", "", 0, "daily", None), "yield_spread": ("10-year bond yield minus repo rate", "bps", 0, "daily", (0, "Zero: a warning below"))}

# --------------------------------------------------------------------------- from scripts/pages_tools.py
EVENTS = [  # head: the headline in the time machine; every number next to it comes from the saved data
    {"name": "2008 crisis", "month": "2008-12", "head": "The world crisis reaches India", "title": "Global financial crisis, 2008",
     "text": "Lehman Brothers, a large US bank, failed on 15 September 2008. World trade and lending fell sharply in the months after."},
    {"name": "2016 demonetisation", "month": "2016-11", "head": "Old notes stop, and the numbers hardly move", "title": "Demonetisation, 2016",
     "text": "On 8 November 2016 the government announced that Rs. 500 and Rs. 1,000 notes would stop being legal tender at midnight. Cash was short for weeks. Official numbers show little of this, because they catch small cash businesses late or not at all."},
    {"name": "2017 GST", "month": "2017-07", "head": "One tax replaces many", "title": "GST starts, 2017",
     "text": "On 1 July 2017 the Goods and Services Tax replaced many central and state taxes. Many firms sold off stock before the change, so the monthly numbers around it jump."},
    {"name": "2020 lockdown", "month": "2020-04", "head": "The lockdown stops the machines", "title": "COVID-19 lockdown, 2020",
     "text": "A nationwide lockdown started on 25 March 2020. Most factories and shops were closed in April. MoSPI could not visit shops, so it estimated part of the April and May price numbers."},
    {"name": "2022 inflation surge", "month": "2022-04", "head": "Oil and food prices surge", "title": "Inflation surge, 2022",
     "text": "Oil and food prices rose after Russia invaded Ukraine in February 2022. Retail inflation reached 7.79% in April 2022, the highest in about eight years. RBI raised the repo rate in May 2022."},
]
CALCULATORS = "affects_me.html.j2"
PERSONAS = [("salaried", "I earn a salary"), ("loan", "I have a home loan"), ("student", "I am a student or parent"),
            ("business", "I run a small business"), ("retiree", "I am retired"), ("investor", "I save or invest")]
EXAMPLE_SPEND = {  # starting amounts in the basket calculator; examples, not averages
    "Food and beverages": 12000, "Paan, tobacco and intoxicants": 0, "Clothing and footwear": 2000,
    "Housing, water, electricity, gas and other fuels": 9000, "Furnishings, household equipment and routine household maintenance": 1500,
    "Health": 1500, "Transport": 4000, "Information and communication": 1200, "Recreation, sport and culture": 800,
    "Education services": 4000, "Restaurants and accommodation services": 3000,
    "Personal care, social protection and miscellaneous goods and services": 1500,
}
HOME_CHART = ["cpi", "gdp", "iip", "oecd_cli"]


def lead(readings: dict) -> str:
    """The sentence under the headline: how fast the economy grows, and where prices stand against RBI's 2% to 6% band."""
    g, c = readings["gdp"]["value"], readings["cpi"]["value"]
    word = {GOOD: "strong", WATCH: "moderate", WARN: "weak"}[signal_for("gdp", readings["gdp"], readings)[0]]
    growth = f"The economy is {abs(g):.1f}% smaller than a year ago." if g < 0 else f"Growth is {word} at {g:.1f}%."
    gap = round(c - 6, 2) if c > 6 else round(2 - c, 2) if c < 2 else 0
    prices = f"Prices stand {gap:.2f} points {'above' if c > 6 else 'below'} RBI's band." if gap else f"Prices rise {c:.2f}% a year, inside RBI's band of 2% to 6%."
    return f"{growth} {prices}"

SLIDERS = {"gdp", "cpi", "wpi", "unemployment", "iip", "bank_credit", "gst", "repo_rate"}
PLACES = {"key": "cpi", "digits": 2, "bins": [4, 5, 6, 7], "range": [2.5, 9],  # what the map shows
          "text": {"country": "India", "place": "state", "measure": "Retail inflation", "nation": "India's", "hint": "Drag to keep only fast price rises", "example": "Shopping of Rs. 5,000 a year ago costs Rs. {} now.", "amount": 5000},
          "page": {
              'title': 'Inflation by state',
              'description': 'A 3D map of retail inflation in every Indian state and union territory, from MoSPI, with the full list.',
              'heading': 'Inflation by state, to scale',
              'lead': 'Each state stands as high as its inflation.',
              'floor': 'Keep only states with at least this inflation',
              'all': 'All states, highest first',
              'line': 'Each line on the side of a state is one point of inflation.',
              'source': 'rural and urban together. Source: MoSPI, consumer price index, base 2024.',
              'map': 'Small territories are round blocks, and so is Ladakh, because the map is older than 2019. They also have small samples, so their rate can jump from month to month. Map: <a href="https://mapsvg.com/maps/india" rel="nofollow">MapSVG</a>, CC BY 4.0, simplified.',
              'span': 'retail inflation ran',
              'column': 'State or union territory',
              'value': 'Inflation',
              'against': 'Against India, points',
              'why': 'Only inflation is shown by state: MoSPI publishes it every month for all of them. State GDP comes once a year and later.',
          }}
STATES = {  # MoSPI name: (code on the map, plain name)
    "Jammu And Kashmir": ("JK", "Jammu and Kashmir"), "Ladakh": ("LA", "Ladakh"), "Punjab": ("PB", "Punjab"), "Chandigarh": ("CH", "Chandigarh"),
    "Himachal Pradesh": ("HP", "Himachal Pradesh"), "Uttarakhand": ("UK", "Uttarakhand"), "Rajasthan": ("RJ", "Rajasthan"),
    "Haryana": ("HR", "Haryana"), "NCT of Delhi": ("DL", "Delhi"), "Uttar Pradesh": ("UP", "Uttar Pradesh"), "Bihar": ("BR", "Bihar"),
    "Sikkim": ("SK", "Sikkim"), "Assam": ("AS", "Assam"), "Arunachal Pradesh": ("AR", "Arunachal Pradesh"), "Gujarat": ("GJ", "Gujarat"),
    "Madhya Pradesh": ("MP", "Madhya Pradesh"), "Chhattisgarh": ("CG", "Chhattisgarh"), "Jharkhand": ("JH", "Jharkhand"),
    "West Bengal": ("WB", "West Bengal"), "Meghalaya": ("ML", "Meghalaya"), "Nagaland": ("NL", "Nagaland"),
    "The Dadra And Nagar Haveli And Daman And Diu": ("DD", "Dadra and Nagar Haveli and Daman and Diu"), "Maharashtra": ("MH", "Maharashtra"),
    "Telangana": ("TG", "Telangana"), "Odisha": ("OD", "Odisha"), "Tripura": ("TR", "Tripura"), "Manipur": ("MN", "Manipur"), "Goa": ("GA", "Goa"),
    "Karnataka": ("KA", "Karnataka"), "Andhra Pradesh": ("AP", "Andhra Pradesh"), "Mizoram": ("MZ", "Mizoram"),
    "Lakshadweep": ("LD", "Lakshadweep"), "Kerala": ("KL", "Kerala"), "Tamil Nadu": ("TN", "Tamil Nadu"), "Puducherry": ("PY", "Puducherry"),
    "Andaman And Nicobar Islands": ("AN", "Andaman and Nicobar Islands"),
}

# --------------------------------------------------------------------------- from scripts/extras.py
# key: (name, unit, how to show it, sane range, source, plain meaning)
CONTEXT = {
    "food_inflation": ("Food inflation", "%", "{:.2f}% YoY", (-10, 30), "MoSPI", "How fast food prices are rising. Food is the largest part of most household budgets."),
    "rural_inflation": ("Rural inflation", "%", "{:.2f}% YoY", (-5, 20), "MoSPI", "Retail inflation in villages. When it is above the national rate, rural budgets are squeezed more."),
    "usd_inr": ("Rupees per US dollar", "Rs", "Rs. {:.2f}", (40, 200), "RBI reference rate", "A higher number means a weaker rupee: imports such as fuel cost more."),
    "fx_reserves": ("Foreign exchange reserves", "US$ bn", "US$ {:.1f} bn", (200, 1500), "RBI weekly supplement", "Dollars, gold and other assets RBI holds. More reserves mean more protection in a crisis."),
    "bond_10y": ("10-year government bond yield", "%", "{:.2f}%", (3, 15), "OECD (monthly average)", "The rate the government pays to borrow for 10 years. It guides home loan and company loan rates."),
    "exports": ("Goods exports", "%", "{:+.1f}% YoY", (-90, 300), "OECD (in US dollars)", "Growth of goods sold to other countries. Strong exports support factory jobs."),
}


def facts(readings: dict, site: dict) -> dict:
    """Numbers for the calculators."""
    import extras
    b = extras.load().get("breakdown")
    if not b:
        raise ValueError("data/extras.json has no inflation categories; run scripts/update.py once")
    unknown = set(b["divisions"]) - set(EXAMPLE_SPEND)
    if unknown:
        raise ValueError(f"new inflation categories without an example amount: {sorted(unknown)}")
    repo = next(r for r in site["monthly"]["rows"] if r["key"] == "repo_rate")
    try:
        change = round(float(repo["latest"].rstrip("%")) - float(repo["previous"].rstrip("%")), 2)
    except ValueError:
        change = 0
    return {
        "cpi": readings["cpi"]["value"], "cpi_when": readings["cpi"]["period_label"],
        "wpi": readings["wpi"]["value"], "wpi_when": readings["wpi"]["period_label"],
        "repo": f"{readings['repo_rate']['value']:.2f}", "repo_when": readings["repo_rate"]["period_label"], "repo_change": change or 0.25,
        "unemployment": readings["unemployment"]["value"], "unemployment_when": readings["unemployment"]["period_label"],
        "education": b["divisions"]["Education services"], "categories_when": b["period"],
        "categories": [{"name": k, "rate": v, "example": EXAMPLE_SPEND[k]} for k, v in b["divisions"].items()],
    }

# --------------------------------------------------------------------------- texts
JS = {"money": {"sign": "Rs. ", "locale": "en-IN", "name": "rupees", "pay": "month", "emi": "Your monthly payment (EMI)", "twice": False}, "strip": [[-10, 16, 0], [0, 17, 4], [-30, 32, 0], [-65, 85, 0]], "heat": [2, 4, 6, 8], "first": 2005, "cpi": "Retail inflation", "cpiDigits": 2, "output": "iip", "example": "Everyday Indian example", "band": {"lo": 2, "hi": 6, "label": "RBI's band, 2% to 6%"}}  # facts for the page scripts
T = {  # words and sentences on the pages
    'prices_lead': '',
    'prices_note': '',
    'prices_text': '',
    'prices_missing': [],
    'prices_sources': '',
    "cross_check": "Where a source states its own growth rate, the program computes the rate itself and the two must match.",
    "started": "November 2026",
    "score_series": "Only five series have official history that long: GDP, factory output, retail and wholesale inflation, and the OECD index.", "score_unseen": "Not visible. These five series did not fall, although many cash businesses were hit",
    "world_title": "India and the world", "world_lead": "India next to six large or similar economies.", "world_text": "India next to China, Indonesia, Vietnam, Brazil, the United States and Canada: growth, inflation and more, with the period of every number.",
    "world_notes": [
        "India's numbers here can differ from the rest of this site. To compare countries fairly, this page uses one international source per row (only the RBI rate comes from RBI, because it is newer). OECD removes seasonal effects from quarterly GDP; MoSPI's headline figure does not.",
        "Unemployment uses the International Labour Organization's model, so it differs from India's own survey."],
    'main_gauge': 'CPI Retail Inflation',
    'band': 'RBI’s band',
    'cpi_name': 'Retail inflation',
    'first_year': '2005',
    'search_hint': 'For example GST or jobs',
    'cycle_title': 'Where India sits in the cycle',
    'everyday_life': 'Everyday life in India',
    'not_evidence': 'Prices, bank credit and the repo rate',
    'better_example': 'for example, inflation is better when it moves closer to 4%.',
    'daily_note': 'Repo rate, bond gap and Nifty are compared with about a month earlier.',
    'calendar_note': 'Dates come from MoSPI’s official calendar and RBI; a public holiday can move one by a day.',
    'calendar_facts': [('1st to 10th', 'GST collections (1st), railway freight and OECD’s leading index (first ten days). RBI’s rate decision comes every two months.'),
     ('12th to 15th', 'Retail inflation (12th), wholesale inflation (14th), car sales (about the 14th) and unemployment (15th). A weekend date moves to Monday.'),
     ('20th to month end', 'Core industries (about the 20th) and factory output (28th). Quarterly GDP comes at the end of February, May, August and November.')],
    'sources': [('Reserve Bank of India', 'https://www.rbi.org.in', 'repo rate, bond yields, bank credit, surveys, reserves'),
     ('MoSPI e-Sankhyiki', 'https://esankhyiki.mospi.gov.in', 'GDP, retail inflation, factory output, jobs'),
     ('DPIIT, Office of the Economic Adviser', 'https://eaindustry.nic.in', 'wholesale inflation and core industries'),
     ('OECD Data Explorer', 'https://data-explorer.oecd.org', 'India’s leading index'),
     ('GST portal', 'https://www.gst.gov.in', 'monthly GST collections'),
     ('Press Information Bureau', 'https://www.pib.gov.in', 'core industries, railway freight'),
     ('SIAM', 'https://www.siam.in', 'monthly passenger vehicle sales')],
    'guide_intro': 'Think of India’s economy as a car on a highway.',
    'guide_present': 'Factory output, GST collections, car sales and GDP show how fast the economy moves right now.',
    'guide_future': 'Share prices, bond yields, surveys of households and companies, and the OECD leading index show where the road turns next.',
    'share_head': '🇮🇳 *India Economic Health Monitor*',
    'calendar_id': 'India Economic Health Monitor',
    'feed_language': 'en-in',
    'home_title': "India's economy today: {phase}",
    'phase_today': ': India today',
    'method_sources': ('MoSPI (CPI, WPI, factory output, unemployment, GDP), the Reserve Bank of India (repo rate, bond yields, Nifty 50 as republished by RBI, bank credit, consumer and business surveys), OECD (leading '
     'indicator), PIB (core industries, railway freight), GSTN (GST revenue) and SIAM (vehicle sales).'),
    'economy': "India's economy",
    'economy_in': "India's economy in",
    'nodata_example': 'For example, the Nifty 50 rule needs about three months of saved values.',
    'left_out': 'Inflation, bank credit and the repo rate',
    'notices': [],
    'strip_sources': 'MoSPI, OECD',
    'old_prices': ' Retail inflation before 2014 comes from OECD and uses a different price basket.',
    'compare_notes': ['Retail inflation before 2014 comes from OECD and uses a different price basket. Do not compare it closely with later years.', 'Factory output, GST and car sales swing strongly in 2020 and 2021 because of the lockdown.'],
    'compare_start': ['gdp', 'cpi', 'iip'],
    'source_example': 'MoSPI or OECD',
    'not_offered': 'Nifty 50 levels belong to NSE Indices and car sales belong to SIAM. The site shows them with credit, but does not hand them out as files.',
    'in_name': 'India',
    'the_16': "India's 16 key economic indicators",
    'cycle': "India's business cycle",
    'compare_text': "Put up to four of India's economic indicators on one time line, back to 2005: GDP, inflation, factory output, the rupee and more.",
    'machine_text': "Pick any month since 2005 and compare India's economy with today: the 2008 crisis, demonetisation, GST, the lockdown and the 2022 inflation surge.",
    'affects_text': 'Work out your real raise, your home loan payment after a repo rate change, your own inflation rate and more. Runs on your device.',
    'main_indicators': "India's main economic indicators",
}
