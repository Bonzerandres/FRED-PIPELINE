import io
import os
import duckdb
import pandas as pd
import requests
TARGET_DB = os.environ.get('TARGET_DB', 'my_db')
SCHEMA = os.environ.get('TARGET_SCHEMA', 'fred')
START_DATE = os.environ.get('START_DATE', '1976-01-01')
SERIES = {'T10Y3M': ('10Y minus 3M Treasury Spread', 'Percent', 'Daily', 'Yield Curve', 'down_is_bad'), 'T10Y2Y': ('10Y minus 2Y Treasury Spread', 'Percent', 'Daily', 'Yield Curve', 'down_is_bad'), 'UNRATE': ('Unemployment Rate', 'Percent', 'Monthly', 'Labor', 'up_is_bad'), 'SAHMREALTIME': ('Sahm Rule Recession Indicator (real-time)', 'Percentage Points', 'Monthly', 'Labor', 'up_is_bad'), 'ICSA': ('Initial Jobless Claims', 'Claims', 'Weekly', 'Labor', 'up_is_bad'), 'PAYEMS': ('Total Nonfarm Payrolls', 'Thousands of Persons', 'Monthly', 'Labor', 'down_is_bad'), 'INDPRO': ('Industrial Production Index', 'Index 2017=100', 'Monthly', 'Activity', 'down_is_bad'), 'UMCSENT': ('U. Michigan Consumer Sentiment', 'Index 1966=100', 'Monthly', 'Sentiment', 'down_is_bad'), 'PERMIT': ('New Private Housing Building Permits', 'Thousands of Units', 'Monthly', 'Housing', 'down_is_bad'), 'BAA10Y': ("Moody's Baa minus 10Y Treasury (credit spread)", 'Percent', 'Daily', 'Credit', 'up_is_bad'), 'STLFSI4': ('St. Louis Fed Financial Stress Index', 'Index', 'Weekly', 'Stress', 'up_is_bad'), 'USSLIND': ('Leading Index for the United States', 'Percent', 'Monthly', 'Leading', 'down_is_bad'), 'GDPC1': ('Real Gross Domestic Product', 'Bil. Chained 2017 $', 'Quarterly', 'Activity', 'down_is_bad'), 'USREC': ('NBER Recession Indicator (reference)', '0 or 1', 'Monthly', 'Reference', 'up_is_bad')}

def fetch_series(series_id: str, start_date: str) -> pd.DataFrame:
    api_key = os.environ.get('FRED_API_KEY') or os.environ.get('FRED_FRED_API_KEY')
    if api_key:
        r = requests.get('https://api.stlouisfed.org/fred/series/observations', params={'series_id': series_id, 'api_key': api_key, 'file_type': 'json', 'observation_start': start_date}, timeout=60)
        r.raise_for_status()
        obs = r.json().get('observations', [])
        df = pd.DataFrame(obs, columns=['date', 'value']) if obs else pd.DataFrame(columns=['date', 'value'])
        df = df.rename(columns={'date': 'observation_date'})
    else:
        r = requests.get('https://fred.stlouisfed.org/graph/fredgraph.csv', params={'id': series_id, 'cosd': start_date}, timeout=60)
        r.raise_for_status()
        df = pd.read_csv(io.StringIO(r.text))
        df.columns = ['observation_date', 'value']
    df['series_id'] = series_id
    df['value'] = pd.to_numeric(df['value'].astype(str).replace('.', ''), errors='coerce')
    df['observation_date'] = pd.to_datetime(df['observation_date']).dt.date
    return df.dropna(subset=['value'])[['series_id', 'observation_date', 'value']]
