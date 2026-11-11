-- check: SCD type 2 integrity on dim_patient
-- Rules: exactly one current row per patient; version ranges never overlap or leave gaps;
-- every fact row points at the version that was valid on its event date.
SELECT 'not exactly one current row' AS problem, patient_id, COUNT(*) AS n
FROM dim_patient GROUP BY patient_id HAVING SUM(is_current) <> 1
UNION ALL
SELECT 'gap or overlap between versions', a.patient_id, a.version_number
FROM dim_patient a
JOIN dim_patient b ON b.patient_id = a.patient_id AND b.version_number = a.version_number + 1
WHERE date(a.valid_to, '+1 day') <> b.valid_from
UNION ALL
SELECT 'encounter mapped to wrong version', f.encounter_id, 1
FROM fact_encounter f JOIN dim_patient d ON d.patient_key = f.patient_key
WHERE date(f.start_dttm) NOT BETWEEN d.valid_from AND d.valid_to
UNION ALL
SELECT 'appointment mapped to wrong version', f.appointment_id, 1
FROM fact_appointment f JOIN dim_patient d ON d.patient_key = f.patient_key
WHERE date(f.appt_dttm) NOT BETWEEN d.valid_from AND d.valid_to;
