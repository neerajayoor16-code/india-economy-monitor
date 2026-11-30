# Update run 30 Nov 2026, 20:25 IST

Phase: **Late-stage expansion** (OECD leading index 101.45 is above 100 and rising; prices or credit show overheating signs)

## Changes

- iip: updated: +6.7% YoY → +13.2% YoY
- gdp: updated: 7.8% YoY → 7.9% YoY
- repo_rate: updated: 5.50% → 5.50%
- yield_spread: updated: +174 bps → +178 bps
- nifty: updated: 25,884.50 → 25,607.20
- repo_rate: text (template):  → RBI Repo Rate (Policy Rate): 5.50% on Nov 27, 2026.
- iip: text (template):  → Index of Industrial Production (IIP): +13.2% YoY in Oct 2026, up from 6.3% in Sep 2026.
- gdp: text (template):  → Real GDP Growth (Reference): 7.9% YoY in Q2 FY27, up from 7.8% in Q1 FY27.
- nifty: text (template):  → Nifty 50 (Stock Market): 25,607.20 on Nov 27, 2026.
- yield_spread: text (template):  → Bond Yield Spread (10Y vs Repo): +178 bps on Nov 27, 2026.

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
- rbi_consumer_confidence: no_new_release (no feed item for 'Consumer Confidence Survey'; full search skipped on light runs)
- rbi_industrial_outlook: no_new_release (no feed item for 'Industrial Outlook Survey'; full search skipped on light runs)
- pib_core_industries: no_new_release (Core industries release not in PIB's latest feed items; will retry next run)
- pib_rail_freight: no_new_release (Rail freight release not in PIB's latest feed items; will retry next run)
- gstn_gst: ok
- siam_vehicles: error (SIAM: site not reachable: HTTPSConnectionPool(host='www.siam.in', port=443): Max retries exceeded with url: / (Caused by ConnectTimeoutError(<HTTPSConnection(ho)

To undo this run: revert its commit in GitHub (Commits → this commit → Revert).
