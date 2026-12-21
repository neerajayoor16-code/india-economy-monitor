# Update run 21 Dec 2026, 17:02 IST

Phase: **Late-stage expansion** (OECD leading index 102.11 is above 100 and rising; prices or credit show overheating signs)

## Changes

- repo_rate: updated: 6.00% → 6.00%
- yield_spread: updated: +124 bps → +123 bps
- nifty: updated: 25,660.25 → 25,728.55
- core_industries: updated: +10.9% YoY → +4.5% YoY
- repo_rate: text (template):  → RBI Repo Rate (Policy Rate): 6.00% on Dec 18, 2026.
- core_industries: text (template):  → Index of Core Industries (ICI): +4.5% YoY in Nov 2026, down from 11.6% in Oct 2026.
- nifty: text (template):  → Nifty 50 (Stock Market): 25,728.55 on Dec 18, 2026.
- yield_spread: text (template):  → Bond Yield Spread (10Y vs Repo): +123 bps on Dec 18, 2026.

## Alerts (need a human look)

- gst: stale, last period ended 2026-10-31 (51 days ago); last error: none
- vehicles: stale, last period ended 2026-10-31 (51 days ago); last error: SIAM: site is reachable again, but the page parser is not built yet. Save the press-release page as a test fixture and build parse_vehicles().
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
- pib_core_industries: ok
- pib_rail_freight: no_new_release (Rail freight release not in PIB's latest feed items; will retry next run)
- gstn_gst: ok
- siam_vehicles: error (SIAM: site is reachable again, but the page parser is not built yet. Save the press-release page as a test fixture and build parse_vehicles().)

To undo this run: revert its commit in GitHub (Commits → this commit → Revert).
