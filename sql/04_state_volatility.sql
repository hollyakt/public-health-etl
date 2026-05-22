-- Which states show the noisiest year-over-year heart disease mortality?
-- Uses STDDEV-like computation via SQRT(AVG(x*x) - AVG(x)*AVG(x)) so this
-- runs on stock SQLite (no aggregate stdev required).
WITH state_series AS (
    SELECT
        l.location_desc                  AS state,
        i.year_start,
        i.data_value
    FROM indicators i
    JOIN dim_location l USING (location_id)
    WHERE l.is_state = 1
      AND i.question_id = 'CVD09'
      AND i.strat_category = 'Overall'
      AND i.data_value IS NOT NULL
      AND i.data_value_type IN ('Age-adjusted Rate', 'Crude Rate')
),
moments AS (
    SELECT
        state,
        COUNT(*)                          AS years,
        AVG(data_value)                   AS mean,
        AVG(data_value * data_value)      AS mean_sq,
        MIN(data_value)                   AS minv,
        MAX(data_value)                   AS maxv
    FROM state_series
    GROUP BY state
    HAVING years >= 3
)
SELECT
    state,
    years,
    ROUND(mean, 2)                                                 AS mean_rate,
    ROUND(maxv - minv, 2)                                          AS range,
    ROUND(
        SQRT(MAX(mean_sq - mean * mean, 0)), 3
    )                                                              AS pop_stddev
FROM moments
ORDER BY pop_stddev DESC
LIMIT 15;
