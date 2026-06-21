# 📉 FRED Recession Radar

> An end-to-end data engineering pipeline that tracks **8 leading US recession indicators** from the Federal Reserve (FRED), models them into a single **0–100 recession score**, and serves a live dashboard — all on a serverless DuckDB/MotherDuck stack.

**Stack:** FRED (source) → **MotherDuck Flights** (serverless Python ELT) → **DuckDB SQL marts** → **Hex** (visualization & narrative)

---

## 🎯 What it does

Every morning a serverless **MotherDuck Flight** pulls 14 macro time series from FRED, loads them into MotherDuck, and rebuilds a set of SQL views. The headline output is a composite **Recession Score**: the share of 8 independent recession signals currently "flashing red," from 0 to 100.

The score is **back-tested against official NBER recession dates** as ground truth:

| Regime (since 1994) | Avg. recession score | Max |
|---|---|---|
| **NBER recession months** | **71.4 / 100** | 87.5 |
| Expansion months | 14.8 / 100 | 75.0 |

The signal cleanly separates recessions from expansions, peaking at **87.5** in late 2008 and April 2020.

---

## 🧮 The 8 signals

| # | Signal | FRED series | Flashing when… | Why it matters |
|---|--------|-------------|----------------|----------------|
| 1 | Yield curve | `T10Y3M` | 10Y–3M spread < 0 | The single best-known leading indicator; inverts before every modern recession |
| 2 | Sahm Rule | `SAHMREALTIME` | ≥ 0.50 | Real-time rule on unemployment momentum |
| 3 | Unemployment trend | `UNRATE` | rose ≥ 0.5pp off its 12-mo low | Labor-market deterioration |
| 4 | Payrolls | `PAYEMS` | year-over-year change < 0 | Outright job losses |
| 5 | Industrial production | `INDPRO` | YoY < 0 | Goods-economy contraction |
| 6 | Housing | `PERMIT` | building permits YoY < −10% | Rate-sensitive early mover |
| 7 | Credit spread | `BAA10Y` | Baa−10Y > 2.5% | Corporate-credit stress |
| 8 | Financial stress | `STLFSI4` | St. Louis Fed FSI > 1.0 | System-wide financial stress |

Reference series (not scored): `USREC` (NBER recession flag, used for back-testing), `GDPC1`, `ICSA`, `UMCSENT`, `USSLIND`, `T10Y2Y`.

---

## 🏗️ Architecture

```
            ┌─────────────┐
            │    FRED      │  Federal Reserve Economic Data
            │ (14 series)  │  public CSV endpoint — no API key required
            └──────┬───────┘
                   │  HTTPS pull (daily, 11:00 UTC)
                   ▼
        ┌──────────────────────┐
        │  MotherDuck Flight    │  serverless Python ELT on MD compute
        │  fred_ingest_flight   │  (2 vCPU / 16 GB, pinned deps)
        └──────────┬───────────┘
                   │  bulk load
                   ▼
        ┌──────────────────────┐
        │  MotherDuck (DuckDB)  │  my_db.fred
        │  • observations (42k+ rows, tidy)
        │  • series_meta
        │  └─ SQL view marts:
        │     signals_latest · yield_curve · monthly
        │     monthly_panel · recession_score · recession_score_pct
        └──────────┬───────────┘
                   │  SQL
                   ▼
            ┌─────────────┐
            │     Hex      │  interactive dashboard + written explanations
            └─────────────┘
```

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for the design rationale.

---

## 📂 Repository layout

```
fred-recession-radar/
├── flights/
│   ├── fred_ingest_flight.py   # the MotherDuck Flight entrypoint (single file)
│   └── requirements.txt        # pinned deps installed on MD compute
├── sql/
│   └── marts.sql               # canonical DuckDB SQL for the analytical views
├── hex/
│   └── HEX_DASHBOARD.md        # cell-by-cell Hex build spec (SQL + charts + copy)
├── docs/
│   ├── ARCHITECTURE.md
│   └── SETUP.md                # step-by-step deploy guide
├── assets/                     # screenshots for the README / LinkedIn
├── requirements.txt
├── LICENSE
└── README.md
```

---

## 🚀 Quickstart

**You need:** a free [MotherDuck](https://motherduck.com) account. A [FRED API key](https://fred.stlouisfed.org/docs/api/api_key.html) is **optional** — the pipeline defaults to FRED's public CSV download endpoint.

1. **Deploy the flight.** Upload `flights/fred_ingest_flight.py` as a MotherDuck Flight with `flights/requirements.txt`, scheduled `0 11 * * *` (daily, 11:00 UTC).
2. **Run it once** on-demand. It creates `my_db.fred.observations`, `series_meta`, and all marts.
3. *(Optional)* Add your FRED key as a MotherDuck secret named `fred` so the flight uses the official API:
   ```sql
   CREATE SECRET fred IN motherduck (TYPE flights, PARAMS MAP {'FRED_API_KEY': 'your_key'});
   ```
4. **Connect Hex** to MotherDuck and build the dashboard from [`hex/HEX_DASHBOARD.md`](hex/HEX_DASHBOARD.md).

Full walkthrough in [`docs/SETUP.md`](docs/SETUP.md).

---

## 🔎 Sample queries

```sql
-- Today's recession score
SELECT month, recession_score, signals_flashing || '/8 signals' AS flashing
FROM my_db.fred.recession_score_pct
ORDER BY month DESC LIMIT 1;

-- Which signals are currently red?
SELECT * EXCLUDE (nber_recession)
FROM my_db.fred.recession_score
ORDER BY month DESC LIMIT 1;

-- Yield-curve inversion history
SELECT observation_date, spread_10y3m
FROM my_db.fred.yield_curve
WHERE inverted_10y3m = 1 ORDER BY observation_date DESC;
```

---

## 🧠 Engineering notes

- **Serverless ELT** — no Airflow, no servers. The Flight runs on MotherDuck compute and self-installs pinned dependencies, so a run is fully reproducible.
- **Tidy raw, wide marts** — raw data is stored long (`series_id, observation_date, value`) and reshaped into wide analytical panels in SQL, keeping ingestion dumb and transforms declarative.
- **Mixed-frequency handling** — daily, weekly, monthly and quarterly series are resampled to a common monthly grid via `arg_max(value, observation_date)` (last obs in month) before scoring.
- **Idempotent** — every run is `CREATE OR REPLACE`, so re-runs and back-fills are safe.
- **Validated, not vibes** — the composite is scored against NBER ground truth (see table above) rather than asserted.

---

## ⚠️ Disclaimer

This is a data-engineering portfolio project for educational purposes. The recession score is a transparent heuristic, **not** investment advice or an official forecast. Data © Federal Reserve Bank of St. Louis (FRED).
