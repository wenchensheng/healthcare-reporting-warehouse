-- check: Orphan foreign keys in fact tables
-- Rule: every fact key resolves to a dimension row (the -1 unknown member counts as resolved).
SELECT 'fact_encounter.patient_key' AS fk, COUNT(*) AS orphans FROM fact_encounter f LEFT JOIN dim_patient d ON d.patient_key = f.patient_key WHERE d.patient_key IS NULL HAVING COUNT(*) > 0
UNION ALL SELECT 'fact_encounter.provider_key', COUNT(*) FROM fact_encounter f LEFT JOIN dim_provider d ON d.provider_key = f.provider_key WHERE d.provider_key IS NULL HAVING COUNT(*) > 0
UNION ALL SELECT 'fact_encounter.department_key', COUNT(*) FROM fact_encounter f LEFT JOIN dim_department d ON d.department_key = f.department_key WHERE d.department_key IS NULL HAVING COUNT(*) > 0
UNION ALL SELECT 'fact_encounter.payer_key', COUNT(*) FROM fact_encounter f LEFT JOIN dim_payer d ON d.payer_key = f.payer_key WHERE d.payer_key IS NULL HAVING COUNT(*) > 0
UNION ALL SELECT 'fact_encounter.primary_diagnosis_key', COUNT(*) FROM fact_encounter f LEFT JOIN dim_diagnosis d ON d.diagnosis_key = f.primary_diagnosis_key WHERE d.diagnosis_key IS NULL HAVING COUNT(*) > 0
UNION ALL SELECT 'fact_encounter.start_date_key', COUNT(*) FROM fact_encounter f LEFT JOIN dim_date d ON d.date_key = f.start_date_key WHERE d.date_key IS NULL HAVING COUNT(*) > 0
UNION ALL SELECT 'fact_encounter.end_date_key', COUNT(*) FROM fact_encounter f LEFT JOIN dim_date d ON d.date_key = f.end_date_key WHERE f.end_date_key IS NOT NULL AND d.date_key IS NULL HAVING COUNT(*) > 0
UNION ALL SELECT 'fact_appointment.patient_key', COUNT(*) FROM fact_appointment f LEFT JOIN dim_patient d ON d.patient_key = f.patient_key WHERE d.patient_key IS NULL HAVING COUNT(*) > 0
UNION ALL SELECT 'fact_appointment.provider_key', COUNT(*) FROM fact_appointment f LEFT JOIN dim_provider d ON d.provider_key = f.provider_key WHERE d.provider_key IS NULL HAVING COUNT(*) > 0
UNION ALL SELECT 'fact_appointment.department_key', COUNT(*) FROM fact_appointment f LEFT JOIN dim_department d ON d.department_key = f.department_key WHERE d.department_key IS NULL HAVING COUNT(*) > 0
UNION ALL SELECT 'fact_appointment.appt_date_key', COUNT(*) FROM fact_appointment f LEFT JOIN dim_date d ON d.date_key = f.appt_date_key WHERE d.date_key IS NULL HAVING COUNT(*) > 0
UNION ALL SELECT 'fact_appointment.booked_date_key', COUNT(*) FROM fact_appointment f LEFT JOIN dim_date d ON d.date_key = f.booked_date_key WHERE d.date_key IS NULL HAVING COUNT(*) > 0
UNION ALL SELECT 'fact_appointment.encounter_key', COUNT(*) FROM fact_appointment f LEFT JOIN fact_encounter e ON e.encounter_key = f.encounter_key WHERE f.encounter_key IS NOT NULL AND e.encounter_key IS NULL HAVING COUNT(*) > 0
UNION ALL SELECT 'fact_billing_txn.encounter_key', COUNT(*) FROM fact_billing_txn f LEFT JOIN fact_encounter e ON e.encounter_key = f.encounter_key WHERE e.encounter_key IS NULL HAVING COUNT(*) > 0
UNION ALL SELECT 'fact_billing_txn.patient_key', COUNT(*) FROM fact_billing_txn f LEFT JOIN dim_patient d ON d.patient_key = f.patient_key WHERE d.patient_key IS NULL HAVING COUNT(*) > 0
UNION ALL SELECT 'fact_billing_txn.account_payer_key', COUNT(*) FROM fact_billing_txn f LEFT JOIN dim_payer d ON d.payer_key = f.account_payer_key WHERE d.payer_key IS NULL HAVING COUNT(*) > 0
UNION ALL SELECT 'fact_billing_txn.provider_key', COUNT(*) FROM fact_billing_txn f LEFT JOIN dim_provider d ON d.provider_key = f.provider_key WHERE d.provider_key IS NULL HAVING COUNT(*) > 0
UNION ALL SELECT 'fact_billing_txn.post_date_key', COUNT(*) FROM fact_billing_txn f LEFT JOIN dim_date d ON d.date_key = f.post_date_key WHERE d.date_key IS NULL HAVING COUNT(*) > 0
UNION ALL SELECT 'fact_billing_txn.service_date_key', COUNT(*) FROM fact_billing_txn f LEFT JOIN dim_date d ON d.date_key = f.service_date_key WHERE d.date_key IS NULL HAVING COUNT(*) > 0;
