# Public Health ETL — CDC Chronic Disease Indicators

A small but complete extract → transform → analyze pipeline over CDC's *Behavioral Risk Factor Surveillance System (BRFSS) Chronic Disease Indicators* dataset.

Built to demonstrate the workflow an analyst/data-engineer would actually use:
- pull from a public API,
- separate **raw** and **curated** layers in the warehouse,
- write the curated layer through SQL CTEs + window functions,
- expose the data both interactively (notebook) and as a scheduled job (Airflow DAG).

## Architecture

```
                CDC Socrata API (data.cdc.gov)
                          │
                          ▼
              ┌──────────────────────┐
              │   src/ingest.py      │   E  — paged pulls into raw_indicators
              └──────────┬───────────┘
                         │
                         ▼
              ┌──────────────────────┐
              │  raw_indicators      │   untyped, append-friendly
              └──────────┬───────────┘
                         │
              src/transform.py       T  — typed cast, dedup,
                         │              conformed dimensions
                         ▼
   ┌──────────────────┬──────────────────┬──────────────────┐
   │  dim_location    │  dim_topic       │  dim_question    │
   └──────────────────┴──────────────────┴──────────────────┘
                         │
                         ▼
              ┌──────────────────────┐
              │     indicators       │   curated fact table
              └──────────┬───────────┘
                         │
              sql/*.sql  │  CTEs · RANK · LAG · AVG OVER · self-joins
                         ▼
                  Notebook · Streamlit · downstream consumers
```

DAG file: [dags/cdi_pipeline.py](dags/cdi_pipeline.py). It re-uses the same `ingest()` / `rebuild()` functions used by the CLI scripts so the scheduled and ad-hoc paths can't drift.

## Quickstart

```bash
pip install -r requirements.txt

# Extract — pulls cardiovascular indicators since 2015 (~30k raw rows).
python src/ingest.py --topic "Cardiovascular Disease" --min-year 2015

# Transform — populates dim_* and the indicators fact table.
python src/transform.py

# Inspect.
sqlite3 -header -column data/cdi.db < sql/01_state_ranking.sql

# Explore.
jupyter notebook notebooks/analysis.ipynb
```

Change `--topic` to point the pipeline at a different CDI domain ("Diabetes", "Nutrition, Physical Activity, and Weight Status", "Tobacco", etc.) — the rest of the pipeline is topic-agnostic.

## Schema

| Layer    | Table              | Notes                                                  |
| -------- | ------------------ | ------------------------------------------------------ |
| raw      | `raw_indicators`   | One row per API row, all `TEXT`, append-friendly.       |
| curated  | `dim_location`     | location_id PK · abbr · description · `is_state` flag. |
| curated  | `dim_topic`        | topic_id PK · topic name.                              |
| curated  | `dim_question`     | question_id PK · topic_id FK · question text.          |
| curated  | `indicators`       | typed fact, PK = (year, location, question, strat).    |

Full DDL: [src/db.py](src/db.py).

## SQL queries (the actual deliverable)

| File                                              | Question                                                                 | Techniques used                       |
| ------------------------------------------------- | ------------------------------------------------------------------------ | ------------------------------------- |
| [01_state_ranking.sql](sql/01_state_ranking.sql)             | Which states have the worst heart-disease mortality? Latest year only.   | CTE, `RANK`, `PERCENT_RANK`           |
| [02_trend_year_over_year.sql](sql/02_trend_year_over_year.sql) | National trend per indicator, with trailing 3-year average and YoY Δ.   | `AVG ... OVER (ROWS BETWEEN)`, `LAG`  |
| [03_disparities_by_strat.sql](sql/03_disparities_by_strat.sql) | Race / sex / age gap for each indicator (max − min across groups).      | nested CTEs, `MAX/MIN`, `HAVING`      |
| [04_state_volatility.sql](sql/04_state_volatility.sql)         | Which states have the noisiest year-over-year heart-disease rates?      | manual `SQRT(E[x²] − E[x]²)` for stdev |
| [05_topic_coverage.sql](sql/05_topic_coverage.sql)             | Per-question data coverage and non-null fraction across state-years.    | aggregation, `CASE`-conditional sum   |

Sample output (heart-disease mortality, most recent year, rate-based):

| state         | year | rate (per 100k) | rank |
| ------------- | ---- | --------------- | ---- |
| Oklahoma      | 2021 | 305.0           | 1    |
| Alabama       | 2020 | 299.5           | 2    |
| West Virginia | 2020 | 287.0           | 3    |
| Michigan      | 2021 | 265.3           | 4    |
| Missouri      | 2020 | 259.0           | 5    |

## Airflow

[dags/cdi_pipeline.py](dags/cdi_pipeline.py) declares the production schedule (`@daily`) and wires together four tasks:

```
ingest  →  transform  →  quality_check  →  export_csv
```

The DAG file is intentionally importable even without Airflow installed — the import fails gracefully so `python -m py_compile dags/cdi_pipeline.py` succeeds. Drop it into your `dags_folder` on a running Airflow instance and it registers as `cdi_pipeline`.

## Design notes

- **Raw / curated split.** The raw layer is intentionally schema-on-read — CDC occasionally adds fields, and a typed insert is too brittle for that. Casting and validation live in `src/transform.py`.
- **Idempotent.** `transform.rebuild()` truncates the curated tables before re-populating, so the same input always yields the same output.
- **No API key needed.** The Socrata endpoint allows anonymous reads at modest QPS; for higher volumes set a `X-App-Token` header.
- **Why SQLite.** Keeps the repo trivial to run. Every query in `sql/` uses standard windowing syntax that is portable to Postgres / BigQuery with at most cosmetic changes.

## Repo layout

```
public-health-etl/
├── src/
│   ├── ingest.py      # E — paged Socrata pulls → raw_indicators
│   ├── transform.py   # T — typed, deduped fact + dims
│   └── db.py          # schema + connection helpers
├── sql/               # 5 analytical scripts (CTEs, window fns)
├── dags/
│   └── cdi_pipeline.py
├── notebooks/
│   └── analysis.ipynb
├── data/              # SQLite DB lives here (gitignored)
└── requirements.txt
```
