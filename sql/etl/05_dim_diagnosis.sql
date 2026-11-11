-- step: dim_diagnosis
-- target: dim_diagnosis
-- source: src_diagnosis_code
-- Grain: one row per ICD-10-CM code used in the data (type 1). Key -1 = unknown member.
CREATE TABLE dim_diagnosis (
    diagnosis_key   INTEGER PRIMARY KEY,
    dx_code         TEXT NOT NULL UNIQUE,
    dx_name         TEXT NOT NULL,
    dx_group        TEXT NOT NULL,
    is_heart_failure INTEGER NOT NULL
);

INSERT INTO dim_diagnosis VALUES (-1, 'UNKNOWN', 'Unknown diagnosis', 'Unknown', 0);

INSERT INTO dim_diagnosis
SELECT ROW_NUMBER() OVER (ORDER BY dx_code), dx_code, dx_name, dx_group, dx_code LIKE 'I50%'
FROM src.src_diagnosis_code;
