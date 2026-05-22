"""Transform step: build typed fact + dimension tables from `raw_indicators`.

Idempotent — fully rebuilds the curated tables from the raw layer on each run.
"""
from __future__ import annotations

from db import connect, init_db

STATE_ABBRS = {  # US states/territories whose locationabbr is a 2-letter postal code
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA", "HI", "ID", "IL", "IN",
    "IA", "KS", "KY", "LA", "ME", "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV",
    "NH", "NJ", "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC", "SD", "TN",
    "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY", "DC",
}


REBUILD_LOCATION = """
DELETE FROM dim_location;
INSERT INTO dim_location (location_id, location_abbr, location_desc, is_state)
SELECT
    locationid                              AS location_id,
    MAX(locationabbr)                       AS location_abbr,
    MAX(locationdesc)                       AS location_desc,
    CASE WHEN MAX(locationabbr) IN ({states}) THEN 1 ELSE 0 END AS is_state
FROM raw_indicators
WHERE locationid IS NOT NULL
GROUP BY locationid;
""".format(states=",".join(f"'{s}'" for s in sorted(STATE_ABBRS)))


REBUILD_TOPIC = """
DELETE FROM dim_topic;
INSERT INTO dim_topic (topic_id, topic)
SELECT topicid, MAX(topic) FROM raw_indicators
WHERE topicid IS NOT NULL GROUP BY topicid;
"""

REBUILD_QUESTION = """
DELETE FROM dim_question;
INSERT INTO dim_question (question_id, topic_id, question)
SELECT questionid, MAX(topicid), MAX(question)
FROM raw_indicators
WHERE questionid IS NOT NULL GROUP BY questionid;
"""

REBUILD_FACT = """
DELETE FROM indicators;
INSERT INTO indicators (
    year_start, year_end, location_id, topic_id, question_id,
    data_value, data_value_unit, data_value_type,
    low_ci, high_ci, strat_category, strat_value
)
SELECT
    CAST(yearstart AS INTEGER),
    CAST(yearend   AS INTEGER),
    locationid,
    topicid,
    questionid,
    CASE
        WHEN datavalue IS NULL OR datavalue = '' THEN NULL
        ELSE CAST(datavalue AS REAL)
    END,
    datavalueunit,
    datavaluetype,
    CASE WHEN lowconfidencelimit  IS NULL OR lowconfidencelimit  = '' THEN NULL
         ELSE CAST(lowconfidencelimit  AS REAL) END,
    CASE WHEN highconfidencelimit IS NULL OR highconfidencelimit = '' THEN NULL
         ELSE CAST(highconfidencelimit AS REAL) END,
    COALESCE(NULLIF(stratificationcategory1, ''), 'Overall'),
    COALESCE(NULLIF(stratification1,        ''), 'Overall')
FROM raw_indicators
WHERE yearstart  IS NOT NULL
  AND locationid IS NOT NULL
  AND questionid IS NOT NULL
GROUP BY yearstart, locationid, questionid,
         COALESCE(NULLIF(stratificationcategory1, ''), 'Overall'),
         COALESCE(NULLIF(stratification1,        ''), 'Overall');
"""


def rebuild() -> dict[str, int]:
    init_db()
    counts: dict[str, int] = {}
    with connect() as conn:
        cur = conn.cursor()
        cur.executescript(REBUILD_LOCATION)
        counts["dim_location"] = cur.execute("SELECT COUNT(*) FROM dim_location").fetchone()[0]
        cur.executescript(REBUILD_TOPIC)
        counts["dim_topic"] = cur.execute("SELECT COUNT(*) FROM dim_topic").fetchone()[0]
        cur.executescript(REBUILD_QUESTION)
        counts["dim_question"] = cur.execute("SELECT COUNT(*) FROM dim_question").fetchone()[0]
        cur.executescript(REBUILD_FACT)
        counts["indicators"] = cur.execute("SELECT COUNT(*) FROM indicators").fetchone()[0]
    return counts


if __name__ == "__main__":
    counts = rebuild()
    for table, n in counts.items():
        print(f"  {table}: {n:,} rows")
