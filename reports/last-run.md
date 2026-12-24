# India: update run 24 Dec 2026, 16:41 IST

Phase: **Late-stage expansion** (OECD leading index 102.11 is above 100 and rising; overheating signs: retail inflation is 6.17% and wholesale inflation is 11.92%, bank credit is growing 20.27%)

## Changes

- repo_rate: updated: 6.00% → 6.00%
- yield_spread: updated: +128 bps → +125 bps
- nifty: updated: 25,465.20 → 25,526.00
- repo_rate: text (template):  → RBI Repo Rate (Policy Rate): 6.00% on Dec 23, 2026.
- nifty: text (template):  → Nifty 50 (Stock Market): 25,526.00 on Dec 23, 2026.
- yield_spread: text (template):  → Bond Yield Spread (10Y vs Repo): +125 bps on Dec 23, 2026.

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
- rbi_consumer_confidence: no_new_release (no feed item for 'Urban Consumer Confidence Survey'; full search skipped on light runs)
- rbi_industrial_outlook: no_new_release (no feed item for 'Industrial Outlook Survey'; full search skipped on light runs)
- pib_core_industries: no_new_release (Core industries release not in PIB's latest feed items; will retry next run)
- pib_rail_freight: no_new_release (Rail freight release not in PIB's latest feed items; will retry next run)
- gstn_gst: ok
- siam_vehicles: ok
- extra_rupee: ok
- extra_reserves: no_new_release (weekly supplement not in RBI's latest press releases)

To undo this run: revert its commit in GitHub (Commits → this commit → Revert).
