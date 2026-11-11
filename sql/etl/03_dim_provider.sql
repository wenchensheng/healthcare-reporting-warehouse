-- step: dim_provider
-- target: dim_provider
-- source: src_provider
-- Grain: one row per provider (type 1). Key -1 = unknown member for orphaned references.
CREATE TABLE dim_provider (
    provider_key       INTEGER PRIMARY KEY,
    provider_id        TEXT NOT NULL UNIQUE,
    provider_name      TEXT NOT NULL,
    provider_type      TEXT NOT NULL,
    specialty          TEXT NOT NULL,
    home_department_id TEXT NOT NULL,
    fte                REAL
);

INSERT INTO dim_provider VALUES (-1, 'UNKNOWN', 'Unknown provider', 'Unknown', 'Unknown', 'UNKNOWN', NULL);

INSERT INTO dim_provider
SELECT ROW_NUMBER() OVER (ORDER BY prov_id), prov_id, prov_name, prov_type, specialty, home_dept_id, fte
FROM src.src_provider;
