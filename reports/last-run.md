# Update run 14 Dec 2026, 09:52 IST

Phase: **Late-stage expansion** (OECD leading index 102.11 is above 100 and rising; prices or credit show overheating signs)

## Changes

- nifty: updated: 25,719.45 → 25,921.80
- nifty: text (template):  → Nifty 50 (Stock Market): 25,921.80 on Dec 11, 2026.

## Alerts (need a human look)

- gst: stale, last period ended 2026-10-31 (44 days ago); last error: none
- calendar: only 2 upcoming events left in data/calendar.json; add the next official release dates

## Sources

- mospi_cpi: ok
- mospi_wpi: ok
- mospi_iip: ok
- mospi_unemployment: ok
- mospi_gdp: ok
- oecd_cli: ok
- rbi_home: ok
- rbi_bank_credit: no_new_release (WSS extract not in RBI's latest 10 press releases; will retry next run)
- rbi_consumer_confidence: no_new_release (no new publication matching 'Consumer Confidence Survey' after id 24134)
- rbi_industrial_outlook: no_new_release (no new publication matching 'Industrial Outlook Survey' after id 24090)
- pib_core_industries: no_new_release (Core industries release not in PIB's latest feed items; will retry next run)
- pib_rail_freight: no_new_release (Rail freight release not in PIB's latest feed items; will retry next run)
- gstn_gst: ok
- siam_vehicles: error (SIAM: site not reachable: HTTPSConnectionPool(host='www.siam.in', port=443): Max retries exceeded with url: / (Caused by ConnectTimeoutError(<HTTPSConnection(ho)

To undo this run: revert its commit in GitHub (Commits → this commit → Revert).
