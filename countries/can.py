"""Canada: everything the programs need to know about this country. See countries/__init__.py and northam.py."""
from __future__ import annotations

import datetime as dt

from fetchers import northam as sources
from fetchers.statcan import TABLE

from .northam import *  # noqa: F401,F403
from .northam import anchors, growth_words, make_rules_doc, make_signal, series

CODE, SLUG, NAME = "CAN", "ca", "Canada"
SITE = {"site_name": "Canada Economic Health Monitor",
        "description": "A plain-English dashboard of Canada's business cycle: 16 official indicators, updated automatically from Statistics Canada, the Bank of Canada, OECD and BIS, with clear Good, Watch and Warning signals."}

# --------------------------------------------------------------------------- sources
OECD_PAGE, BIS_PAGE = "https://data-explorer.oecd.org/", "https://data.bis.org/topics/TOTAL_CREDIT"
BANK = "https://www.bankofcanada.ca/"
LOOK = {  # indicator: (unit, how the card shows it, source, page)
    "cpi": ("%", "{:.1f}% YoY", "Statistics Canada, table 18-10-0004", TABLE.format(pid=18100004)), "core_cpi": ("%", "{:.2f}% YoY", "Bank of Canada, average of CPI-median and CPI-trim", BANK + "rates/indicators/capacity-and-inflation-pressures/"),
    "ppi": ("%", "{:.1f}% YoY", "Statistics Canada, table 18-10-0265", TABLE.format(pid=18100265)), "unemployment": ("%", "{:.1f}%", "Statistics Canada, table 14-10-0287", TABLE.format(pid=14100287)),
    "jobs": ("%", "{:+.1f}% YoY", "Statistics Canada, table 14-10-0287", TABLE.format(pid=14100287)), "bank_credit": ("%", "{:.1f}% YoY", "Bank for International Settlements", BIS_PAGE),
    "policy_rate": ("%", "{:.2f}%", "Bank of Canada, target for the overnight rate", BANK + "core-functions/monetary-policy/key-interest-rate/"), "factory_output": ("%", "{:+.1f}% YoY", "OECD, from Statistics Canada", OECD_PAGE),
    "retail_sales": ("%", "{:+.1f}% YoY", "OECD, from Statistics Canada", OECD_PAGE), "exports": ("%", "{:+.1f}% YoY", "OECD, from Statistics Canada", OECD_PAGE), "gdp": ("%", "{:.1f}% YoY", "OECD, from Statistics Canada", OECD_PAGE),
    "home_building": ("%", "{:+.1f}% YoY", "OECD, from Canada Mortgage and Housing Corporation", OECD_PAGE), "share_prices": ("index", "{:.1f}", "OECD, monthly average (2015 = 100)", OECD_PAGE),
    "yield_spread": ("bps", "{:+.0f} bps", "OECD, monthly averages", OECD_PAGE), "household_outlook": ("index", "{:+.2f}", "Bank of Canada, Canadian Survey of Consumer Expectations", BANK + "publications/canadian-survey-of-consumer-expectations/"),
}
SOURCE_SHORT = {"Bank for International Settlements": "BIS", "OECD, from Statistics Canada": "OECD", "Statistics Canada, table 18-10-0004": "Statistics Canada"}
GROUPS = sources.groups("CAN", LOOK, {"boc_survey": 100, "bis_bank_credit": 225})
GROUP_INDICATORS = sources.group_indicators("CAN")
MAX_AGE_DAYS = {"cpi": 55, "core_cpi": 55, "ppi": 60, "unemployment": 50, "jobs": 50, "bank_credit": 290, "policy_rate": 10, "factory_output": 120, "retail_sales": 115,
                "exports": 105, "gdp": 185, "home_building": 95, "share_prices": 50, "yield_spread": 50, "household_outlook": 150, "oecd_cli": 70}
