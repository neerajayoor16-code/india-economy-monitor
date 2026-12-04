# Update run 04 Dec 2026, 19:29 IST

Phase: **Late-stage expansion** (OECD leading index 101.45 is above 100 and rising; prices or credit show overheating signs)

## Changes

- repo_rate: updated: 5.50% → 6.00%
- yield_spread: updated: +178 bps → +129 bps
- repo_rate: text (template):  → RBI Repo Rate (Policy Rate): 6.00% on Dec 03, 2026.
- yield_spread: text (template):  → Bond Yield Spread (10Y vs Repo): +129 bps on Dec 03, 2026.

## Alerts (need a human look)

- calendar: only 3 upcoming events left in data/calendar.json; add the next official release dates

## Sources

- mospi_cpi: ok
- mospi_wpi: ok
- mospi_iip: ok
- mospi_unemployment: ok
- mospi_gdp: ok
- oecd_cli: ok
- rbi_home: ok
- rbi_bank_credit: ok
- rbi_consumer_confidence: no_new_release (no feed item for 'Consumer Confidence Survey'; full search skipped on light runs)
- rbi_industrial_outlook: no_new_release (no feed item for 'Industrial Outlook Survey'; full search skipped on light runs)
- pib_core_industries: no_new_release (Core industries release not in PIB's latest feed items; will retry next run)
- pib_rail_freight: no_new_release (Rail freight release not in PIB's latest feed items; will retry next run)
- gstn_gst: ok
- siam_vehicles: error (SIAM: site not reachable: HTTPSConnectionPool(host='www.siam.in', port=443): Max retries exceeded with url: / (Caused by ConnectTimeoutError(<HTTPSConnection(ho)

To undo this run: revert its commit in GitHub (Commits → this commit → Revert).
