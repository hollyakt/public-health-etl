-- Disparity gap: for each indicator and strat category (race, sex, etc.),
-- compute the max-min spread across groups in the most recent year (national).
WITH national_recent AS (
    SELECT i.*
    FROM indicators i
    JOIN dim_location l USING (location_id)
    WHERE l.location_abbr = 'US'
      AND i.data_value IS NOT NULL
      AND i.strat_category <> 'Overall'
      AND i.data_value_type IN ('Age-adjusted Rate', 'Crude Rate', 'Age-adjusted Mean', 'Crude Prevalence', 'Age-adjusted Prevalence')
),
latest AS (
    SELECT question_id, strat_category, MAX(year_start) AS year_start
    FROM national_recent
    GROUP BY question_id, strat_category
),
joined AS (
    SELECT n.*
    FROM national_recent n
    JOIN latest USING (question_id, strat_category, year_start)
)
SELECT
    q.question_id,
    SUBSTR(q.question, 1, 60)                 AS question,
    j.year_start                              AS year,
    j.strat_category                          AS strat_category,
    COUNT(*)                                  AS groups,
    ROUND(MIN(j.data_value), 2)               AS min_value,
    ROUND(MAX(j.data_value), 2)               AS max_value,
    ROUND(MAX(j.data_value) - MIN(j.data_value), 2)            AS gap,
    ROUND(100.0 * (MAX(j.data_value) - MIN(j.data_value))
                / NULLIF(MIN(j.data_value), 0), 1)             AS gap_pct
FROM joined j
JOIN dim_question q USING (question_id)
GROUP BY q.question_id, q.question, j.strat_category, j.year_start
HAVING COUNT(*) >= 2
ORDER BY gap_pct DESC NULLS LAST;
