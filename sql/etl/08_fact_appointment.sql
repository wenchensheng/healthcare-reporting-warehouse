-- step: fact_appointment
-- target: fact_appointment
-- source: src_appointment
-- Grain: one row per scheduled appointment slot, whatever its final status.
-- Orphaned provider references load against the -1 unknown member and are logged.
INSERT INTO etl_dq_exception
SELECT 'src_appointment', a.appt_id, 'orphan_provider', 'Defaulted to unknown member', 'prov_id ' || a.prov_id || ' not in src_provider'
FROM src.src_appointment a
LEFT JOIN src.src_provider p ON p.prov_id = a.prov_id
WHERE p.prov_id IS NULL;

CREATE TABLE fact_appointment (
    appointment_key  INTEGER PRIMARY KEY,
    appointment_id   TEXT    NOT NULL UNIQUE,
    patient_key      INTEGER NOT NULL REFERENCES dim_patient (patient_key),
    provider_key     INTEGER NOT NULL REFERENCES dim_provider (provider_key),
    department_key   INTEGER NOT NULL REFERENCES dim_department (department_key),
    payer_key        INTEGER NOT NULL REFERENCES dim_payer (payer_key),
    appt_date_key    INTEGER NOT NULL REFERENCES dim_date (date_key),
    booked_date_key  INTEGER NOT NULL REFERENCES dim_date (date_key),
    encounter_key    INTEGER REFERENCES fact_encounter (encounter_key),
    appt_dttm        TEXT    NOT NULL,
    booked_dttm      TEXT    NOT NULL,
    lead_days        INTEGER NOT NULL,
    visit_type       TEXT    NOT NULL,
    care_modality    TEXT    NOT NULL,
    appt_status      TEXT    NOT NULL,
    is_completed     INTEGER NOT NULL,
    is_no_show       INTEGER NOT NULL,
    is_cancelled     INTEGER NOT NULL
);

INSERT INTO fact_appointment
SELECT ROW_NUMBER() OVER (ORDER BY a.appt_dttm, a.appt_id),
       a.appt_id,
       COALESCE(dp.patient_key, -1),
       COALESCE(pr.provider_key, -1),
       COALESCE(dd.department_key, -1),
       COALESCE(py.payer_key, -1),
       CAST(strftime('%Y%m%d', a.appt_dttm) AS INTEGER),
       CAST(strftime('%Y%m%d', a.booked_dttm) AS INTEGER),
       fe.encounter_key,
       a.appt_dttm, a.booked_dttm,
       CAST(julianday(date(a.appt_dttm)) - julianday(date(a.booked_dttm)) AS INTEGER),
       a.visit_type, a.modality, a.appt_status,
       a.appt_status = 'Completed', a.appt_status = 'No Show', a.appt_status = 'Cancelled'
FROM src.src_appointment a
LEFT JOIN dim_patient dp ON dp.patient_id = a.pat_id AND date(a.appt_dttm) BETWEEN dp.valid_from AND dp.valid_to
LEFT JOIN dim_provider pr ON pr.provider_id = a.prov_id
LEFT JOIN dim_department dd ON dd.department_id = a.dept_id
LEFT JOIN dim_payer py ON py.payer_id = dp.primary_payer_id
LEFT JOIN fact_encounter fe ON fe.appointment_id = a.appt_id;
