"""The United States: everything the programs need to know about this country. See countries/__init__.py and northam.py."""
from __future__ import annotations

import datetime as dt

from fetchers import northam as sources
from fetchers.bls import NOTICE as BLS_NOTICE
from fetchers.nyfed import RATE_PAGE, SURVEY_NOTICE, SURVEY_PAGE
from fetchers.treasury import PAGE as TREASURY_PAGE

from .northam import *  # noqa: F401,F403
from .northam import anchors, growth_words, make_rules_doc, make_signal, series

CODE, SLUG, NAME = "USA", "us", "United States"
SITE = {"site_name": "United States Economic Health Monitor",
        "description": "A plain-English dashboard of the US business cycle: 16 official indicators, updated automatically from BLS, the Federal Reserve Bank of New York, the Treasury, OECD and BIS, with clear Good, Watch and Warning signals."}

# --------------------------------------------------------------------------- sources
OECD_PAGE, BIS_PAGE = "https://data-explorer.oecd.org/", "https://data.bis.org/topics/TOTAL_CREDIT"
LOOK = {  # indicator: (unit, how the card shows it, source, page)
    "cpi": ("%", "{:.1f}% YoY", "BLS, consumer price index", "https://www.bls.gov/cpi/"), "core_cpi": ("%", "{:.1f}% YoY", "BLS, consumer price index", "https://www.bls.gov/cpi/"),
    "ppi": ("%", "{:.1f}% YoY", "BLS, producer price index", "https://www.bls.gov/ppi/"), "unemployment": ("%", "{:.1f}%", "BLS, household survey", "https://www.bls.gov/cps/"),
    "jobs": ("%", "{:+.1f}% YoY", "BLS, payroll survey", "https://www.bls.gov/ces/"), "bank_credit": ("%", "{:.1f}% YoY", "Bank for International Settlements", BIS_PAGE),
    "policy_rate": ("%", "", "Federal Reserve Bank of New York", RATE_PAGE), "factory_output": ("%", "{:+.1f}% YoY", "OECD, from the Federal Reserve", OECD_PAGE),
    "retail_sales": ("%", "{:+.1f}% YoY", "OECD, from the US Census Bureau", OECD_PAGE), "exports": ("%", "{:+.1f}% YoY", "OECD, from the US Census Bureau", OECD_PAGE),
    "gdp": ("%", "{:.1f}% YoY", "OECD, from the Bureau of Economic Analysis", OECD_PAGE), "home_building": ("%", "{:+.1f}% YoY", "OECD, from the US Census Bureau", OECD_PAGE),
    "share_prices": ("index", "{:.1f}", "OECD, monthly average (2015 = 100)", OECD_PAGE), "yield_spread": ("bps", "{:+.0f} bps", "US Treasury, par yields", TREASURY_PAGE),
    "household_outlook": ("index", "{:.1f}", "New York Fed, Survey of Consumer Expectations", SURVEY_PAGE),
}
SOURCE_SHORT = {"Bank for International Settlements": "BIS", "OECD, from the Bureau of Economic Analysis": "OECD"}
GROUPS = sources.groups("USA", LOOK, {"nyfed_survey": 36, "bis_bank_credit": 225})
GROUP_INDICATORS = sources.group_indicators("USA")
MAX_AGE_DAYS = {"cpi": 55, "core_cpi": 55, "ppi": 58, "unemployment": 50, "jobs": 50, "bank_credit": 290, "policy_rate": 10, "factory_output": 75, "retail_sales": 115,
                "exports": 105, "gdp": 175, "home_building": 95, "share_prices": 50, "yield_spread": 10, "household_outlook": 55, "oecd_cli": 70}
DAILY_KEYS = {"policy_rate", "yield_spread"}
SMALL_MOVE = {"cpi": 0.1, "core_cpi": 0.1, "ppi": 0.3, "unemployment": 0.1, "gdp": 0.2, "jobs": 0.1, "oecd_cli": 0.05, "household_outlook": 1.5, "share_prices": 3.0, "home_building": 2.0}


def waiting() -> list[str]:
    """What must still arrive before this country can be shown."""
    import extras_northam
    return extras_northam.waiting()


