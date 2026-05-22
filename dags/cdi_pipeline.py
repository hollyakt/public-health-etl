"""Airflow DAG for the BRFSS Chronic Disease Indicators pipeline.

Schedules a daily ingest → transform → quality-check → publish sequence.
This file is intentionally importable without Airflow installed: the
`try/except` block lets `python -m py_compile dags/cdi_pipeline.py` pass
even if Airflow isn't on the local Python path. With Airflow on the
PYTHONPATH the DAG registers as `cdi_pipeline`.

Tasks call the same functions used by the CLI scripts in src/, so the
DAG and the manual `python src/ingest.py && python src/transform.py`
flow stay in lockstep.
"""
from __future__ import annotations

import sys
from datetime import datetime, timedelta
from pathlib import Path

# Make src/ importable whether run by Airflow or as a standalone script.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

try:
    from airflow import DAG
    from airflow.operators.python import PythonOperator
except ImportError:    # Airflow not installed locally — define stubs.
    DAG = None         # type: ignore[assignment]
    PythonOperator = None   # type: ignore[assignment]


# ----- task callables ------------------------------------------------------- #

def task_ingest(**ctx) -> int:
    from ingest import ingest as run_ingest
    return run_ingest(topic="Cardiovascular Disease", min_year=2015,
                      limit=5000, max_pages=20)


def task_transform(**ctx) -> dict[str, int]:
    from transform import rebuild
    return rebuild()


def task_quality_check(**ctx) -> None:
    """Fail the pipeline if the fact table is suspiciously small or empty."""
    from db import connect
    with connect() as conn:
        n = conn.execute("SELECT COUNT(*) FROM indicators").fetchone()[0]
    if n < 1000:
        raise ValueError(f"indicators row count {n} below threshold (1000)")


def task_export_csv(**ctx) -> str:
    """Materialize the curated fact table as a downstream-friendly CSV."""
    import pandas as pd
    from db import connect
    out = Path(__file__).resolve().parents[1] / "data" / "indicators.csv"
    with connect() as conn:
        df = pd.read_sql("SELECT * FROM indicators", conn)
    df.to_csv(out, index=False)
    return str(out)


# ----- DAG definition ------------------------------------------------------- #

DEFAULT_ARGS = {
    "owner": "data-platform",
    "depends_on_past": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=10),
}

if DAG is not None:
    with DAG(
        dag_id="cdi_pipeline",
        description="BRFSS Chronic Disease Indicators: extract → transform → check → export",
        start_date=datetime(2024, 1, 1),
        schedule="@daily",
        catchup=False,
        default_args=DEFAULT_ARGS,
        tags=["public-health", "cdc", "etl"],
    ) as dag:
        ingest = PythonOperator(task_id="ingest", python_callable=task_ingest)
        transform = PythonOperator(task_id="transform", python_callable=task_transform)
        quality = PythonOperator(task_id="quality_check", python_callable=task_quality_check)
        export = PythonOperator(task_id="export_csv", python_callable=task_export_csv)

        ingest >> transform >> quality >> export
