-- title: No-Show Rate by Clinic and Visit Modality
-- question: Which clinics and visit types lose the most appointment slots to no-shows?
-- grain: One row per clinic per care modality (in person, video, audio), appointments dated 2024-2025.
-- definitions:
--   No-show rate = no-shows / (completed + no-shows). Cancelled appointments are excluded from the denominator because the slot could be rebooked.
--   Modality comes from the scheduled appointment, not the final encounter.
-- chart: {"type": "bar", "x": "department_name", "y": "no_show_rate_pct", "series": "care_modality", "unit": "%"}
SELECT dd.department_name,
       a.care_modality,
       SUM(a.is_completed + a.is_no_show) AS kept_or_missed,
       SUM(a.is_no_show) AS no_shows,
       ROUND(100.0 * SUM(a.is_no_show) / SUM(a.is_completed + a.is_no_show), 1) AS no_show_rate_pct,
       ROUND(AVG(CASE WHEN a.is_no_show = 1 THEN a.lead_days END), 1) AS avg_lead_days_no_shows,
       ROUND(AVG(CASE WHEN a.is_completed = 1 THEN a.lead_days END), 1) AS avg_lead_days_completed
FROM fact_appointment a
JOIN dim_department dd ON dd.department_key = a.department_key
WHERE a.is_cancelled = 0
GROUP BY dd.department_name, a.care_modality
ORDER BY dd.department_name, CASE a.care_modality WHEN 'in_person' THEN 1 WHEN 'video' THEN 2 ELSE 3 END;
