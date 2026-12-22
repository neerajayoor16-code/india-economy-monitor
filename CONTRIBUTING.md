# How to help

## Report a wrong number

Open an issue with three things: the indicator, the number on the site, and a link to the official page with the right number. Wrong numbers come first.

## Change the code

1. Run the tests before and after your change: `python -m pytest -q`.
2. If you touch a page, also run `node tests/tools/check_pages.js` and `node tests/tools/check_tools.js`.
3. Do not edit files in `docs/`. The build writes them.

## Rules that protect the reader

- **Official and free sources only.** Check that the owner allows reuse. No PMI, no paid data.
- **Fail loudly.** A reader that is not sure must raise `FetchError`. It never guesses, and never returns an old number as new.
- **One saved real page per reader.** Put it in `tests/fixtures/`, plus a test with a broken page that must fail.
- **No request tricks.** Say honestly that you are a program. If a site refuses, respect that.
- **Every rule is written down.** A new limit or weight also goes on the methodology page.
- **Plain words.** Short sentences. No "buy", no "sell", no promise about the future.

## Where things are

| Folder | What is in it |
|---|---|
| `countries/` | One file per country: sources, limits, gauges, score weights, map and texts. A new country starts here |
| `fetchers/` | One file per source. Returns a number or an error |
| `scripts/rules.py` | Checks, risks, phase (the limits are in `countries/`) |
| `scripts/score.py` | Health score and its test |
| `scripts/pages.py`, `scripts/pages_tools.py` | Collect the numbers for each page |
| `templates/` | The pages, and the style and scripts in `templates/assets/` |
| `data/` | The latest numbers, and the history as CSV files (`data/us/` and `data/ca/` for the other countries) |
