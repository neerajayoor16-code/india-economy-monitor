# Update run 08 Dec 2026, 08:26 IST

Phase: **Late-stage expansion** (OECD leading index 102.11 is above 100 and rising; prices or credit show overheating signs)

## Changes

- oecd_cli: updated: 101.45 → 102.11
- oecd_cli: text (template):  → OECD Leading Index (CLI): 102.11 in Nov 2026, up from 101.92 in Oct 2026.

## Alerts (need a human look)

- rbi_home: could not read https://www.rbi.org.in/home.aspx after 4 tries: HTTP 418 from https://www.rbi.org.in/home.aspx
- rbi_bank_credit: could not read https://www.rbi.org.in/pressreleases_rss.xml after 4 tries: HTTP 418 from https://www.rbi.org.in/pressreleases_rss.xml
- rbi_consumer_confidence: could not read https://www.rbi.org.in/pressreleases_rss.xml after 4 tries: HTTP 418 from https://www.rbi.org.in/pressreleases_rss.xml
- rbi_industrial_outlook: could not read https://www.rbi.org.in/pressreleases_rss.xml after 4 tries: HTTP 418 from https://www.rbi.org.in/pressreleases_rss.xml
- calendar: only 2 upcoming events left in data/calendar.json; add the next official release dates

## Sources

- mospi_cpi: ok
- mospi_wpi: ok
- mospi_iip: ok
- mospi_unemployment: ok
- mospi_gdp: ok
- oecd_cli: ok
- rbi_home: error (could not read https://www.rbi.org.in/home.aspx after 4 tries: HTTP 418 from https://www.rbi.org.in/home.aspx)
- rbi_bank_credit: error (could not read https://www.rbi.org.in/pressreleases_rss.xml after 4 tries: HTTP 418 from https://www.rbi.org.in/pressreleases_rss.xml)
- rbi_consumer_confidence: error (could not read https://www.rbi.org.in/pressreleases_rss.xml after 4 tries: HTTP 418 from https://www.rbi.org.in/pressreleases_rss.xml)
- rbi_industrial_outlook: error (could not read https://www.rbi.org.in/pressreleases_rss.xml after 4 tries: HTTP 418 from https://www.rbi.org.in/pressreleases_rss.xml)
- pib_core_industries: no_new_release (Core industries release not in PIB's latest feed items; will retry next run)
- pib_rail_freight: no_new_release (Rail freight release not in PIB's latest feed items; will retry next run)
- gstn_gst: ok
- siam_vehicles: error (SIAM: site not reachable: HTTPSConnectionPool(host='www.siam.in', port=443): Max retries exceeded with url: / (Caused by ConnectTimeoutError(<HTTPSConnection(ho)

To undo this run: revert its commit in GitHub (Commits → this commit → Revert).