def refresh(state: dict, today: dt.date, light: bool, log: list) -> None:
    """Background numbers. They never stop the update."""
    import extras_northam
    extras_northam.refresh("USA", today, light, log)


# --------------------------------------------------------------------------- limits
SURVEY = (105, 90)
signal_for = make_signal(2, *SURVEY, "the Fed aims for 2% a year; 1% to 3% is this site's healthy range", "100 means as many households expect to be better off as worse off; the average since 2013 is about 112", "")
RULES_DOC = make_rules_doc(2, *SURVEY, "the Fed aims for 2%, measured with a slightly different index")
PHASE_DOC = ("The phase follows the OECD's rule on its composite leading indicator (CLI) for the United States: above 100 and rising means expansion; above 100 and falling means "
             "slowdown; below 100 and falling means contraction; below 100 and rising means recovery. An expansion is called late-stage only when there is an overheating risk: "
             "inflationary pressure or credit overheating. Weak prices or slow credit never count as overheating.")
GAUGES = [
    {"key": "gdp", "min": -2, "max": 6, "zone": [2, 3], "ref": 2, "refTitle": "Normal pace 2% to 3%", "axis": ["-2%", "Normal: 2% to 3%", "6%"]},
    {"key": "cpi", "min": 0, "max": 8, "zone": [1, 3], "ref": 3, "refTitle": "Healthy range 1% to 3%; the Fed aims for 2%", "axis": ["0%", "Healthy: 1% to 3%", "8%"]},
    {"key": "bank_credit", "min": -4, "max": 16, "zone": [3, 8], "ref": 8, "refTitle": "Upper healthy limit 8%", "axis": ["-4%", "Healthy: 3% to 8%", "16%"]},
    {"key": "oecd_cli", "min": 98, "max": 103, "zone": [100, 103], "ref": 100, "refTitle": "Normal trend line 100.0", "axis": ["98.0", "Normal line: 100.0", "103.0"]},
]
SERIES = series("Fed policy rate (middle of the range)", ("Household outlook (New York Fed)", "", 1, "monthly", (100, "Neutral 100")), "The Fed aims for 2%")
SHOW = SHOW | {"household_outlook": lambda v: f"{v:.1f}"}  # noqa: F405
CONTEXT = {
    "real_10y": ("10-year yield after inflation", "%", "{:.2f}%", (-3, 8), "US Treasury, real par yields", "What the government pays for 10 years on top of inflation. When it rises, every long loan gets dearer."),
    "breakeven_10y": ("Inflation that bond buyers expect", "%", "{:.2f}%", (-1, 7), "Computed from US Treasury yields", "The 10-year yield minus the real 10-year yield: average yearly inflation that makes both bonds equal."),
    "inflation_expected": ("Inflation that households expect", "%", "{:.1f}%", (-1, 15), "New York Fed, Survey of Consumer Expectations", "The middle answer for the next 12 months. When households expect high inflation, they ask for higher wages."),
    "dollar": ("Dollar against other currencies", "", "{:.1f}", (50, 200), "OECD, real effective rate (2015 = 100)", "Above 100, the dollar buys more abroad than in 2015. Imports are cheaper, and exports are harder to sell."),
    "stress": ("Financial stress index", "", "{:+.2f}", (-10, 35), "US Treasury, Office of Financial Research", "Zero is normal. Above zero, markets are more nervous than on average; the 2008 crisis reached about 30."),
}

# --------------------------------------------------------------------------- health score
ANCHORS = anchors(2, [(70, 0), (90, 40), (105, 70), (125, 100)])
STRESS = [  # the official recessions (National Bureau of Economic Research): the months after the peak, up to the trough
    ("Recession of 1990 to 1991", "1990-08", "1991-03", True), ("Recession of 2001", "2001-04", "2001-11", True), ("Great Recession", "2008-01", "2009-06", True),
    ("COVID-19 recession", "2020-03", "2020-04", True), ("Inflation surge of 2022", "2022-04", "2022-09", True),
]

