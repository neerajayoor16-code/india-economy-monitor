# India: update run 03 Jan 2027, 00:26 IST

Phase: **Late-stage expansion** (OECD leading index 102.11 is above 100 and rising; overheating signs: retail inflation is 6.17% and wholesale inflation is 11.92%, bank credit is growing 19.54%)

## Changes

- None

## Alerts (need a human look)

- rbi_home: RBI home: date line for government securities ('# as on ...') not found
- rbi_bank_credit: RBI feed is not valid XML (not well-formed (invalid token): line 1, column 54); first bytes: b'<!DOCTYPE html><html lang="en" data-beas'
- rbi_consumer_confidence: RBI feed is not valid XML (not well-formed (invalid token): line 1, column 54); first bytes: b'<!DOCTYPE html><html lang="en" data-beas'
- rbi_industrial_outlook: RBI feed is not valid XML (not well-formed (invalid token): line 1, column 54); first bytes: b'<!DOCTYPE html><html lang="en" data-beas'
- gstn_gst: GST PDF: could not read the two monthly totals unambiguously from '174,550 216,363'

## Sources

- mospi_cpi: ok
- mospi_wpi: ok
- mospi_iip: ok
- mospi_unemployment: ok
- mospi_gdp: ok
- oecd_cli: ok
- rbi_home: error (RBI home: date line for government securities ('# as on ...') not found)
- rbi_bank_credit: error (RBI feed is not valid XML (not well-formed (invalid token): line 1, column 54); first bytes: b'<!DOCTYPE html><html lang="en" data-beas')
- rbi_consumer_confidence: error (RBI feed is not valid XML (not well-formed (invalid token): line 1, column 54); first bytes: b'<!DOCTYPE html><html lang="en" data-beas')
- rbi_industrial_outlook: error (RBI feed is not valid XML (not well-formed (invalid token): line 1, column 54); first bytes: b'<!DOCTYPE html><html lang="en" data-beas')
- pib_core_industries: no_new_release (Core industries release not in PIB's latest feed items; will retry next run)
- pib_rail_freight: no_new_release (Rail freight release not in PIB's latest feed items; will retry next run)
- gstn_gst: error (GST PDF: could not read the two monthly totals unambiguously from '174,550 216,363')
- siam_vehicles: ok
- extra_rupee: error (RBI home: rupee reference rate ('INR / 1 USD') not found)
- extra_reserves: error (RBI feed is not valid XML (not well-formed (invalid token): line 1, column 54); first bytes: b'<!DOCTYPE html><html lang="en" data-beas')
- extra_oecd_series: ok
- extra_world_monthly: ok
- extra_release_calendar: ok
- extra_world_debt: error (could not read https://stats.bis.org/api/v1/data/WS_TC/Q.IN+CN+US+CA+ID+BR.G.A.N.770.A?startPeriod=2026-Q1&format=csv after 4 tries: HTTP 503)
- extra_world_rates: error (could not read https://stats.bis.org/api/v1/data/WS_CBPOL/M.IN+CN+US+CA+ID+BR?startPeriod=2026-01&format=csv after 4 tries: HTTP 503)
- extra_repo_rate history: error (could not read https://stats.bis.org/api/v1/data/WS_CBPOL/M.IN?startPeriod=2005-01&format=csv after 4 tries: HTTP 503)

To undo this run: revert its commit in GitHub (Commits → this commit → Revert).
