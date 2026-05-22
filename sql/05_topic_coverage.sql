-- Coverage summary: for each indicator, how many state-years of data do we have,
-- what fraction are non-null, and which year window do they cover?
SELECT
    q.question_id,
    SUBSTR(q.question, 1, 70)                                       AS question,
    COUNT(*)                                                        AS state_year_rows,
    SUM(CASE WHEN i.data_value IS NULL THEN 1 ELSE 0 END)           AS null_values,
    ROUND(
        100.0 * SUM(CASE WHEN i.data_value IS NULL THEN 0 ELSE 1 END) / COUNT(*), 1
    )                                                               AS non_null_pct,
    MIN(i.year_start)                                               AS earliest_year,
    MAX(i.year_start)                                               AS latest_year
FROM indicators i
JOIN dim_question q USING (question_id)
JOIN dim_location l USING (location_id)
WHERE l.is_state = 1
  AND i.strat_category = 'Overall'
GROUP BY q.question_id, q.question
ORDER BY non_null_pct DESC, state_year_rows DESC;
