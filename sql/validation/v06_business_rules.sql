-- check: Business-rule sanity
-- Rules: no negative lengths of stay; completed appointments link to an encounter; no-shows do not;
-- unknown-member usage stays below 0.1% of each fact.
SELECT 'negative length of stay' AS rule_name, COUNT(*) AS n FROM fact_encounter WHERE los_hours < 0 HAVING COUNT(*) > 0
UNION ALL SELECT 'completed appointment without encounter', COUNT(*) FROM fact_appointment WHERE is_completed = 1 AND encounter_key IS NULL HAVING COUNT(*) > 0
UNION ALL SELECT 'no-show with an encounter', COUNT(*) FROM fact_appointment WHERE is_no_show = 1 AND encounter_key IS NOT NULL HAVING COUNT(*) > 0
UNION ALL SELECT 'exactly one status flag per appointment', COUNT(*) FROM fact_appointment WHERE is_completed + is_no_show + is_cancelled <> 1 HAVING COUNT(*) > 0
UNION ALL SELECT 'unknown provider share > 0.1% of appointments', SUM(provider_key = -1) FROM fact_appointment HAVING 1.0 * SUM(provider_key = -1) / COUNT(*) > 0.001
UNION ALL SELECT 'unknown patient on encounters', COUNT(*) FROM fact_encounter WHERE patient_key = -1 HAVING COUNT(*) > 0;
