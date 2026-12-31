# India: update run 01 Jan 2027, 02:01 IST

Phase: **Late-stage expansion** (OECD leading index 102.11 is above 100 and rising; overheating signs: retail inflation is 6.17% and wholesale inflation is 11.92%, bank credit is growing 19.54%)

## Changes

- None

## Alerts (need a human look)

- None

## Sources

- mospi_cpi: ok
- mospi_wpi: ok
- mospi_iip: ok
- mospi_unemployment: ok
- mospi_gdp: ok
- oecd_cli: ok
- rbi_home: ok
- rbi_bank_credit: no_new_release (WSS extract not in RBI's latest 10 press releases; will retry next run)
- rbi_consumer_confidence: no_new_release (no feed item for 'Urban Consumer Confidence Survey'; the next round cannot be out before 2027-01-24)
- rbi_industrial_outlook: no_new_release (no feed item for 'Industrial Outlook Survey'; the next round cannot be out before 2027-01-01)
- pib_core_industries: no_new_release (Core industries release not in PIB's latest feed items; will retry next run)
- pib_rail_freight: no_new_release (Rail freight release not in PIB's latest feed items; will retry next run)
- gstn_gst: ok
- siam_vehicles: ok
- extra_rupee: ok
- extra_reserves: no_new_release (weekly supplement not in RBI's latest press releases)
- extra_oecd_series: ok
- extra_world_monthly: ok
- extra_release_calendar: ok
- extra_world_bank: ok
- extra_world_debt: error (could not read https://stats.bis.org/api/v1/data/WS_TC/Q.IN+CN+US+CA+ID+BR.G.A.N.770.A?startPeriod=2025-Q1&format=csv after 4 tries: HTTP 503)
- extra_world_rates: error (could not read https://stats.bis.org/api/v1/data/WS_CBPOL/M.IN+CN+US+CA+ID+BR?startPeriod=2025-01&format=csv after 4 tries: HTTP 503)
- extra_repo_rate history: error (could not read https://stats.bis.org/api/v1/data/WS_CBPOL/M.IN?startPeriod=2005-01&format=csv after 4 tries: HTTP 503)

To undo this run: revert its commit in GitHub (Commits → this commit → Revert).