DAILY_KEYS = {"policy_rate"}
SMALL_MOVE = {"cpi": 0.1, "core_cpi": 0.1, "ppi": 0.3, "unemployment": 0.1, "gdp": 0.2, "jobs": 0.1, "oecd_cli": 0.05, "household_outlook": 0.1, "share_prices": 3.0, "home_building": 2.0}


def waiting() -> list[str]:
    """What must still arrive before this country can be shown."""
    import extras_northam
    return extras_northam.waiting()


def refresh(state: dict, today: dt.date, light: bool, log: list) -> None:
    """Background numbers. They never stop the update."""
    import extras_northam
    extras_northam.refresh("CAN", today, light, log)


# --------------------------------------------------------------------------- limits
SURVEY = (-0.4, -1.0)
signal_for = make_signal(1.5, *SURVEY, "Bank of Canada target 2%, control range 1% to 3%", "the average since 2015 is about -0.1", "")
RULES_DOC = make_rules_doc(1.5, *SURVEY, "Bank of Canada target 2%, control range 1% to 3%")
PHASE_DOC = ("The phase follows the OECD's rule on its composite leading indicator (CLI) for Canada: above 100 and rising means expansion; above 100 and falling means slowdown; below 100 and "
             "falling means contraction; below 100 and rising means recovery. An expansion is called late-stage only when there is an overheating risk: inflationary pressure or credit "
             "overheating. Weak prices or slow credit never count as overheating.")
GAUGES = [
    {"key": "gdp", "min": -2, "max": 6, "zone": [1.5, 2.5], "ref": 1.5, "refTitle": "Normal pace 1.5% to 2.5%", "axis": ["-2%", "Normal: 1.5% to 2.5%", "6%"]},
    {"key": "cpi", "min": 0, "max": 8, "zone": [1, 3], "ref": 3, "refTitle": "Bank of Canada range 1% to 3%", "axis": ["0%", "Bank of Canada: 1% to 3%", "8%"]},
    {"key": "bank_credit", "min": -4, "max": 16, "zone": [3, 8], "ref": 8, "refTitle": "Upper healthy limit 8%", "axis": ["-4%", "Healthy: 3% to 8%", "16%"]},
    {"key": "oecd_cli", "min": 98, "max": 103, "zone": [100, 103], "ref": 100, "refTitle": "Normal trend line 100.0", "axis": ["98.0", "Normal line: 100.0", "103.0"]},
]
SERIES = series("Bank of Canada policy rate", ("Household outlook (Bank of Canada)", "", 2, "quarterly", (0, "Zero")), "Bank of Canada target 2%")
SERIES["core_cpi"] = ("Core inflation (median and trim)", "%", 2, "monthly", (2, "Bank of Canada target 2%"))
SHOW = SHOW | {"household_outlook": lambda v: f"{v:+.2f}", "core_cpi": lambda v: f"{v:.2f}%"}  # noqa: F405
CONTEXT = {
    "usd_cad": ("Canadian dollars per US dollar", "", "{:.4f}", (0.8, 2.0), "Bank of Canada", "A higher number means a weaker Canadian dollar: imports and trips to the US cost more, and exporters earn more."),
    "commodities": ("Prices of Canada's raw materials", "%", "{:+.1f}% YoY", (-80, 200), "Bank of Canada commodity price index", "Oil, metals, wood and farm goods that Canada sells, in US dollars. Higher prices bring in more money from abroad."),
    "bond_10y": ("10-year government bond yield", "%", "{:.2f}%", (0, 18), "OECD (monthly average)", "The rate the government pays to borrow for 10 years. It guides fixed mortgage rates."),
    "building_permits": ("Homes with a building permit", "%", "{:+.1f}% YoY", (-80, 200), "OECD, from Statistics Canada", "Permits come before the first spade. They show what builders plan for the next months."),
}

