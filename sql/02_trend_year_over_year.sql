-- National year-over-year trend for each cardiovascular indicator,
-- with a 3-year trailing average using a window frame.
WITH national AS (
    SELECT i.*
    FROM indicators i
    JOIN dim_location l USING (location_id)
    WHERE l.location_abbr = 'US'
      AND i.strat_category = 'Overall'
      AND i.data_value IS NOT NULL
)
SELECT
    q.question_id,
    SUBSTR(q.question, 1, 60) AS question,
    n.year_start              AS year,
    n.data_value              AS value,
    n.data_value_unit         AS unit,
    ROUND(
        AVG(n.data_value) OVER (
            PARTITION BY q.question_id
            ORDER BY n.year_start
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ), 2
    )                         AS trailing_3y_avg,
    ROUND(
        n.data_value - LAG(n.data_value) OVER (
            PARTITION BY q.question_id ORDER BY n.year_start
        ), 2
    )                         AS yoy_change
FROM national n
JOIN dim_question q USING (question_id)
ORDER BY q.question_id, n.year_start;
