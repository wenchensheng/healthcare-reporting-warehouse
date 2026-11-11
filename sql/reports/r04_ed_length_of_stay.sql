-- title: ED Length of Stay (arrival to departure)
-- question: How long do patients spend in the Emergency Department, and how much longer do admitted patients board?
-- grain: One row per arrival month per disposition group (Admitted, Discharged).
-- definitions:
--   ED LOS = departure time minus arrival time, in hours.
--   Admitted = disposition Admitted (the patient goes upstairs). Left-without-being-seen visits are excluded.
--   Median and 90th percentile use the nearest-rank method.
-- chart: {"type": "line", "x": "arrival_month", "y": "median_los_hours", "series": "disposition_group", "unit": "hours"}
WITH ed AS (
    SELECT d.year_month,
           CASE WHEN f.disposition = 'Admitted' THEN 'Admitted' ELSE 'Discharged' END AS disposition_group,
           f.los_hours
    FROM fact_encounter f
    JOIN dim_date d ON d.date_key = f.start_date_key
    WHERE f.encounter_type = 'Emergency'
      AND f.disposition <> 'Left Without Being Seen'
), ranked AS (
    SELECT ed.*,
           ROW_NUMBER() OVER (PARTITION BY year_month, disposition_group ORDER BY los_hours) AS rn,
           COUNT(*) OVER (PARTITION BY year_month, disposition_group) AS n
    FROM ed
)
SELECT year_month AS arrival_month,
       disposition_group,
       MAX(n) AS visits,
       ROUND(MIN(CASE WHEN rn >= (n + 1) / 2.0 THEN los_hours END), 1) AS median_los_hours,
       ROUND(MIN(CASE WHEN rn >= 0.9 * n THEN los_hours END), 1) AS p90_los_hours,
       ROUND(AVG(los_hours), 1) AS mean_los_hours
FROM ranked
GROUP BY year_month, disposition_group
ORDER BY year_month, disposition_group;
