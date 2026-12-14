# Update run 15 Dec 2026, 01:57 IST

Phase: **Late-stage expansion** (OECD leading index 102.11 is above 100 and rising; prices or credit show overheating signs)

## Changes

- cpi: updated: 6.09% YoY → 6.17% YoY
- wpi: updated: 12.29% YoY → 11.92% YoY
- repo_rate: updated: 6.00% → 6.00%
- yield_spread: updated: +125 bps → +122 bps
- cpi: text (template):  → CPI Retail Inflation: 6.17% YoY in Nov 2026, up from 6.09% in Oct 2026.
- wpi: text (template):  → WPI Wholesale Inflation: 11.92% YoY in Nov 2026, down from 12.29% in Oct 2026.
- repo_rate: text (template):  → RBI Repo Rate (Policy Rate): 6.00% on Dec 11, 2026.
- yield_spread: text (template):  → Bond Yield Spread (10Y vs Repo): +122 bps on Dec 11, 2026.

## Alerts (need a human look)

- gst: stale, last period ended 2026-10-31 (45 days ago); last error: none
- calendar: only 1 upcoming events left in data/calendar.json; add the next official release dates

## Sources

- mospi_cpi: ok
- mospi_wpi: ok
- mospi_iip: ok
- mospi_unemployment: ok
- mospi_gdp: ok
- oecd_cli: ok
- rbi_home: ok
- rbi_bank_credit: no_new_release (WSS extract not in RBI's latest 10 press releases; will retry next run)
- rbi_consumer_confidence: no_new_release (no feed item for 'Consumer Confidence Survey'; full search skipped on light runs)
- rbi_industrial_outlook: no_new_release (no feed item for 'Industrial Outlook Survey'; full search skipped on light runs)
- pib_core_industries: no_new_release (Core industries release not in PIB's latest feed items; will retry next run)
- pib_rail_freight: no_new_release (Rail freight release not in PIB's latest feed items; will retry next run)
- gstn_gst: ok
- siam_vehicles: error (SIAM: site not reachable: HTTPSConnectionPool(host='www.siam.in', port=443): Max retries exceeded with url: / (Caused by ConnectTimeoutError(<HTTPSConnection(ho)

To undo this run: revert its commit in GitHub (Commits → this commit → Revert).
