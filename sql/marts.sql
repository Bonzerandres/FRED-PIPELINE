CREATE OR REPLACE VIEW my_db.fred.signals_latest AS
WITH ranked AS (
    SELECT series_id, observation_date, value,
           row_number() OVER (PARTITION BY series_id ORDER BY observation_date DESC) AS rn
    FROM my_db.fred.observations
)
SELECT m.series_id, m.title, m.category, m.units, m.frequency, m.direction,
       r.observation_date AS as_of, r.value AS latest_value
FROM ranked r
JOIN my_db.fred.series_meta m USING (series_id)
WHERE r.rn = 1;

CREATE OR REPLACE VIEW my_db.fred.yield_curve AS
SELECT observation_date,
       MAX(CASE WHEN series_id = 'T10Y3M' THEN value END) AS spread_10y3m,
       MAX(CASE WHEN series_id = 'T10Y2Y' THEN value END) AS spread_10y2y,
       CASE WHEN MAX(CASE WHEN series_id = 'T10Y3M' THEN value END) < 0
            THEN 1 ELSE 0 END AS inverted_10y3m
FROM my_db.fred.observations
WHERE series_id IN ('T10Y3M', 'T10Y2Y')
GROUP BY observation_date
ORDER BY observation_date;

CREATE OR REPLACE VIEW my_db.fred.monthly AS
SELECT series_id,
       date_trunc('month', observation_date)::DATE AS month,
       arg_max(value, observation_date) AS value
FROM my_db.fred.observations
GROUP BY series_id, date_trunc('month', observation_date);

CREATE OR REPLACE VIEW my_db.fred.monthly_panel AS
WITH w AS (
    SELECT month,
           MAX(CASE WHEN series_id='T10Y3M' THEN value END) AS t10y3m,
           MAX(CASE WHEN series_id='UNRATE' THEN value END) AS unrate,
           MAX(CASE WHEN series_id='SAHMREALTIME' THEN value END) AS sahm,
           MAX(CASE WHEN series_id='PAYEMS' THEN value END) AS payems,
           MAX(CASE WHEN series_id='INDPRO' THEN value END) AS indpro,
           MAX(CASE WHEN series_id='UMCSENT' THEN value END) AS umcsent,
           MAX(CASE WHEN series_id='PERMIT' THEN value END) AS permit,
           MAX(CASE WHEN series_id='BAA10Y' THEN value END) AS baa10y,
           MAX(CASE WHEN series_id='STLFSI4' THEN value END) AS stlfsi,
           MAX(CASE WHEN series_id='USREC' THEN value END) AS nber_recession
    FROM my_db.fred.monthly
    GROUP BY month
)
SELECT *,
       payems - LAG(payems, 12) OVER (ORDER BY month) AS payems_yoy,
       indpro / NULLIF(LAG(indpro, 12) OVER (ORDER BY month), 0) - 1 AS indpro_yoy,
       permit / NULLIF(LAG(permit, 12) OVER (ORDER BY month), 0) - 1 AS permit_yoy,
       unrate - MIN(unrate) OVER (ORDER BY month ROWS BETWEEN 12 PRECEDING AND CURRENT ROW) AS unrate_rise_12m
FROM w;

CREATE OR REPLACE VIEW my_db.fred.recession_score AS
SELECT month,
       (CASE WHEN t10y3m < 0           THEN 1 ELSE 0 END) AS f_yield_curve,
       (CASE WHEN sahm >= 0.50         THEN 1 ELSE 0 END) AS f_sahm,
       (CASE WHEN unrate_rise_12m>=0.50 THEN 1 ELSE 0 END) AS f_unemployment,
       (CASE WHEN payems_yoy < 0       THEN 1 ELSE 0 END) AS f_payrolls,
       (CASE WHEN indpro_yoy < 0       THEN 1 ELSE 0 END) AS f_industrial,
       (CASE WHEN permit_yoy < -0.10   THEN 1 ELSE 0 END) AS f_housing,
       (CASE WHEN baa10y > 2.5         THEN 1 ELSE 0 END) AS f_credit,
       (CASE WHEN stlfsi > 1.0         THEN 1 ELSE 0 END) AS f_stress,
       nber_recession
FROM my_db.fred.monthly_panel;

CREATE OR REPLACE VIEW my_db.fred.recession_score_pct AS
SELECT month,
       f_yield_curve + f_sahm + f_unemployment + f_payrolls
         + f_industrial + f_housing + f_credit + f_stress AS signals_flashing,
       8 AS signals_total,
       round(100.0 * (f_yield_curve + f_sahm + f_unemployment + f_payrolls
         + f_industrial + f_housing + f_credit + f_stress) / 8, 1) AS recession_score,
       nber_recession
FROM my_db.fred.recession_score;
