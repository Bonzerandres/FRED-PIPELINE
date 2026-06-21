# LinkedIn post — FRED Recession Radar

> Two versions below. Pick one, drop in your repo + dashboard links, and attach a
> screenshot of the Hex hero chart (the score-vs-NBER-recessions line).

---

## Version A — the "I shipped a thing" post (recommended)

I built a data pipeline that scores how close the US economy is to recession — and back-tested it against every recession since 1994. 📉

**The idea:** instead of arguing about one indicator, track 8 of them and ask "how many are flashing red right now?"

**The stack — fully serverless:**
🦆 FRED → MotherDuck Flights (scheduled Python ELT, no servers)
🦆 DuckDB SQL marts for all the modeling
📊 Hex for the dashboard + written explanations

Every morning a MotherDuck Flight pulls 14 Federal Reserve series, loads 42,000+ observations into MotherDuck, and rebuilds the SQL views that compute a single 0–100 "recession score."

**Does it actually work?** I scored it against official NBER recession dates — data the model never sees:
• During recessions, it averages **71 / 100**
• During expansions, **15 / 100**
• It peaked at 87 in late 2008 and April 2020

Clean separation. No ML black box — just transparent, reproducible SQL you can audit line by line.

The 8 signals: yield curve, Sahm rule, unemployment trend, payrolls, industrial production, housing permits, credit spreads, and financial stress.

Code, SQL, and the full build guide are on GitHub 👇
[your repo link]
Live dashboard 👇
[your Hex link]

What signal would you add as #9?

#DataEngineering #Analytics #DuckDB #MotherDuck #Hex #FRED #SQL #Economics

---

## Version B — the "here's what I learned" post

Most "is a recession coming?" takes pick one chart and run with it. I wanted to do it like a data engineer instead. 🧵

So I built **Recession Radar**: a serverless pipeline that turns 8 Federal Reserve indicators into one honest, back-tested score.

A few engineering decisions I'm happy with:

1️⃣ **Serverless ELT with MotherDuck Flights** — a scheduled Python job that runs *next to* the warehouse. No Airflow, no infra to babysit, dependencies pinned for reproducibility.

2️⃣ **Tidy raw, wide marts** — store everything long (`series_id, date, value`), reshape in DuckDB SQL. Adding a new indicator is a one-line change.

3️⃣ **Mixed frequencies, one grid** — daily, weekly, monthly and quarterly series resampled to a monthly panel with `arg_max(value, date)` before scoring.

4️⃣ **Validated, not vibes** — the NBER recession flag is kept *out* of the model and used only as ground truth. Result: avg score of 71/100 in recessions vs 15/100 in expansions.

Stack: FRED → MotherDuck (DuckDB) → Hex. All SQL, no black box.

Repo + dashboard in the comments. Happy to talk shop about any of it.

#DataEngineering #DuckDB #MotherDuck #Hex #Analytics #SQL #FRED
