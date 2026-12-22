# India Economic Health Monitor

[![Tests](https://github.com/neerajayoor16-code/india-economy-monitor/actions/workflows/tests.yml/badge.svg)](https://github.com/neerajayoor16-code/india-economy-monitor/actions/workflows/tests.yml)
[![Update data](https://github.com/neerajayoor16-code/india-economy-monitor/actions/workflows/update.yml/badge.svg)](https://github.com/neerajayoor16-code/india-economy-monitor/actions/workflows/update.yml)

**[Open the live dashboard](https://neerajayoor16-code.github.io/india-economy-monitor/)**

Where does the economy stand today, and what does it mean for you? This site answers in plain English, for **[India](https://neerajayoor16-code.github.io/india-economy-monitor/)** and **[Canada](https://neerajayoor16-code.github.io/india-economy-monitor/ca/)**, and soon for the **United States**. For each country it reads 16 official indicators, checks them, and updates itself. No person types in a number.

The United States goes live by itself, at `/us/`, as soon as the Bureau of Labor Statistics has delivered its full history (see `BLS_API_KEY` below).

![The dashboard on a computer](.github/images/dashboard-desktop.png)

<p>
  <img src=".github/images/dashboard-phone.png" width="260" alt="The dashboard on a phone">
  <img src=".github/images/calculator-phone.png" width="260" alt="The raise calculator on a phone">
</p>

## What you can do with it

| Page | What it answers |
|---|---|
| [Dashboard](https://neerajayoor16-code.github.io/india-economy-monitor/) | Which phase is India in, what changed this month, what speaks for and against the phase |
| [Compare](https://neerajayoor16-code.github.io/india-economy-monitor/compare/) | Do two indicators move together? Up to four charts on one time line, back to 2005 |
| [Time machine](https://neerajayoor16-code.github.io/india-economy-monitor/time-machine/) | What did the economy look like in the 2008 crisis, or the 2020 lockdown, next to today? |
| [Health score](https://neerajayoor16-code.github.io/india-economy-monitor/score/) | One number from 0 to 100, with its weights and its test. Experimental: it failed the forecast test |
| [How it affects me](https://neerajayoor16-code.github.io/india-economy-monitor/affects-me/) | Did my raise beat inflation? What if the repo rate moves? What is my own inflation rate? |
| [Globe](https://neerajayoor16-code.github.io/india-economy-monitor/world/) and [States](https://neerajayoor16-code.github.io/india-economy-monitor/states/) | India next to five other countries, and a 3D map of inflation in each state |
| [Data](https://neerajayoor16-code.github.io/india-economy-monitor/data/) | CSV files, a news feed (RSS) and a release calendar for your phone |

![The time machine, April 2020](.github/images/time-machine.png)

![Inflation by state as a 3D map](.github/images/states-3d.png)

## Where the numbers come from

### United States and Canada

Both countries use the same 16 ideas, with history back to 1985.

| Step | Indicator | United States | Canada |
|---|---|---|---|
| Past | Consumer inflation, core inflation, producer prices | BLS | Statistics Canada; core: Bank of Canada |
| Past | Unemployment | BLS | Statistics Canada |
| Past | Bank credit growth | BIS | BIS |
| Past | Policy rate | New York Fed | Bank of Canada |
| Present | Factory output, retail sales, goods exports, GDP | OECD | OECD |
| Present | Job growth | BLS (payrolls) | Statistics Canada |
| Future | Home building, share prices, leading index | OECD | OECD |
| Future | Yield curve, 10-year minus 3-month | US Treasury, daily | OECD, monthly |
| Future | Household outlook | New York Fed | Bank of Canada |

The page "Prices" adds the detailed price table, US Treasury yields with real yields, breakevens and slopes, and the Bank of Canada's commodity prices.

Left out on purpose, because their owners do not allow free reuse: forecasts ("consensus"), ICE credit spreads, fund and futures prices, Canada's daily bond yields (CanDeal), and everything that must be copied from FRED, whose terms forbid storing it.

### India

| Step | Indicator | Official source | New number |
|---|---|---|---|
| Past | CPI retail inflation | MoSPI | Monthly, 12th |
| Past | WPI wholesale inflation | DPIIT, through MoSPI | Monthly, 14th |
| Past | Unemployment rate (PLFS) | MoSPI | Monthly, 15th |
| Past | Bank credit growth | RBI | Every two weeks |
| Past | Repo rate | RBI | Read daily; decided about every two months |
| Present | Core industries | DPIIT, through PIB | Monthly, about the 20th |
| Present | Factory output (IIP) | MoSPI | Monthly, 28th |
| Present | Railway freight | Ministry of Railways, through PIB | Monthly, first ten days |
| Present | GST collections | GSTN | Monthly, 1st |
| Present | Passenger vehicle sales | SIAM | Monthly, about the 14th |
| Present | Real GDP growth | MoSPI | Quarterly |
| Future | Nifty 50 | NSE index, as shown by RBI | Daily |
| Future | 10-year bond yield minus repo rate | RBI | Daily |
| Future | Consumer confidence (urban) | RBI | Every two months |
| Future | Business expectations | RBI | Quarterly |
| Future | Leading index (CLI) | OECD | Monthly |

Background numbers without a signal: food inflation, rural inflation, rupee per US dollar, foreign exchange reserves, 10-year bond yield, goods exports.

PMI and Conference Board indexes are left out on purpose. Their owners do not allow free reuse.

## How it works

```mermaid
flowchart LR
  A["Official sources<br>of each country, OECD, BIS"] --> B["fetchers/<br>read one source each"]
  B --> C{"Checks<br>sane range, not older,<br>no sudden jump"}
  C -- fail --> D["Old number stays<br>alert on GitHub"]
  C -- pass --> E["data/<br>history and revisions"]
  E --> F["Fixed rules<br>signals, risks, phase, score"]
  F --> G["build<br>one page per topic"]
  G --> H["docs/<br>GitHub Pages"]
```

1. **Read.** A GitHub workflow asks every source for new numbers. It is scheduled every 30 minutes on weekdays, but GitHub skips most of these: expect one to six runs a day. New numbers appear within hours, at the latest a day or so later.
2. **Check.** A number that is too old, out of range or a sudden jump is refused. The old one stays, with a warning when it gets too old.
3. **Save.** Every number goes into `data/history/`. If the source later revises it, the first version stays next to the new one.
4. **Judge.** Fixed rules (limits in `countries/`, program in `scripts/rules.py`) give each signal, each risk and the phase. The same numbers always give the same result. The [methodology page](https://neerajayoor16-code.github.io/india-economy-monitor/methodology/) lists every rule.
5. **Write.** Cards use plain fill-in text. If `ANTHROPIC_API_KEY` is set, Claude writes the text, and three automatic checks must pass before it goes live.
6. **Publish.** The site is built into `docs/` (India), `docs/us/` and `docs/ca/`. Each country runs on its own (`scripts/run_all.py`): if one crashes, its pages keep the last good version and the others go on. Each publish is listed in the "Update log" issue. Problems go to the "Data alerts" issue, which closes itself when they are solved.

**To undo an update:** Actions → "Revert an update" → paste the commit ID.

## Run it yourself

```bash
pip install -r requirements.txt
python scripts/run_all.py             # all countries: read, check, rebuild (exit code 2 = alerts to read)
python scripts/update.py --country can --no-ai   # one country: ind, usa or can
python scripts/build.py               # rebuild from the saved numbers only
python -m pytest -q                   # tests, no network
node tests/tools/check_pages.js       # every page in a real browser (needs Playwright)
node tests/tools/check_tools.js       # uses each tool like a reader
```

## Settings for the owner

| What | Where |
|---|---|
| Who runs the site (About page) | `owner_name`, `owner_bio`, `contact_email` in `data/site_config.json` |
| Visitor counter | `analytics_html` in `data/site_config.json` |
| Own domain | GitHub Settings → Pages → Custom domain, then `base_url` in `data/site_config.json` |
| US numbers (free, needed) | Get a key at [data.bls.gov/registrationEngine](https://data.bls.gov/registrationEngine/), then GitHub Settings → Secrets and variables → Actions → `BLS_API_KEY`. Renew it once a year; an alert tells you when it stops working |
| Release dates, once a year | `data/calendar.json` (RBI), `data/us/calendar.json`, `data/ca/calendar.json`. An alert tells you when fewer than 4 dates are left |
| AI text (optional, paid) | GitHub Settings → Secrets and variables → Actions → `ANTHROPIC_API_KEY` |

## Known limits

- **Old numbers are today's versions.** First versions are saved only since November 2026.
- **Short histories.** Bank credit, core industries, railway freight and foreign exchange reserves have no free official file with old values that this site can read. They get longer with each release.
- **Nifty 50** needs about three months of saved values. Until then it says "Insufficient data".
- **The health score** covers 38% of its weight in the long test, and it did not predict GDP. Read it as a summary, not a forecast.
- **The state map** is older than 2019, so Ladakh is drawn as a round block. Its borders come from MapSVG, not from the Survey of India.
- **The health score of Canada failed its test:** it found all three recessions since 1990, but not the inflation surge of 2022. The page says so.
- **The US map shows unemployment**, because no agency measures consumer prices for each state.
- **October 2025** is empty in some US series: the government was closed and nobody collected the numbers.
- **RBI meeting dates** are typed in by hand, because RBI publishes them only as text.

See [ROADMAP.md](ROADMAP.md) for what comes next and [CONTRIBUTING.md](CONTRIBUTING.md) to help.

## Rights

The numbers belong to the official sources. Name them when you reuse the data, and check their terms. The code has no open licence yet: you may read it, but ask before you reuse it. Fonts, map shapes and libraries by others are listed in [licences.txt](templates/assets/licences.txt).

For education and information only. Not investment advice.