# --------------------------------------------------------------------------- health score
ANCHORS = anchors(1.5, [(-1.6, 0), (-1, 40), (-0.4, 70), (0.5, 100)])
NAV = [(slug, "Provinces" if slug == "states/" else name) for slug, name in NAV]  # noqa: F405
STRESS = [  # recessions dated by the C.D. Howe Institute's Business Cycle Council: the months after the peak, up to the trough
    ("Recession of 1990 to 1992", "1990-04", "1992-05", True), ("Great Recession", "2008-11", "2009-05", True), ("COVID-19 recession", "2020-03", "2020-04", True),
    ("Inflation surge of 2022", "2022-04", "2022-09", True),
]

# --------------------------------------------------------------------------- tools
EVENTS = [
    {"name": "1991 GST", "month": "1991-01", "head": "A new tax in the middle of a recession", "title": "GST starts, 1991",
     "text": "On 1 January 1991 the 7% Goods and Services Tax replaced a hidden tax on manufacturers. Prices jumped that month. The recession that began in 1990 lasted until May 1992."},
    {"name": "2008 crisis", "month": "2008-12", "head": "The world crisis reaches Canada", "title": "Global financial crisis, 2008",
     "text": "Lehman Brothers, a large US bank, failed on 15 September 2008. Oil prices and exports to the US fell sharply. The recession in Canada ran from October 2008 to May 2009."},
    {"name": "2015 oil", "month": "2015-01", "head": "Oil falls by half", "title": "Oil price crash, 2015",
     "text": "The oil price more than halved between the middle of 2014 and January 2015. On 21 January 2015 the Bank of Canada cut its rate from 1% to 0.75%, and few had expected it."},
    {"name": "2020 lockdown", "month": "2020-04", "head": "The economy stops in one month", "title": "COVID-19, 2020",
     "text": "Provinces closed most shops, schools and workplaces in the second half of March 2020. The recession lasted only two months, but it was the deepest since the 1930s."},
    {"name": "2022 inflation", "month": "2022-06", "head": "Prices rise faster than in 39 years", "title": "Inflation surge, 2022",
     "text": "Consumer prices rose 8.1% in the year to June 2022, the most since January 1983. The Bank of Canada raised its rate from 0.25% in March to 4.25% in December."},
]
PLACES = {"key": "cpi", "digits": 1, "bins": [1, 2, 3, 4], "range": [0, 6],  # what the map shows
          "text": {"country": "Canada", "place": "province or territory", "measure": "Inflation", "nation": "Canada's", "hint": "Drag to keep only fast price rises", "example": "Shopping of $100 a year ago costs ${} now.", "amount": 100},
          "page": {
              'title': 'Inflation by province',
              'description': 'A 3D map of consumer inflation in every Canadian province and territory, from Statistics Canada, with the full list.',
              'heading': 'Inflation by province, to scale',
              'lead': 'Each province stands as high as its inflation.',
              'floor': 'Keep only provinces with at least this inflation',
              'all': 'All provinces and territories, highest first',
              'line': 'Each line on the side of a province is one point of inflation.',
              'source': 'against a year earlier. Source: Statistics Canada, table 18-10-0004.',
              'map': 'Prices in the three territories are measured in their capitals only: Whitehorse, Yellowknife and Iqaluit. Prince Edward Island is a round block, because its real shape would be too small to select. Map: <a href="https://mapsvg.com/maps/canada" rel="nofollow">MapSVG</a>, CC BY 4.0, view changed and simplified.',
              'span': 'consumer inflation ran',
              'column': 'Province or territory',
              'value': 'Inflation',
              'against': 'Against Canada, points',
              'why': 'A province without a sales tax or with cheap power can have a different rate for years. One month says little; look at the order over time.',
          }}
