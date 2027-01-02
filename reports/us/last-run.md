# United States: update run 01 Jan 2027, 22:38 Eastern

Phase: **Late-stage expansion** (OECD leading index 100.94 is above 100 and rising; overheating signs: consumer inflation is 3.7%)

## Changes

- None

## Alerts (need a human look)

- treasury_curve: could not read https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml?data=daily_treasury_yield_curve&field_tdr_date_value_month=202701 after 1 tries: HTTP 404 from https

## Sources

- oecd_backup: no_new_release (OECD has nothing newer than the numbers from BLS)
- oecd_activity: ok
- oecd_home_building: ok
- oecd_gdp: ok
- oecd_shares: ok
- bis_bank_credit: no_new_release (the next number is not due before 2027-02-10)
- bls: ok
- treasury_curve: error (could not read https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml?data=daily_treasury_yield_curve&field_tdr_date_value_month=2)
- nyfed_survey: no_new_release (the next number is not due before 2027-01-05)
- oecd_cli: ok
- nyfed_rate: ok
- extra_yields: error (could not read https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml?data=daily_treasury_yield_curve&field_tdr_date_value_month=2)
- extra_price_tables: ok
- extra_states: ok
- extra_context: ok

To undo this run: revert its commit in GitHub (Commits → this commit → Revert).
