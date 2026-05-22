-- Rank US states by the most recent overall age-adjusted heart disease mortality.
-- Uses a CTE to isolate the latest year per (state, question), then RANK() over states.
WITH overall_only AS (
    SELECT i.*
    FROM indicators i
    JOIN dim_location l USING (location_id)
    WHERE l.is_state = 1
      AND i.strat_category = 'Overall'
      AND i.data_value_type IN ('Age-adjusted Rate', 'Crude Rate', 'Age-adjusted Mean')
),
latest_per_state AS (
    SELECT
        location_id,
        question_id,
        MAX(year_start) AS year_start
    FROM overall_only
    GROUP BY location_id, question_id
),
joined AS (
    SELECT o.*, l.location_desc
    FROM overall_only o
    JOIN latest_per_state lps
      ON o.location_id = lps.location_id
     AND o.question_id = lps.question_id
     AND o.year_start  = lps.year_start
    JOIN dim_location l USING (location_id)
    WHERE o.question_id = 'CVD09'   -- Diseases of the heart mortality
      AND o.data_value IS NOT NULL
)
SELECT
    location_desc                                       AS state,
    year_start                                          AS reporting_year,
    data_value                                          AS rate,
    data_value_unit                                     AS unit,
    RANK() OVER (ORDER BY data_value DESC)              AS worst_to_best_rank,
    PERCENT_RANK() OVER (ORDER BY data_value)           AS percentile
FROM joined
ORDER BY worst_to_best_rank;
