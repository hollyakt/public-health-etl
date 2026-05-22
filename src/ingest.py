"""Extract step: pull rows from CDC's Behavioral Risk Factor Surveillance System
Chronic Disease Indicators dataset and load them into `raw_indicators`.

CDC publishes the data through a Socrata API. The dataset resource ID used here
is `hksd-2xuw`; no API token is required for read access.
"""
from __future__ import annotations

import argparse
import time

import requests

from db import connect, init_db

ENDPOINT = "https://data.cdc.gov/resource/hksd-2xuw.json"
COLUMNS = [
    "yearstart", "yearend", "locationabbr", "locationdesc",
    "datasource", "topic", "topicid", "question", "questionid",
    "datavalue", "datavalueunit", "datavaluetype", "datavaluetypeid",
    "lowconfidencelimit", "highconfidencelimit",
    "stratificationcategory1", "stratification1", "locationid",
]


def fetch_page(offset: int, limit: int, topic: str | None,
               min_year: int | None) -> list[dict]:
    where = []
    if topic:
        where.append(f"topic='{topic}'")
    if min_year:
        where.append(f"yearstart>='{min_year}'")
    params = {
        "$limit": limit,
        "$offset": offset,
        "$select": ",".join(COLUMNS),
        "$order": "yearstart, locationid, questionid",
    }
    if where:
        params["$where"] = " AND ".join(where)
    r = requests.get(ENDPOINT, params=params, timeout=60)
    r.raise_for_status()
    return r.json()


def load_raw(rows: list[dict]) -> int:
    if not rows:
        return 0
    placeholders = ",".join("?" for _ in COLUMNS)
    cols = ",".join(COLUMNS)
    sql = f"INSERT INTO raw_indicators ({cols}) VALUES ({placeholders})"
    with connect() as conn:
        conn.executemany(sql, [tuple(r.get(c) for c in COLUMNS) for r in rows])
    return len(rows)


def ingest(topic: str | None = None, min_year: int | None = None,
           limit: int = 5000, max_pages: int = 20, truncate: bool = True) -> int:
    init_db()
    if truncate:
        with connect() as conn:
            conn.execute("DELETE FROM raw_indicators")
    offset = 0
    total = 0
    for page in range(max_pages):
        rows = fetch_page(offset, limit, topic, min_year)
        n = load_raw(rows)
        total += n
        print(f"  page {page + 1}: pulled {n} rows (cumulative {total})")
        if n < limit:
            break
        offset += limit
        time.sleep(0.2)
    return total


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--topic", default="Cardiovascular Disease",
                    help="Filter on the CDC 'topic' field, e.g. 'Diabetes', 'Nutrition, Physical Activity, and Weight Status'. "
                         "Omit (pass empty string) for all topics.")
    ap.add_argument("--min-year", type=int, default=2015)
    ap.add_argument("--limit", type=int, default=5000)
    ap.add_argument("--max-pages", type=int, default=20)
    args = ap.parse_args()
    n = ingest(topic=args.topic or None, min_year=args.min_year,
               limit=args.limit, max_pages=args.max_pages)
    print(f"Done. Loaded {n} raw rows.")


if __name__ == "__main__":
    main()
