-- step: dim_payer
-- target: dim_payer
-- source: src_payer
-- Grain: one row per payer plan (type 1). Key -1 = unknown member.
CREATE TABLE dim_payer (
    payer_key       INTEGER PRIMARY KEY,
    payer_id        TEXT NOT NULL UNIQUE,
    payer_name      TEXT NOT NULL,
    financial_class TEXT NOT NULL,
    is_government   INTEGER NOT NULL
);

INSERT INTO dim_payer VALUES (-1, 'UNKNOWN', 'Unknown payer', 'Unknown', 0);

INSERT INTO dim_payer
SELECT ROW_NUMBER() OVER (ORDER BY payer_id), payer_id, payer_name, financial_class,
       financial_class IN ('Medicare', 'Medicaid')
FROM src.src_payer;
