# Architecture & Design Rationale

## Goal
Turn raw Federal Reserve macro data into a single, defensible answer to one question:
**how close is the US economy to recession, right now?**

## Data flow

1. **Extract** — A MotherDuck Flight (`flights/fred_ingest_flight.py`) pulls 14 FRED
   series over HTTPS. It defaults to FRED's public `fredgraph.csv` download (no key),
   and transparently upgrades to the official FRED JSON API when a `FRED_API_KEY`
   env var is present (injected from a MotherDuck secret).

2. **Load** — Series are cleaned in pandas (numeric coercion, drop FRED's `.` nulls,
   typed dates) and bulk-loaded into a **tidy** table `my_db.fred.observations`
   `(series_id, observation_date, value)`. Metadata (title, units, frequency,
   category, signal direction) lands in `my_db.fred.series_meta`.

3. **Transform** — Declarative DuckDB SQL views (`sql/marts.sql`) reshape the tidy
   data into analytical marts. No external transform tool is required — the views
   live in MotherDuck and recompute on read.

4. **Serve** — Hex connects directly to MotherDuck and renders the marts as an
   interactive dashboard with written explanations.

## Why this stack

- **MotherDuck Flights** give serverless, scheduled Python compute right next to the
  warehouse. No Airflow, no container to babysit, deps pinned for reproducibility.
- **DuckDB SQL** keeps transforms declarative, fast and versionable. Window functions
  (`LAG`, framed `MIN`) make year-over-year and trend logic trivial.
- **Tidy storage, wide marts** isolates messy ingestion from clean modeling and lets
  new series be added without schema churn.

## Mixed-frequency strategy
FRED series arrive daily (`T10Y3M`), weekly (`ICSA`, `STLFSI4`), monthly (most) and
quarterly (`GDPC1`). The `monthly` view collapses everything to a month grid using
`arg_max(value, observation_date)` — the **last observation in each month** — which is
the convention used for point-in-time macro snapshots. Scoring then happens on the
uniform monthly panel.

## The recession score
`recession_score` evaluates 8 independent binary signals (thresholds documented in the
README). `recession_score_pct` aggregates them into a 0–100 reading = `100 * flashing/8`.
The NBER recession flag (`USREC`) is carried alongside purely as ground truth for
back-testing — it is **not** an input to the score, so the validation is honest.

## Extending
Add a series by inserting one row into the `SERIES` dict in the flight (id, title,
units, frequency, category, direction). To add a scoring signal, add one `CASE WHEN`
to `recession_score` and bump the denominator in `recession_score_pct`.
