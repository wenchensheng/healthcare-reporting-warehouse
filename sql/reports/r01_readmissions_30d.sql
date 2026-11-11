-- title: 30-Day All-Cause Readmissions
-- question: What share of inpatient discharges come back as an inpatient admission within 30 days, and how much worse is it for heart failure?
-- grain: One row per discharge quarter.
-- definitions:
--   Index discharge = inpatient stay discharged 2024-01-01 to 2025-12-01 (so every stay has a full 30-day look-forward), excluding deaths, transfers out, and stays still in house.
--   Readmission = any later inpatient admission for the same patient 1-30 days after the index discharge date. Patients are matched on the natural key patient_id, not patient_key, because an SCD2 change can give the same person a new key.
--   Heart failure cohort = primary diagnosis ICD-10 I50.x on the index stay.
-- chart: {"type": "line", "x": "discharge_quarter", "y": ["readmit_rate_pct", "hf_readmit_rate_pct", "non_hf_readmit_rate_pct"], "unit": "%"}
WITH ip AS (
    SELECT f.encounter_id, p.patient_id, date(f.start_dttm) AS admit_date, date(f.end_dttm) AS discharge_date,
           f.disposition, dx.is_heart_failure
    FROM fact_encounter f
    JOIN dim_patient p ON p.patient_key = f.patient_key
    JOIN dim_diagnosis dx ON dx.diagnosis_key = f.primary_diagnosis_key
    WHERE f.encounter_type = 'Inpatient'
), idx AS (
    SELECT i.*,
           EXISTS (SELECT 1 FROM ip r
                   WHERE r.patient_id = i.patient_id
                     AND r.encounter_id <> i.encounter_id
                     AND julianday(r.admit_date) - julianday(i.discharge_date) BETWEEN 1 AND 30) AS readmitted
    FROM ip i
    WHERE i.discharge_date BETWEEN '2024-01-01' AND '2025-12-01'
      AND i.disposition NOT IN ('Expired', 'Transferred Out')
)
SELECT d.year_quarter AS discharge_quarter,
       COUNT(*) AS index_discharges,
       SUM(readmitted) AS readmissions,
       ROUND(100.0 * SUM(readmitted) / COUNT(*), 1) AS readmit_rate_pct,
       SUM(is_heart_failure) AS hf_index_discharges,
       SUM(readmitted * is_heart_failure) AS hf_readmissions,
       ROUND(100.0 * SUM(readmitted * is_heart_failure) / NULLIF(SUM(is_heart_failure), 0), 1) AS hf_readmit_rate_pct,
       ROUND(100.0 * SUM(readmitted * (1 - is_heart_failure)) / NULLIF(SUM(1 - is_heart_failure), 0), 1) AS non_hf_readmit_rate_pct
FROM idx
JOIN dim_date d ON d.full_date = idx.discharge_date
GROUP BY d.year_quarter
ORDER BY d.year_quarter;
