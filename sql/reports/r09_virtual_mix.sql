-- title: Virtual vs In-Person Visit Mix
-- question: How much ambulatory care is delivered by video or audio, and which clinics rely on it most?
-- grain: One row per clinic per half-year (completed visits).
-- definitions:
--   Completed visits only. Virtual = encounter_type Virtual (video or audio). In person = encounter_type Outpatient.
--   Shares are percentages of the clinic's completed visits in the period.
-- chart: {"type": "bar", "x": "department_name", "y": ["in_person_pct", "video_pct", "audio_pct"], "stacked": true, "unit": "%", "filter": {"half_year": "2025-H2"}}
SELECT dd.department_name,
       strftime('%Y', f.start_dttm) || '-H' || (CASE WHEN CAST(strftime('%m', f.start_dttm) AS INTEGER) <= 6 THEN 1 ELSE 2 END) AS half_year,
       COUNT(*) AS completed_visits,
       ROUND(100.0 * AVG(f.care_modality = 'in_person'), 1) AS in_person_pct,
       ROUND(100.0 * AVG(f.care_modality = 'video'), 1) AS video_pct,
       ROUND(100.0 * AVG(f.care_modality = 'audio'), 1) AS audio_pct,
       ROUND(100.0 * AVG(f.encounter_type = 'Virtual'), 1) AS virtual_pct
FROM fact_encounter f
JOIN dim_department dd ON dd.department_key = f.department_key
WHERE f.encounter_type IN ('Outpatient', 'Virtual')
GROUP BY dd.department_name, half_year
ORDER BY dd.department_name, half_year;
