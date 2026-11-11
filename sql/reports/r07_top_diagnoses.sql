-- title: Top Primary Diagnoses by Setting
-- question: What conditions drive the most encounters, and where are they treated?
-- grain: One row per primary diagnosis code (top 15 by total encounters, 2024-2025).
-- definitions:
--   Primary diagnosis = the sequence-1 diagnosis on the encounter.
--   Settings: Inpatient stays, Emergency visits, in-person Outpatient visits, and Virtual (video or audio) visits.
-- chart: {"type": "bar", "x": "dx_code", "y": ["inpatient", "emergency", "outpatient", "virtual"], "stacked": true, "unit": "encounters"}
SELECT dg.dx_code, dg.dx_name, dg.dx_group,
       COUNT(*) AS total_encounters,
       SUM(f.encounter_type = 'Inpatient') AS inpatient,
       SUM(f.encounter_type = 'Emergency') AS emergency,
       SUM(f.encounter_type = 'Outpatient') AS outpatient,
       SUM(f.encounter_type = 'Virtual') AS virtual,
       COUNT(DISTINCT p.patient_id) AS unique_patients
FROM fact_encounter f
JOIN dim_diagnosis dg ON dg.diagnosis_key = f.primary_diagnosis_key
JOIN dim_patient p ON p.patient_key = f.patient_key
GROUP BY dg.dx_code, dg.dx_name, dg.dx_group
ORDER BY total_encounters DESC
LIMIT 15;
