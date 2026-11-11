-- step: dim_patient (SCD type 2)
-- target: dim_patient
-- source: src_patient_history
-- Grain: one row per patient per version. A new version starts whenever coverage or region changes.
-- valid_to is the day before the next version starts; the open version ends 9999-12-31.
-- Facts pick the version that was valid on the event date, so history is reported "as it was".
CREATE TABLE dim_patient (
    patient_key       INTEGER PRIMARY KEY,
    patient_id        TEXT    NOT NULL,      -- natural key, stable across versions
    version_number    INTEGER NOT NULL,
    birth_date        TEXT    NOT NULL,
    sex               TEXT    NOT NULL,
    region_type       TEXT    NOT NULL,      -- tracked (type 2)
    primary_payer_id  TEXT    NOT NULL,      -- tracked (type 2)
    financial_class   TEXT    NOT NULL,
    change_reason     TEXT    NOT NULL,
    valid_from        TEXT    NOT NULL,
    valid_to          TEXT    NOT NULL,
    is_current        INTEGER NOT NULL,
    UNIQUE (patient_id, version_number)
);

INSERT INTO dim_patient VALUES (-1, 'UNKNOWN', 1, '1900-01-01', 'U', 'Unknown', 'UNKNOWN', 'Unknown', 'Unknown member', '1900-01-01', '9999-12-31', 1);

-- Exact duplicate history rows are logged and loaded once.
INSERT INTO etl_dq_exception
SELECT 'src_patient_history', pat_id || '@' || effective_on, 'duplicate_row', 'Rejected', 'exact duplicate of another history row'
FROM src.src_patient_history
GROUP BY pat_id, effective_on, region_type, payer_id, change_reason
HAVING COUNT(*) > 1;

WITH hist AS (
    SELECT DISTINCT pat_id, effective_on, region_type, payer_id, change_reason
    FROM src.src_patient_history
), versions AS (
    SELECT h.*,
           ROW_NUMBER() OVER (PARTITION BY pat_id ORDER BY effective_on) AS version_number,
           LEAD(effective_on) OVER (PARTITION BY pat_id ORDER BY effective_on) AS next_effective_on
    FROM hist h
)
INSERT INTO dim_patient
SELECT ROW_NUMBER() OVER (ORDER BY v.pat_id, v.version_number),
       v.pat_id, v.version_number, p.birth_date, p.sex, v.region_type, v.payer_id,
       COALESCE(py.financial_class, 'Unknown'), v.change_reason,
       v.effective_on,
       COALESCE(date(v.next_effective_on, '-1 day'), '9999-12-31'),
       v.next_effective_on IS NULL
FROM versions v
JOIN src.src_patient p ON p.pat_id = v.pat_id
LEFT JOIN src.src_payer py ON py.payer_id = v.payer_id;

CREATE INDEX ix_dim_patient_nk ON dim_patient (patient_id, valid_from, valid_to);
