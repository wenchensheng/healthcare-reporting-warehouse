-- step: fact_billing_txn
-- target: fact_billing_txn
-- source: src_billing_txn
-- Grain: one row per posted billing transaction (charge, payment, adjustment, or denial) on a
-- hospital billing account. Sign convention: charges positive, payments and adjustments negative,
-- denials zero-dollar status events. Transactions with a NULL amount are rejected.
INSERT INTO etl_dq_exception
SELECT 'src_billing_txn', txn_id, 'null_amount', 'Rejected', txn_type || ' on ' || acct_id
FROM src.src_billing_txn
WHERE amount IS NULL;

CREATE TABLE fact_billing_txn (
    billing_txn_key     INTEGER PRIMARY KEY,
    txn_id              TEXT    NOT NULL UNIQUE,
    account_id          TEXT    NOT NULL,          -- degenerate dimension
    encounter_key       INTEGER NOT NULL,
    patient_key         INTEGER NOT NULL REFERENCES dim_patient (patient_key),
    account_payer_key   INTEGER NOT NULL REFERENCES dim_payer (payer_key),
    provider_key        INTEGER NOT NULL REFERENCES dim_provider (provider_key),
    department_key      INTEGER NOT NULL REFERENCES dim_department (department_key),
    service_date_key    INTEGER NOT NULL REFERENCES dim_date (date_key),
    post_date_key       INTEGER NOT NULL REFERENCES dim_date (date_key),
    account_class       TEXT    NOT NULL,
    txn_type            TEXT    NOT NULL,
    proc_code           TEXT,
    work_rvu            REAL,
    amount              REAL    NOT NULL,
    is_patient_payment  INTEGER NOT NULL,
    denial_reason_code  TEXT,
    denial_reason_name  TEXT,
    denial_reason_group TEXT,
    adjustment_reason   TEXT
);

INSERT INTO fact_billing_txn
SELECT ROW_NUMBER() OVER (ORDER BY t.post_date, t.txn_id),
       t.txn_id, t.acct_id,
       COALESCE(fe.encounter_key, -1),
       COALESCE(fe.patient_key, -1),
       COALESCE(py.payer_key, -1),
       COALESCE(pr.provider_key, -1),
       COALESCE(fe.department_key, -1),
       CAST(strftime('%Y%m%d', a.service_date) AS INTEGER),
       CAST(strftime('%Y%m%d', t.post_date) AS INTEGER),
       a.acct_class, t.txn_type, t.proc_code, t.work_rvu, t.amount,
       t.txn_type = 'Payment' AND t.payer_id IS NULL,
       CASE WHEN t.txn_type = 'Denial' THEN t.reason_code END,
       CASE WHEN t.txn_type = 'Denial' THEN dr.reason_name END,
       CASE WHEN t.txn_type = 'Denial' THEN dr.reason_group END,
       CASE WHEN t.txn_type = 'Adjustment' THEN COALESCE(dr.reason_name, t.reason_code) END
FROM src.src_billing_txn t
JOIN src.src_billing_account a ON a.acct_id = t.acct_id
LEFT JOIN fact_encounter fe ON fe.encounter_id = a.enc_id
LEFT JOIN dim_payer py ON py.payer_id = a.payer_id
LEFT JOIN dim_provider pr ON pr.provider_id = t.prov_id
LEFT JOIN src.src_denial_reason dr ON dr.reason_code = t.reason_code
WHERE t.amount IS NOT NULL;

CREATE INDEX ix_fact_billing_account ON fact_billing_txn (account_id);
