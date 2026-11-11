-- check: Row-count reconciliation, source vs warehouse
-- Rule: every source row is either loaded or logged as Rejected. Returns rows that do not balance.
WITH recon AS (
    SELECT 'src_encounter -> fact_encounter' AS flow,
           (SELECT COUNT(*) FROM src.src_encounter) AS source_rows,
           (SELECT COUNT(*) FROM fact_encounter) AS loaded_rows,
           (SELECT COUNT(*) FROM etl_dq_exception WHERE source_table = 'src_encounter' AND action_taken = 'Rejected') AS rejected_rows
    UNION ALL
    SELECT 'src_appointment -> fact_appointment',
           (SELECT COUNT(*) FROM src.src_appointment),
           (SELECT COUNT(*) FROM fact_appointment),
           (SELECT COUNT(*) FROM etl_dq_exception WHERE source_table = 'src_appointment' AND action_taken = 'Rejected')
    UNION ALL
    SELECT 'src_billing_txn -> fact_billing_txn',
           (SELECT COUNT(*) FROM src.src_billing_txn),
           (SELECT COUNT(*) FROM fact_billing_txn),
           (SELECT COUNT(*) FROM etl_dq_exception WHERE source_table = 'src_billing_txn' AND action_taken = 'Rejected')
    UNION ALL
    SELECT 'src_patient_history -> dim_patient',
           (SELECT COUNT(*) FROM src.src_patient_history),
           (SELECT COUNT(*) FROM dim_patient WHERE patient_key > 0),
           (SELECT COUNT(*) FROM etl_dq_exception WHERE source_table = 'src_patient_history' AND action_taken = 'Rejected')
    UNION ALL
    SELECT 'src_provider -> dim_provider', (SELECT COUNT(*) FROM src.src_provider), (SELECT COUNT(*) FROM dim_provider WHERE provider_key > 0), 0
    UNION ALL
    SELECT 'src_department -> dim_department', (SELECT COUNT(*) FROM src.src_department), (SELECT COUNT(*) FROM dim_department WHERE department_key > 0), 0
    UNION ALL
    SELECT 'src_payer -> dim_payer', (SELECT COUNT(*) FROM src.src_payer), (SELECT COUNT(*) FROM dim_payer WHERE payer_key > 0), 0
)
SELECT flow, source_rows, loaded_rows, rejected_rows, source_rows - loaded_rows - rejected_rows AS unexplained
FROM recon
WHERE source_rows <> loaded_rows + rejected_rows;