MARTS_SQL = "\n-- Latest reading per indicator (powers the KPI scorecards).\nCREATE OR REPLACE VIEW {db}.{schema}.signals_latest AS\nWITH ranked AS (\n    SELECT series_id, observation_date, value,\n           row_number() OVER (PARTITION BY series_id ORDER BY observation_date DESC) AS rn\n    FROM {db}.{schema}.observations\n)\nSELECT m.series_id, m.title, m.category, m.units, m.frequency, m.direction,\n       r.observation_date AS as_of, r.value AS latest_value\nFROM ranked r\nJOIN {db}.{schema}.series_meta m USING (series_id)\nWHERE r.rn = 1;\n\n-- Daily yield-curve spreads with an inversion flag.\nCREATE OR REPLACE VIEW {db}.{schema}.yield_curve AS\nSELECT observation_date,\n       MAX(CASE WHEN series_id = 'T10Y3M' THEN value END) AS spread_10y3m,\n       MAX(CASE WHEN series_id = 'T10Y2Y' THEN value END) AS spread_10y2y,\n       CASE WHEN MAX(CASE WHEN series_id = 'T10Y3M' THEN value END) < 0\n            THEN 1 ELSE 0 END AS inverted_10y3m\nFROM {db}.{schema}.observations\nWHERE series_id IN ('T10Y3M', 'T10Y2Y')\nGROUP BY observation_date\nORDER BY observation_date;\n\n-- Monthly resample: last observation within each calendar month.\nCREATE OR REPLACE VIEW {db}.{schema}.monthly AS\nSELECT series_id,\n       date_trunc('month', observation_date)::DATE AS month,\n       arg_max(value, observation_date) AS value\nFROM {db}.{schema}.observations\nGROUP BY series_id, date_trunc('month', observation_date);\n\n-- Wide monthly panel with year-over-year transforms used by the score.\nCREATE OR REPLACE VIEW {db}.{schema}.monthly_panel AS\nWITH w AS (\n    SELECT month,\n           MAX(CASE WHEN series_id='T10Y3M' THEN value END) AS t10y3m,\n           MAX(CASE WHEN series_id='UNRATE' THEN value END) AS unrate,\n           MAX(CASE WHEN series_id='SAHMREALTIME' THEN value END) AS sahm,\n           MAX(CASE WHEN series_id='PAYEMS' THEN value END) AS payems,\n           MAX(CASE WHEN series_id='INDPRO' THEN value END) AS indpro,\n           MAX(CASE WHEN series_id='UMCSENT' THEN value END) AS umcsent,\n           MAX(CASE WHEN series_id='PERMIT' THEN value END) AS permit,\n           MAX(CASE WHEN series_id='BAA10Y' THEN value END) AS baa10y,\n           MAX(CASE WHEN series_id='STLFSI4' THEN value END) AS stlfsi,\n           MAX(CASE WHEN series_id='USREC' THEN value END) AS nber_recession\n    FROM {db}.{schema}.monthly\n    GROUP BY month\n)\nSELECT *,\n       payems - LAG(payems, 12) OVER (ORDER BY month) AS payems_yoy,\n       indpro / NULLIF(LAG(indpro, 12) OVER (ORDER BY month), 0) - 1 AS indpro_yoy,\n       permit / NULLIF(LAG(permit, 12) OVER (ORDER BY month), 0) - 1 AS permit_yoy,\n       unrate - MIN(unrate) OVER (ORDER BY month ROWS BETWEEN 12 PRECEDING AND CURRENT ROW) AS unrate_rise_12m\nFROM w;\n\n-- Per-signal binary flags (1 = flashing recessionary).\nCREATE OR REPLACE VIEW {db}.{schema}.recession_score AS\nSELECT month,\n       (CASE WHEN t10y3m < 0 THEN 1 ELSE 0 END) AS f_yield_curve,\n       (CASE WHEN sahm >= 0.50 THEN 1 ELSE 0 END) AS f_sahm,\n       (CASE WHEN unrate_rise_12m >= 0.50 THEN 1 ELSE 0 END) AS f_unemployment,\n       (CASE WHEN payems_yoy < 0 THEN 1 ELSE 0 END) AS f_payrolls,\n       (CASE WHEN indpro_yoy < 0 THEN 1 ELSE 0 END) AS f_industrial,\n       (CASE WHEN permit_yoy < -0.10 THEN 1 ELSE 0 END) AS f_housing,\n       (CASE WHEN baa10y > 2.5 THEN 1 ELSE 0 END) AS f_credit,\n       (CASE WHEN stlfsi > 1.0 THEN 1 ELSE 0 END) AS f_stress,\n       nber_recession\nFROM {db}.{schema}.monthly_panel;\n\n-- Composite 0-100 score = share of the 8 signals currently flashing.\nCREATE OR REPLACE VIEW {db}.{schema}.recession_score_pct AS\nSELECT month,\n       f_yield_curve + f_sahm + f_unemployment + f_payrolls\n         + f_industrial + f_housing + f_credit + f_stress AS signals_flashing,\n       8 AS signals_total,\n       round(100.0 * (f_yield_curve + f_sahm + f_unemployment + f_payrolls\n         + f_industrial + f_housing + f_credit + f_stress) / 8, 1) AS recession_score,\n       nber_recession\nFROM {db}.{schema}.recession_score;\n"

def build_marts(con, db, schema):
    con.execute(MARTS_SQL.format(db=db, schema=schema))

def main():
    con = duckdb.connect('md:')
    con.execute(f'CREATE DATABASE IF NOT EXISTS {TARGET_DB}')
    con.execute(f'CREATE SCHEMA IF NOT EXISTS {TARGET_DB}.{SCHEMA}')
    meta_df = pd.DataFrame([(sid, t, u, f, c, d) for (sid, (t, u, f, c, d)) in SERIES.items()], columns=['series_id', 'title', 'units', 'frequency', 'category', 'direction'])
    con.execute(f'CREATE OR REPLACE TABLE {TARGET_DB}.{SCHEMA}.series_meta AS SELECT * FROM meta_df')
    frames = []
    for sid in SERIES:
        try:
            df = fetch_series(sid, START_DATE)
            print(f"{sid}: {len(df)} rows ({df['observation_date'].min()} -> {df['observation_date'].max()})")
            frames.append(df)
        except Exception as e:
            print(f'{sid}: ERROR {e}')
    all_obs = pd.concat(frames, ignore_index=True)
    con.execute(f'CREATE OR REPLACE TABLE {TARGET_DB}.{SCHEMA}.observations AS SELECT * FROM all_obs')
    n = con.execute(f'SELECT count(*) FROM {TARGET_DB}.{SCHEMA}.observations').fetchone()[0]
    print(f'Loaded {n} total observations across {len(frames)} series')
    build_marts(con, TARGET_DB, SCHEMA)
    print('Marts built: signals_latest, yield_curve, monthly, monthly_panel, recession_score, recession_score_pct')
if __name__ == '__main__':
    main()