STATES = {  # place number in Statistics Canada's price table: (code on the map, name). The territories are measured in their capitals only.
    "3": ("NL", "Newfoundland and Labrador"), "5": ("PE", "Prince Edward Island"), "7": ("NS", "Nova Scotia"), "9": ("NB", "New Brunswick"), "11": ("QC", "Quebec"), "14": ("ON", "Ontario"),
    "18": ("MB", "Manitoba"), "20": ("SK", "Saskatchewan"), "23": ("AB", "Alberta"), "26": ("BC", "British Columbia"), "29": ("YT", "Yukon (Whitehorse)"), "30": ("NT", "Northwest Territories (Yellowknife)"),
    "31": ("NU", "Nunavut (Iqaluit)"),
}
CALCULATORS = "affects_me_northam.html.j2"
EXAMPLE_SPEND = {  # the eight groups of Canada's consumer price index; starting amounts are examples, not averages
    "Food": 1000, "Shelter": 2200, "Household operations, furnishings and equipment": 700, "Clothing and footwear": 200, "Transportation": 900, "Health and personal care": 300,
    "Recreation, education and reading": 500, "Alcoholic beverages, tobacco products and recreational cannabis": 120,
}


def lead(readings: dict) -> str:
    c = readings["cpi"]["value"]
    if 1 <= c <= 3:
        prices = f"Prices rise {c:.1f}% a year, inside the Bank of Canada's range of 1% to 3%."
    else:
        prices = f"Prices stand {c - 3 if c > 3 else 1 - c:.1f} points {'above' if c > 3 else 'below'} the Bank of Canada's range of 1% to 3%."
    return f"{growth_words(readings, signal_for)} {prices}"


def facts(readings: dict, site: dict) -> dict:
    import extras_northam
    return extras_northam.facts(readings, EXAMPLE_SPEND)


