-- check: Duplicate natural keys
-- Rule: each fact natural key appears once; each type 1 dimension has one row per natural key.
SELECT 'fact_encounter.encounter_id' AS key_column, encounter_id AS key_value, COUNT(*) AS n FROM fact_encounter GROUP BY encounter_id HAVING COUNT(*) > 1
UNION ALL SELECT 'fact_appointment.appointment_id', appointment_id, COUNT(*) FROM fact_appointment GROUP BY appointment_id HAVING COUNT(*) > 1
UNION ALL SELECT 'fact_billing_txn.txn_id', txn_id, COUNT(*) FROM fact_billing_txn GROUP BY txn_id HAVING COUNT(*) > 1
UNION ALL SELECT 'dim_provider.provider_id', provider_id, COUNT(*) FROM dim_provider GROUP BY provider_id HAVING COUNT(*) > 1
UNION ALL SELECT 'dim_department.department_id', department_id, COUNT(*) FROM dim_department GROUP BY department_id HAVING COUNT(*) > 1
UNION ALL SELECT 'dim_payer.payer_id', payer_id, COUNT(*) FROM dim_payer GROUP BY payer_id HAVING COUNT(*) > 1
UNION ALL SELECT 'dim_date.full_date', full_date, COUNT(*) FROM dim_date GROUP BY full_date HAVING COUNT(*) > 1;
