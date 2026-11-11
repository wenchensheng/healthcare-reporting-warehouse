-- step: setup
-- target: etl_dq_exception
-- source: (none)
-- Creates the control tables. The load audit table survives across runs; everything else is rebuilt.
CREATE TABLE IF NOT EXISTS etl_load_audit (
    run_id        TEXT    NOT NULL,
    step_order    INTEGER NOT NULL,
    step_name     TEXT    NOT NULL,
    target_table  TEXT    NOT NULL,
    source_table  TEXT,
    source_rows   INTEGER,
    rows_loaded   INTEGER,
    rows_rejected INTEGER,
    started_at    TEXT    NOT NULL,
    finished_at   TEXT    NOT NULL,
    duration_ms   INTEGER NOT NULL,
    status        TEXT    NOT NULL
);

DROP TABLE IF EXISTS etl_dq_exception;
CREATE TABLE etl_dq_exception (
    source_table  TEXT NOT NULL,
    source_id     TEXT NOT NULL,
    rule_name     TEXT NOT NULL,
    action_taken  TEXT NOT NULL,   -- Rejected | Defaulted to unknown member
    detail        TEXT
);

DROP TABLE IF EXISTS fact_billing_txn;
DROP TABLE IF EXISTS fact_appointment;
DROP TABLE IF EXISTS fact_encounter;
DROP TABLE IF EXISTS dim_patient;
DROP TABLE IF EXISTS dim_diagnosis;
DROP TABLE IF EXISTS dim_payer;
DROP TABLE IF EXISTS dim_provider;
DROP TABLE IF EXISTS dim_department;
DROP TABLE IF EXISTS dim_date;