# --------------------------------------------------------------------------- tools
EVENTS = [
    {"name": "1990 recession", "month": "1990-10", "head": "Oil doubles and the boom ends", "title": "Recession, 1990 to 1991",
     "text": "Iraq invaded Kuwait on 2 August 1990 and the oil price about doubled in weeks. The official recession ran from July 1990 to March 1991."},
    {"name": "2001 dot-com", "month": "2001-10", "head": "The internet boom is over", "title": "Dot-com crash and 11 September, 2001",
     "text": "Share prices of internet firms had fallen for more than a year. The attacks of 11 September then stopped travel. The official recession ran from March to November 2001."},
    {"name": "2008 crisis", "month": "2008-12", "head": "The banking crisis hits every family", "title": "Global financial crisis, 2008",
     "text": "Lehman Brothers failed on 15 September 2008. The Fed cut its rate almost to zero in December. The official recession ran from December 2007 to June 2009, the longest since the 1930s."},
    {"name": "2020 lockdown", "month": "2020-04", "head": "The economy stops in one month", "title": "COVID-19, 2020",
     "text": "Most states told people to stay at home in the second half of March 2020. Unemployment jumped to 14.8% in April, the highest since this count began in 1948."},
    {"name": "2022 inflation", "month": "2022-06", "head": "Prices rise faster than in 40 years", "title": "Inflation surge, 2022",
     "text": "Consumer prices rose 9.1% in the year to June 2022, the most since 1981. The Fed raised its rate from almost zero in March to more than 4% in December."},
    {"name": "2025 shutdown", "month": "2025-10", "head": "The month nobody measured", "title": "Government shutdown, 2025",
     "text": "The federal government was closed from 1 October to 12 November 2025. BLS could not collect consumer prices or ask households about work, so some numbers for October 2025 do not exist. This site leaves them empty."},
]
PLACES = {"key": "unemployment", "digits": 1, "bins": [3, 4, 5, 6], "range": [1.5, 8],  # what the map shows
          "text": {"country": "the United States", "place": "state", "measure": "Unemployment", "nation": "the US rate of", "hint": "Drag to keep only high rates", "example": "", "amount": 0},
          "page": {
              'title': 'Unemployment by state',
              'description': 'A 3D map of the unemployment rate in every US state, from BLS, with the full list.',
              'heading': 'Unemployment by state, to scale',
              'lead': 'Each state stands as high as its unemployment rate.',
              'floor': 'Keep only states with at least this rate',
              'all': 'All states, highest first',
              'line': 'Each line on the side of a state is one point of unemployment.',
              'source': 'seasonal effects removed. Source: Bureau of Labor Statistics, local area statistics.',
              'map': 'Rhode Island, Delaware and Washington, D.C. are round blocks, because their real shapes would be too small to select. Alaska and Hawaii stand at the lower left, not at their real place or size. State shapes: US Census Bureau, simplified.',
              'span': 'the unemployment rate ran',
              'column': 'State',
              'value': 'Unemployment',
              'against': 'Against the US, points',
              'why': 'Why not inflation? No agency measures consumer prices for each US state. BLS publishes them for four regions, nine divisions and some large cities only.',
          }}
STATES = {  # number of the state in federal statistics: (code on the map, name)
    "01": ("AL", "Alabama"), "02": ("AK", "Alaska"), "04": ("AZ", "Arizona"), "05": ("AR", "Arkansas"), "06": ("CA", "California"), "08": ("CO", "Colorado"), "09": ("CT", "Connecticut"),
    "10": ("DE", "Delaware"), "11": ("DC", "District of Columbia"), "12": ("FL", "Florida"), "13": ("GA", "Georgia"), "15": ("HI", "Hawaii"), "16": ("ID", "Idaho"), "17": ("IL", "Illinois"),
    "18": ("IN", "Indiana"), "19": ("IA", "Iowa"), "20": ("KS", "Kansas"), "21": ("KY", "Kentucky"), "22": ("LA", "Louisiana"), "23": ("ME", "Maine"), "24": ("MD", "Maryland"),
    "25": ("MA", "Massachusetts"), "26": ("MI", "Michigan"), "27": ("MN", "Minnesota"), "28": ("MS", "Mississippi"), "29": ("MO", "Missouri"), "30": ("MT", "Montana"), "31": ("NE", "Nebraska"),
    "32": ("NV", "Nevada"), "33": ("NH", "New Hampshire"), "34": ("NJ", "New Jersey"), "35": ("NM", "New Mexico"), "36": ("NY", "New York"), "37": ("NC", "North Carolina"), "38": ("ND", "North Dakota"),
    "39": ("OH", "Ohio"), "40": ("OK", "Oklahoma"), "41": ("OR", "Oregon"), "42": ("PA", "Pennsylvania"), "44": ("RI", "Rhode Island"), "45": ("SC", "South Carolina"), "46": ("SD", "South Dakota"),
    "47": ("TN", "Tennessee"), "48": ("TX", "Texas"), "49": ("UT", "Utah"), "50": ("VT", "Vermont"), "51": ("VA", "Virginia"), "53": ("WA", "Washington"), "54": ("WV", "West Virginia"),
    "55": ("WI", "Wisconsin"), "56": ("WY", "Wyoming"),
}
CALCULATORS = "affects_me_northam.html.j2"
EXAMPLE_SPEND = {  # the eight groups of the US consumer price index; starting amounts are examples, not averages
    "Food and beverages": 900, "Housing": 2200, "Apparel": 130, "Transportation": 800, "Medical care": 450, "Recreation": 250, "Education and communication": 350, "Other goods and services": 120,
}


