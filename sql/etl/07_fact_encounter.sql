-- step: fact_encounter
-- target: fact_encounter
-- source: src_encounter
-- Grain: one row per encounter (inpatient stay, ED visit, office visit, or virtual visit).
-- Rules: exact duplicate rows are loaded once; rows that end before they start are rejected;
-- missing dimension references fall back to the -1 unknown member and are logged.
INSERT INTO etl_dq_exception
SELECT 'src_encounter', enc_id, 'duplicate_row', 'Rejected', (COUNT(*) - 1) || ' extra copy'
FROM src.src_encounter
GROUP BY enc_id
HAVING COUNT(*) > 1;

INSERT INTO etl_dq_exception
SELECT 'src_encounter', enc_id, 'end_before_start', 'Rejected', start_dttm || ' -> ' || end_dttm
FROM src.src_encounter
WHERE end_dttm < start_dttm
GROUP BY enc_id;

DROP TABLE IF EXISTS stg_encounter;
CREATE TEMP TABLE stg_encounter AS
SELECT DISTINCT *
FROM src.src_encounter
WHERE end_dttm IS NULL OR end_dttm >= start_dttm;

CREATE TABLE fact_encounter (
    encounter_key          INTEGER PRIMARY KEY,
    encounter_id           TEXT    NOT NULL UNIQUE,   -- degenerate dimension
    patient_key            INTEGER NOT NULL REFERENCES dim_patient (patient_key),
    provider_key           INTEGER NOT NULL REFERENCES dim_provider (provider_key),
    department_key         INTEGER NOT NULL REFERENCES dim_department (department_key),
    payer_key              INTEGER NOT NULL REFERENCES dim_payer (payer_key),
    primary_diagnosis_key  INTEGER NOT NULL REFERENCES dim_diagnosis (diagnosis_key),
    start_date_key         INTEGER NOT NULL REFERENCES dim_date (date_key),
    end_date_key           INTEGER REFERENCES dim_date (date_key),   -- NULL while still in house
    encounter_type         TEXT    NOT NULL,
    care_modality          TEXT    NOT NULL,
    admit_source           TEXT,
    disposition            TEXT,
    start_dttm             TEXT    NOT NULL,
    end_dttm               TEXT,
    los_hours              REAL,
    los_days               INTEGER,                    -- midnights crossed
    is_still_in_house      INTEGER NOT NULL,
    age_at_encounter       INTEGER NOT NULL,
    from_ed_encounter_id   TEXT,
    appointment_id         TEXT,
    diagnosis_count        INTEGER NOT NULL,
    order_count            INTEGER NOT NULL,
    lab_order_count        INTEGER NOT NULL,
    imaging_order_count    INTEGER NOT NULL
);

WITH dx AS (
    SELECT enc_id, COUNT(*) AS n, MAX(CASE WHEN dx_seq = 1 THEN dx_code END) AS primary_dx
    FROM src.src_encounter_dx GROUP BY enc_id
), ord AS (
    SELECT enc_id, COUNT(*) AS n,
           SUM(order_type = 'Lab') AS n_lab, SUM(order_type = 'Imaging') AS n_img
    FROM src.src_order WHERE order_status <> 'Cancelled' GROUP BY enc_id
)
INSERT INTO fact_encounter
SELECT ROW_NUMBER() OVER (ORDER BY e.start_dttm, e.enc_id),
       e.enc_id,
       COALESCE(dp.patient_key, -1),
       COALESCE(pr.provider_key, -1),
       COALESCE(dd.department_key, -1),
       COALESCE(py.payer_key, -1),
       COALESCE(dg.diagnosis_key, -1),
       CAST(strftime('%Y%m%d', e.start_dttm) AS INTEGER),
       CAST(strftime('%Y%m%d', e.end_dttm) AS INTEGER),
       e.enc_type, e.modality, e.admit_source, e.disposition, e.start_dttm, e.end_dttm,
       ROUND((julianday(e.end_dttm) - julianday(e.start_dttm)) * 24, 2),
       CAST(julianday(date(e.end_dttm)) - julianday(date(e.start_dttm)) AS INTEGER),
       e.end_dttm IS NULL,
       CAST((julianday(date(e.start_dttm)) - julianday(dp.birth_date)) / 365.25 AS INTEGER),
       e.from_ed_enc_id, e.appt_id,
       COALESCE(dx.n, 0), COALESCE(ord.n, 0), COALESCE(ord.n_lab, 0), COALESCE(ord.n_img, 0)
FROM stg_encounter e
LEFT JOIN dim_patient dp ON dp.patient_id = e.pat_id AND date(e.start_dttm) BETWEEN dp.valid_from AND dp.valid_to
LEFT JOIN dim_provider pr ON pr.provider_id = e.prov_id
LEFT JOIN dim_department dd ON dd.department_id = e.dept_id
LEFT JOIN dim_payer py ON py.payer_id = e.payer_id
LEFT JOIN dx ON dx.enc_id = e.enc_id
LEFT JOIN dim_diagnosis dg ON dg.dx_code = dx.primary_dx
LEFT JOIN ord ON ord.enc_id = e.enc_id;

CREATE INDEX ix_fact_encounter_patient ON fact_encounter (patient_key);
CREATE INDEX ix_fact_encounter_type ON fact_encounter (encounter_type, start_dttm);
DROP TABLE stg_encounter;
