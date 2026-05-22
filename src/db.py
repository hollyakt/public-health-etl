"""SQLite schema for the BRFSS Chronic Disease Indicators pipeline.

Two layers:
  - `raw_indicators`         : whatever the CDC API returned, untyped.
  - `indicators`             : cleaned, typed, deduped fact table.
  - `dim_location`, `dim_topic`, `dim_question` : conformed dimensions.
"""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path

DB_PATH = Path(__file__).resolve().parents[1] / "data" / "cdi.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS raw_indicators (
    yearstart                  TEXT,
    yearend                    TEXT,
    locationabbr               TEXT,
    locationdesc               TEXT,
    datasource                 TEXT,
    topic                      TEXT,
    topicid                    TEXT,
    question                   TEXT,
    questionid                 TEXT,
    datavalue                  TEXT,
    datavalueunit              TEXT,
    datavaluetype              TEXT,
    datavaluetypeid            TEXT,
    lowconfidencelimit         TEXT,
    highconfidencelimit        TEXT,
    stratificationcategory1    TEXT,
    stratification1            TEXT,
    locationid                 TEXT,
    ingested_at                TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS dim_location (
    location_id     TEXT PRIMARY KEY,
    location_abbr   TEXT,
    location_desc   TEXT,
    is_state        INTEGER
);

CREATE TABLE IF NOT EXISTS dim_topic (
    topic_id        TEXT PRIMARY KEY,
    topic           TEXT
);

CREATE TABLE IF NOT EXISTS dim_question (
    question_id     TEXT PRIMARY KEY,
    topic_id        TEXT,
    question        TEXT,
    FOREIGN KEY (topic_id) REFERENCES dim_topic(topic_id)
);

CREATE TABLE IF NOT EXISTS indicators (
    year_start          INTEGER NOT NULL,
    year_end            INTEGER,
    location_id         TEXT NOT NULL,
    topic_id            TEXT NOT NULL,
    question_id         TEXT NOT NULL,
    data_value          REAL,
    data_value_unit     TEXT,
    data_value_type     TEXT,
    low_ci              REAL,
    high_ci             REAL,
    strat_category      TEXT NOT NULL,
    strat_value         TEXT NOT NULL,
    PRIMARY KEY (year_start, location_id, question_id, strat_category, strat_value),
    FOREIGN KEY (location_id) REFERENCES dim_location(location_id),
    FOREIGN KEY (topic_id) REFERENCES dim_topic(topic_id),
    FOREIGN KEY (question_id) REFERENCES dim_question(question_id)
);

CREATE INDEX IF NOT EXISTS ix_ind_year       ON indicators(year_start);
CREATE INDEX IF NOT EXISTS ix_ind_question   ON indicators(question_id);
CREATE INDEX IF NOT EXISTS ix_ind_location   ON indicators(location_id);
CREATE INDEX IF NOT EXISTS ix_ind_strat      ON indicators(strat_category, strat_value);
"""


def init_db(path: Path = DB_PATH) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path) as conn:
        conn.executescript(SCHEMA)
    return path


@contextmanager
def connect(path: Path = DB_PATH):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


if __name__ == "__main__":
    print("Initialized", init_db())
