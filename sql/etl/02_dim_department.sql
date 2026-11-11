-- step: dim_department
-- target: dim_department
-- source: src_department
-- Grain: one row per department (type 1: attributes overwritten). Key -1 = unknown member.
CREATE TABLE dim_department (
    department_key  INTEGER PRIMARY KEY,
    department_id   TEXT NOT NULL UNIQUE,
    department_name TEXT NOT NULL,
    specialty       TEXT NOT NULL,
    care_setting    TEXT NOT NULL,
    campus_name     TEXT NOT NULL,
    staffed_beds    INTEGER
);

INSERT INTO dim_department VALUES (-1, 'UNKNOWN', 'Unknown department', 'Unknown', 'Unknown', 'Unknown', NULL);

INSERT INTO dim_department
SELECT ROW_NUMBER() OVER (ORDER BY dept_id), dept_id, dept_name, specialty, care_setting, campus_name, staffed_beds
FROM src.src_department;
