-- title: Inpatient Midnight Census and Occupancy (ADT style)
-- question: How full is each inpatient unit, and how many admissions and discharges does it handle?
-- grain: One row per inpatient unit per month (2024-2025).
-- definitions:
--   Midnight census for a day = patients in a bed on that unit at 23:59 (admitted on or before the day, not yet discharged).
--   Occupancy = average midnight census / staffed beds.
--   Peak census = highest single-night census in the month. Over 100% means the unit was over its staffed beds that night.
--   Admissions and discharges are counted on the unit where the stay is recorded (no intra-stay transfers in this model).
-- chart: {"type": "line", "x": "census_month", "y": "occupancy_pct", "series": "unit_name", "unit": "%"}
WITH nights AS (
    SELECT d.full_date, d.year_month, f.department_key, COUNT(f.encounter_key) AS census
    FROM dim_date d
    JOIN fact_encounter f
      ON f.encounter_type = 'Inpatient'
     AND date(f.start_dttm) <= d.full_date
     AND (f.end_dttm IS NULL OR date(f.end_dttm) > d.full_date)
    WHERE d.full_date BETWEEN '2024-01-01' AND '2025-12-31'
    GROUP BY d.full_date, d.year_month, f.department_key
), days AS (
    SELECT dd.department_key, d.full_date, d.year_month
    FROM dim_department dd CROSS JOIN dim_date d
    WHERE dd.care_setting = 'Inpatient Unit' AND d.full_date BETWEEN '2024-01-01' AND '2025-12-31'
), filled AS (
    SELECT days.department_key, days.year_month, COALESCE(n.census, 0) AS census
    FROM days LEFT JOIN nights n ON n.department_key = days.department_key AND n.full_date = days.full_date
), adt AS (
    SELECT department_key, strftime('%Y-%m', start_dttm) AS ym, COUNT(*) AS admissions FROM fact_encounter
    WHERE encounter_type = 'Inpatient' GROUP BY 1, 2
), dis AS (
    SELECT department_key, strftime('%Y-%m', end_dttm) AS ym, COUNT(*) AS discharges FROM fact_encounter
    WHERE encounter_type = 'Inpatient' AND end_dttm IS NOT NULL GROUP BY 1, 2
)
SELECT dd.department_name AS unit_name, f.year_month AS census_month, dd.staffed_beds,
       ROUND(AVG(f.census), 1) AS avg_midnight_census,
       MAX(f.census) AS peak_census,
       ROUND(100.0 * AVG(f.census) / dd.staffed_beds, 1) AS occupancy_pct,
       SUM(f.census > dd.staffed_beds) AS nights_over_capacity,
       COALESCE(a.admissions, 0) AS admissions,
       COALESCE(x.discharges, 0) AS discharges
FROM filled f
JOIN dim_department dd ON dd.department_key = f.department_key
LEFT JOIN adt a ON a.department_key = f.department_key AND a.ym = f.year_month
LEFT JOIN dis x ON x.department_key = f.department_key AND x.ym = f.year_month
GROUP BY dd.department_name, f.year_month
ORDER BY dd.department_name, f.year_month;
