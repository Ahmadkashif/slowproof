# Data

| | |
|---|---|
| Dataset | Mozilla performance alerts and timing histories |
| Source | https://zenodo.org/records/15465568 |
| Licence | "Creative Commons Attribution 4.0 International", as shown on that page |
| Fetched | 2026-12-31: the alerts table (17 MB, saved as `data/moz_alerts.csv`) and `timeseries-data.zip` (543 MB) |
| In this repo | A small part: 12 histories in `src/slowproof/sample.json`, and result tables |

**Changes made.** The 12 alerts were drawn at random from the later alerts, 6 judged real and 6 judged noise. Each history was cut to at most 40 runs before the alert and 24 from it on, and to 12 timings a run, rounded to two decimals.

The alerts table names staff members. `scripts/extract.py` keeps a fixed list of columns without names, emails or notes, and none of those are in this repo.

The meaning of the status codes was read in Mozilla's own source: https://github.com/mozilla/treeherder/blob/master/treeherder/perf/models.py. No code from there is used.

`slowproof example` writes made-up timings.