# --------------------------------------------------------------------------- texts
JS = {"money": {"sign": "$", "locale": "en-CA", "name": "dollars", "pay": "year", "emi": "Your monthly payment", "twice": True}, "strip": [[-14, 15, 0], [-2, 10, 2], [-32, 38, 0], [-48, 75, 0]], "heat": [1, 3, 4, 6], "first": 1985, "cpi": "Consumer inflation", "cpiDigits": 1, "output": "factory_output", "example": "Everyday example", "band": {"lo": 1, "hi": 3, "label": "Bank of Canada range, 1% to 3%"}}  # facts for the page scripts
T = {
    'prices_lead': 'The detailed inflation table, what money costs in Canada, and the prices of the raw materials it sells.',
    'prices_note': 'Changes on the month are the plain numbers, so they include the usual seasonal ups and downs. Changes on the year compare with the same month a year earlier. Below zero means that prices fell.',
    'prices_text': 'Canadian consumer and producer prices in detail, the core measures of the Bank of Canada, interest rates and prices of raw materials.',
    'prices_missing': ['Forecasts (“consensus”) belong to private data firms. The table shows the month before and the 12-month average instead.', 'Daily yields of Canadian government bonds belong to a private firm (CanDeal), which does not allow reuse. The table shows OECD’s monthly averages instead.', 'Prices of funds, shares and futures belong to the exchanges.'],
    'prices_sources': 'Sources: Statistics Canada, tables 18-10-0004, 18-10-0256 and 18-10-0265; Bank of Canada (CPI-median, CPI-trim, policy rate, commodity price index); OECD (3-month and 10-year rates).',
    "cross_check": "Inflation and unemployment from Statistics Canada are compared with the same months at OECD: if they differ by more than 0.15 points, the new number is refused.",
    "started": "December 2026",
    "score_series": "Only seven series have official history that long: GDP, factory output, exports, inflation, jobs, unemployment and the OECD index.", "score_unseen": "Not visible in these series",
    "world_title": "Canada and the world", "world_lead": "Canada next to six other economies.", "world_text": "Canada next to the United States, China, India, Indonesia, Vietnam and Brazil: growth, inflation and more, with the period of every number.",
    "world_notes": [
        "To compare countries fairly, this page uses one international source per row, so a number can differ a little from the rest of this site.",
        "Unemployment uses the International Labour Organization's model and yearly averages, so it differs from the monthly rate."],
    "main_gauge": "Consumer inflation (CPI)", "band": "Target", "cpi_name": "Consumer inflation", "first_year": "1985", "search_hint": "For example jobs or prices",
    "cycle_title": "Where Canada sits in the cycle", "everyday_life": "Everyday life in Canada", "not_evidence": "Prices, bank credit and the policy rate",
    "better_example": "for example, inflation is better when it moves closer to 2%.", "daily_note": "The policy rate is compared with about a month earlier.",
    "calendar_note": "Dates come from the official calendars of Statistics Canada and the Bank of Canada; they can move.",
    "calendar_facts": [("1st to 10th", "Statistics Canada’s Labour Force Survey comes on a Friday, about a week after the month ends."),
                       ("14th to 20th", "Consumer prices, with the Bank of Canada’s core measures on the same day. Producer prices and housing starts follow within days."),
                       ("Later", "GDP at the end of February, May, August and November. The Bank of Canada decides on its rate eight times a year. OECD numbers follow the Canadian agencies by days or weeks.")],
    "sources": [("Statistics Canada", "https://www.statcan.gc.ca", "consumer and producer prices, unemployment, jobs"), ("Bank of Canada", "https://www.bankofcanada.ca", "policy rate, core inflation, household survey, commodity prices, exchange rate"),
                ("OECD Data Explorer", "https://data-explorer.oecd.org", "leading index, GDP, factory output, retail sales, exports, housing starts, share prices, bond yields"), ("Bank for International Settlements", "https://data.bis.org", "bank credit")],
    "guide_intro": "Think of Canada’s economy as a car on a highway.", "guide_present": "Factory output, retail sales, exports, jobs and GDP show how fast the economy moves right now.",
    "guide_future": "Home building, share prices, bond yields, a survey of households and the OECD leading index show where the road turns next.",
    "share_head": "🇨🇦 *Canada Economic Health Monitor*", "calendar_id": "Canada Economic Health Monitor", "feed_language": "en-ca",
    "home_title": "Canada's economy today: {phase}", "phase_today": ": Canada today",
    "method_sources": "Statistics Canada (consumer and producer prices, unemployment, jobs), the Bank of Canada (policy rate, core inflation, household survey), OECD (leading index, GDP, factory output, retail sales, exports, housing starts, share prices and bond yields, most of which it takes from Statistics Canada) and the Bank for International Settlements (bank credit).",
    "economy": "Canada's economy", "economy_in": "Canada's economy in", "nodata_example": "For example, the unemployment rule needs about a year of monthly values.", "left_out": "Inflation, bank credit and the policy rate",
    "strip_sources": "Statistics Canada, OECD", "old_prices": "",
    "compare_notes": ["Many lines jump in 2020 and 2021 because of the lockdowns.", "Core inflation starts in 1995 and the household survey in 2015.", "Factory output, retail sales, exports and housing starts are revised often, sometimes years back."],
    "compare_start": ["gdp", "cpi", "unemployment"], "source_example": "Statistics Canada or OECD", "not_offered": "Share prices come from the stock exchange through OECD. The site shows them with credit, but does not hand them out as a file.",
    "in_name": "Canada", "the_16": "Canada's 16 key economic indicators", "cycle": "Canada's business cycle",
    "compare_text": "Put up to four of Canada's economic indicators on one time line, back to 1985: GDP, inflation, unemployment, housing starts and more.",
    "machine_text": "Pick any month since 1985 and compare Canada's economy with today: the 1991 GST, the 2008 crisis, the 2015 oil crash, the 2020 lockdowns and the 2022 inflation surge.",
    "affects_text": "Work out your real raise, your mortgage renewal, your own inflation rate and more. Runs on your device.", "main_indicators": "Canada's main economic indicators",
    "notices": ["Contains information licensed under the Statistics Canada Open Licence. This does not constitute an endorsement by Statistics Canada of this product.", "Bank of Canada numbers are used with credit to the Bank of Canada; growth rates and averages are this site's own sums."],
}
