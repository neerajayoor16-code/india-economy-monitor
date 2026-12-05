# Update run 06 Dec 2026, 02:46 IST

Phase: **Late-stage expansion** (OECD leading index 101.45 is above 100 and rising; prices or credit show overheating signs)

## Changes

- consumer_confidence: updated: 113.5 → 113.1
- rail_freight: updated: +8.32% YoY → +3.63% YoY
- rail_freight: text (template):  → Railway Freight Loading: +3.63% YoY in Nov 2026.
- consumer_confidence: text (template):  → Consumer Confidence (RBI): 113.1 in Nov 2026, down from 113.5 in Sep 2026.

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
- rbi_consumer_confidence: ok
- rbi_industrial_outlook: no_new_release (no new publication matching 'Industrial Outlook Survey' after id 24090)
- pib_core_industries: no_new_release (Core industries release not in PIB's latest feed items; will retry next run)
- pib_rail_freight: ok
- gstn_gst: ok
- siam_vehicles: error (SIAM: site not reachable: HTTPSConnectionPool(host='www.siam.in', port=443): Max retries exceeded with url: / (Caused by ConnectTimeoutError(<HTTPSConnection(ho)

To undo this run: revert its commit in GitHub (Commits → this commit → Revert).
