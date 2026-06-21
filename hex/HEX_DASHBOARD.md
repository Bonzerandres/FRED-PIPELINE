# Hex Dashboard Build Spec — "Recession Radar"

A cell-by-cell guide to building the published Hex app on top of the MotherDuck marts.
Each **SQL cell** runs against the MotherDuck connection (`my_db`). Each **Chart cell**
references the dataframe a SQL cell returns. **Markdown cells** carry the narrative.

> Layout: build in the **Logic view**, then arrange tiles in the **App builder**.
> Suggested theme: dark, accent `#E4572E` (alert red) + `#2E86AB` (calm blue).

---

## 🎛️ Header — Markdown cell `md_title`
```markdown
# 📉 Recession Radar
### How close is the US economy to recession — right now?
Eight independent signals from the Federal Reserve, scored 0–100 and back-tested
against official NBER recession dates. Updated daily via a serverless MotherDuck pipeline.
```

---

## 1. Headline score — SQL `q_score_now`
```sql
SELECT month, recession_score, signals_flashing
FROM my_db.fred.recession_score_pct
ORDER BY month DESC
LIMIT 1;
```
**Display:** a **Single Value / KPI** tile.
- Value: `recession_score` (suffix ` / 100`)
- Conditional color: green < 25, amber 25–50, orange 50–75, red ≥ 75.
- Caption: `{{signals_flashing}} of 8 signals flashing`.

### Markdown `md_score_explainer`
```markdown
**How to read it.** The score is the share of 8 recession signals currently
triggered. Historically it averages **71** during recessions and **15** during
expansions — so think of ~50+ as a genuine warning zone, not just noise.
```

---

## 2. The signal board — SQL `q_signals_now`
```sql
WITH s AS (
  SELECT * FROM my_db.fred.recession_score ORDER BY month DESC LIMIT 1
)
UNPIVOT s
ON f_yield_curve, f_sahm, f_unemployment, f_payrolls,
   f_industrial, f_housing, f_credit, f_stress
INTO NAME signal VALUE flashing;
```
**Display:** a **Grid / table** or a row of 8 status chips.
Map `signal` → friendly label and show 🔴 when `flashing = 1`, 🟢 when `0`:

| code | label |
|---|---|
| f_yield_curve | Yield Curve |
| f_sahm | Sahm Rule |
| f_unemployment | Unemployment |
| f_payrolls | Payrolls |
| f_industrial | Industrial Prod. |
| f_housing | Housing Permits |
| f_credit | Credit Spread |
| f_stress | Financial Stress |

---

## 3. Score through history (the money chart) — SQL `q_score_history`
```sql
SELECT month, recession_score, nber_recession
FROM my_db.fred.recession_score_pct
WHERE month >= DATE '1994-01-01'
ORDER BY month;
```
**Display:** **Line chart**, `month` on X, `recession_score` on Y (0–100).
- Add shaded bands where `nber_recession = 1` (official recessions) — use an area
  series scaled to 100 with low opacity, or Hex's reference-band feature.
- The story: the blue line spikes into the grey recession bands every time. 🔥

### Markdown `md_validation`
```markdown
**Does it work?** Grey bands are official NBER recessions — data the model never
sees. The score climbs into every one of them and sits low in between. That's the
whole pitch: a transparent, reproducible signal validated against ground truth.
```

---

## 4. Yield curve — SQL `q_yield_curve`
```sql
SELECT observation_date, spread_10y3m
FROM my_db.fred.yield_curve
WHERE observation_date >= DATE '2000-01-01'
ORDER BY observation_date;
```
**Display:** Line chart with a **reference line at 0**. Color the area below zero red.
Caption: "Below zero = inverted = the bond market pricing in cuts/recession."

---

## 5. Labor market — SQL `q_labor`
```sql
SELECT month, unrate, sahm
FROM my_db.fred.monthly_panel
WHERE month >= DATE '2015-01-01'
ORDER BY month;
```
**Display:** Dual-axis line chart (unemployment % left, Sahm pts right) with a
reference line at Sahm = 0.50.

---

## 6. Credit & financial stress — SQL `q_stress`
```sql
SELECT month, baa10y, stlfsi
FROM my_db.fred.monthly_panel
WHERE month >= DATE '2005-01-01'
ORDER BY month;
```
**Display:** Two small line charts side by side, each with its threshold reference line
(`baa10y` > 2.5, `stlfsi` > 1.0).

---

## 7. Indicator scorecard — SQL `q_scorecard`
```sql
SELECT title, category, as_of, latest_value, units
FROM my_db.fred.signals_latest
ORDER BY category, title;
```
**Display:** a clean **table** tile — "every series, latest reading, as of when."
Good proof that the data is fresh and complete.

---

## 8. Footer — Markdown `md_footer`
```markdown
**Pipeline:** FRED → MotherDuck Flight (daily) → DuckDB SQL marts → Hex.
**Source:** Federal Reserve Economic Data (FRED). Educational project — not investment advice.
[GitHub repo →](https://github.com/your-handle/fred-recession-radar)
```

---

## App layout (top → bottom)
1. `md_title`
2. Row: `q_score_now` KPI  |  `md_score_explainer`
3. `q_signals_now` signal board (8 chips)
4. `q_score_history` — full-width hero chart  +  `md_validation`
5. Row: `q_yield_curve`  |  `q_labor`
6. Row: `q_stress` (credit)  |  `q_stress` (FSI)
7. `q_scorecard` table
8. `md_footer`

**Publish** → screenshot the hero chart + KPI into `../assets/` for the README and LinkedIn.
