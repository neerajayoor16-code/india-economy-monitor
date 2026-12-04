# Update run 05 Dec 2026, 02:58 IST

Phase: **Late-stage expansion** (OECD leading index 101.45 is above 100 and rising; prices or credit show overheating signs)

## Changes

- None

## Alerts (need a human look)

- rbi_consumer_confidence: CCS: page does not mention the Future Expectations Index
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
- rbi_consumer_confidence: error (CCS: page does not mention the Future Expectations Index)
- rbi_industrial_outlook: no_new_release (no new publication matching 'Industrial Outlook Survey' after id 24090)
- pib_core_industries: no_new_release (Core industries release not in PIB's latest feed items; will retry next run)
- pib_rail_freight: no_new_release (Rail freight release not in PIB's latest feed items; will retry next run)
- gstn_gst: ok
- siam_vehicles: error (SIAM: site not reachable: HTTPSConnectionPool(host='www.siam.in', port=443): Max retries exceeded with url: / (Caused by ConnectTimeoutError(<HTTPSConnection(ho)

To undo this run: revert its commit in GitHub (Commits → this commit → Revert).
