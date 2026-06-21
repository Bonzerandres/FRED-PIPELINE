# Setup & Deploy Guide

## Prerequisites
- A free **MotherDuck** account (https://motherduck.com).
- *(Optional)* A **FRED API key** (https://fred.stlouisfed.org/docs/api/api_key.html).
  Not required — the pipeline falls back to FRED's public CSV endpoint.
- A **Hex** account (https://hex.tech) for the dashboard.

## 1. Create the Flight
In the MotherDuck UI → **Flights** → New Flight:
- **Source:** paste `flights/fred_ingest_flight.py`.
- **requirements.txt:** paste `flights/requirements.txt`.
- **Schedule:** `0 11 * * *` (daily, 11:00 UTC — after FRED's morning updates).
- **Access token:** leave default (the flight writes to `my_db`).

> Prefer code/MCP? The same flight can be created programmatically via the MotherDuck
> MCP `create_flight` tool — that's how this repo was built.

## 2. Run it once
Trigger an on-demand run. Expected log tail:
```
Loaded 42000+ total observations across 14 series
Marts built: signals_latest, yield_curve, monthly, monthly_panel, recession_score, recession_score_pct
```
Verify:
```sql
SELECT count(*) FROM my_db.fred.observations;
SELECT * FROM my_db.fred.recession_score_pct ORDER BY month DESC LIMIT 1;
```

## 3. (Optional) Use the official FRED API
Create a secret and attach it to the flight as `fred`:
```sql
CREATE SECRET fred IN motherduck (
  TYPE flights,
  PARAMS MAP {'FRED_API_KEY': 'your_32_char_key'}
);
```
The flight reads `FRED_FRED_API_KEY` automatically and switches to the JSON API.

## 4. Build the Hex dashboard
Open the published Hex app:
[Recession Radar by Andres Del Orbe](https://app.hex.tech/019a4fe5-4312-7005-9a55-4aa99649edea/app/Recession-Radar-by-ANDRES-DEL-ORBE-033cJi2OIzONdhz7KphR0C/latest#what-this-number-means).

## Troubleshooting
| Symptom | Fix |
|---|---|
| Flight `FAILED` on `duckdb.connect` | Pin `duckdb==1.5.2` in requirements (MD compatibility). |
| A series returns 0 rows | FRED may have renamed/discontinued it — check the series page on fred.stlouisfed.org. |
| Score is NULL for old months | Some series start later (e.g. `STLFSI4` in 1994); expected. |
