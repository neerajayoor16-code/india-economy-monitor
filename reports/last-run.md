# Update run 18 Dec 2026, 21:56 IST

Phase: **Late-stage expansion** (OECD leading index 102.11 is above 100 and rising; prices or credit show overheating signs)

## Changes

- bank_credit: updated: 19.31% YoY → 20.27% YoY
- bank_credit: text (template):  → Bank Credit Growth: 20.27% YoY on Nov 30, 2026.

## Alerts (need a human look)

- gst: stale, last period ended 2026-10-31 (48 days ago); last error: none
- calendar: only 1 upcoming events left in data/calendar.json; add the next official release dates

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
- siam_vehicles: error (SIAM: site is reachable again, but the page parser is not built yet. Save the press-release page as a test fixture and build parse_vehicles().)

To undo this run: revert its commit in GitHub (Commits → this commit → Revert).