def lead(readings: dict) -> str:
    c = readings["cpi"]["value"]
    if c > 3:
        prices = f"Prices rise {c:.1f}% a year, {c - 2:.1f} points above the Fed's goal of 2%."
    elif c < 1:
        prices = f"Prices rise only {c:.1f}% a year; the Fed aims for 2%." if c >= 0 else f"Prices fall {abs(c):.1f}% a year; the Fed aims for a rise of 2%."
    else:
        prices = f"Prices rise {c:.1f}% a year, close to the Fed's goal of 2%."
    return f"{growth_words(readings, signal_for)} {prices}"


def facts(readings: dict, site: dict) -> dict:
    import extras_northam
    return extras_northam.facts(readings, EXAMPLE_SPEND)


# --------------------------------------------------------------------------- texts
JS = {"money": {"sign": "$", "locale": "en-US", "name": "dollars", "pay": "year", "emi": "Your monthly payment", "twice": False}, "strip": [[-9, 14, 0], [-3, 11, 2], [-22, 24, 0], [-40, 65, 0]], "heat": [1, 3, 4, 6], "first": 1985, "cpi": "Consumer inflation", "cpiDigits": 1, "output": "factory_output", "example": "Everyday example", "band": {"lo": 1, "hi": 3, "label": "Healthy range, 1% to 3%"}}  # facts for the page scripts
T = {
    'prices_lead': 'The detailed inflation table, and what the US government pays to borrow: every maturity, after inflation, and what bond buyers expect.',
    'prices_note': 'Changes on the month have the usual seasonal ups and downs removed. Changes on the year compare with the same month a year earlier. Below zero means that prices fell.',
    'prices_text': 'US consumer and producer prices in detail, and Treasury yields from 1 month to 30 years with real yields, breakevens and slopes, updated every trading day.',
    'prices_missing': ['Forecasts (“consensus”) belong to private data firms. The table shows the month before and the 12-month average instead.', 'Extra yields of company bonds (“credit spreads”) belong to ICE, which does not allow copies. The financial stress index of the US Treasury’s research office is on the home page: it includes them.', 'Prices of funds, shares, metals, oil and grain futures belong to the exchanges. The Bank of Canada’s price index of raw materials is on the Canada page.'],
    'prices_sources': 'Sources: Bureau of Labor Statistics (prices), US Treasury (daily par yields and real par yields). Slopes, breakevens and “years 6 to 10” are this site’s own sums.',
    "cross_check": "Inflation and unemployment from BLS are compared with the same months at OECD: if they differ by more than 0.15 points, the new number is refused.",
    "started": "December 2026",
    "score_series": "Only seven series have official history that long: GDP, factory output, exports, inflation, jobs, unemployment and the OECD index.", "score_unseen": "Not visible in these series",
    "world_title": "The US and the world", "world_lead": "The United States next to six other economies.", "world_text": "The United States next to Canada, China, India, Indonesia, Vietnam and Brazil: growth, inflation and more, with the period of every number.",
    "world_notes": [
        "To compare countries fairly, this page uses one international source per row, so a number can differ a little from the rest of this site.",
        "Unemployment uses the International Labour Organization's model and yearly averages, so it differs from the monthly rate."],
    "main_gauge": "Consumer inflation (CPI)", "band": "Healthy", "cpi_name": "Consumer inflation", "first_year": "1985", "search_hint": "For example jobs or prices",
    "cycle_title": "Where the US economy sits in the cycle", "everyday_life": "Everyday life in the US", "not_evidence": "Prices, bank credit and the policy rate",
    "better_example": "for example, inflation is better when it moves closer to 2%.", "daily_note": "The policy rate and the yield curve are compared with about a month earlier.",
    "calendar_note": "Dates come from the official calendars of the Fed and BLS; they can move.",
    "calendar_facts": [("1st to 10th", "The jobs report comes on the first or second Friday. The New York Fed’s household survey follows a few days later."),
                       ("10th to 20th", "Consumer prices, then producer prices, then factory output, retail sales and housing starts."),
                       ("End of the month", "GDP at the end of January, April, July and October. The Fed decides on its rate about every six weeks. OECD numbers follow the US agencies by days or weeks.")],
    "sources": [("Bureau of Labor Statistics", "https://www.bls.gov", "consumer and producer prices, unemployment, jobs"), ("Federal Reserve Bank of New York", "https://www.newyorkfed.org", "the Fed’s target range, household survey"),
                ("US Treasury", "https://home.treasury.gov", "government bond yields"), ("OECD Data Explorer", "https://data-explorer.oecd.org", "leading index, GDP, factory output, retail sales, exports, housing starts, share prices"),
                ("Bank for International Settlements", "https://data.bis.org", "bank credit"), ("Office of Financial Research", "https://www.financialresearch.gov", "financial stress index")],
    "guide_intro": "Think of the US economy as a car on a highway.", "guide_present": "Factory output, retail sales, exports, jobs and GDP show how fast the economy moves right now.",
    "guide_future": "Home building, share prices, bond yields, a survey of households and the OECD leading index show where the road turns next.",
    "share_head": "🇺🇸 *United States Economic Health Monitor*", "calendar_id": "United States Economic Health Monitor", "feed_language": "en-us",
    "home_title": "The US economy today: {phase}", "phase_today": ": the US today",
    "method_sources": "BLS (consumer and producer prices, unemployment, jobs), the Federal Reserve Bank of New York (target range, household survey), the US Treasury (bond yields), OECD (leading index, GDP, factory output, retail sales, exports, housing starts and share prices, which it takes from the US agencies) and the Bank for International Settlements (bank credit). If BLS does not answer, inflation and unemployment come from OECD for that day.",
    "economy": "the US economy", "economy_in": "The US economy in", "nodata_example": "For example, the unemployment rule needs about a year of monthly values.", "left_out": "Inflation, bank credit and the policy rate",
    "strip_sources": "BLS, OECD", "old_prices": " For October 2025 some numbers do not exist, because the government was closed.",
    "compare_notes": ["October 2025 is missing in some lines: the government was closed and nobody collected the numbers.", "Many lines jump in 2020 and 2021 because of the lockdowns.", "Factory output, retail sales, exports and housing starts are revised often, sometimes years back."],
    "compare_start": ["gdp", "cpi", "unemployment"], "source_example": "BLS or OECD", "not_offered": "Share prices come from the stock exchanges through OECD. The site shows them with credit, but does not hand them out as a file.",
    "in_name": "the United States", "the_16": "The 16 key economic indicators of the United States", "cycle": "the US business cycle",
    "compare_text": "Put up to four US economic indicators on one time line, back to 1985: GDP, inflation, unemployment, housing starts and more.",
    "machine_text": "Pick any month since 1985 and compare the US economy with today: the dot-com crash, the 2008 crisis, the 2020 lockdowns and the 2022 inflation surge.",
    "affects_text": "Work out your real raise, your mortgage payment, your own inflation rate and more. Runs on your device.", "main_indicators": "the main US economic indicators",
    "notices": [BLS_NOTICE, SURVEY_NOTICE.format(year=dt.date.today().year)],
}
