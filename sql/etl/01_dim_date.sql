-- step: dim_date
-- target: dim_date
-- source: (generated)
-- Grain: one row per calendar day, 2023-01-01 through 2026-12-31. Fiscal year starts July 1.
CREATE TABLE dim_date (
    date_key        INTEGER PRIMARY KEY,   -- yyyymmdd
    full_date       TEXT    NOT NULL UNIQUE,
    year            INTEGER NOT NULL,
    quarter         INTEGER NOT NULL,
    year_quarter    TEXT    NOT NULL,
    month           INTEGER NOT NULL,
    month_name      TEXT    NOT NULL,
    year_month      TEXT    NOT NULL,
    day_of_month    INTEGER NOT NULL,
    day_of_week     INTEGER NOT NULL,      -- 0 = Sunday
    day_name        TEXT    NOT NULL,
    is_weekend      INTEGER NOT NULL,
    week_start_date TEXT    NOT NULL,      -- Monday of the week
    fiscal_year     INTEGER NOT NULL
);

WITH RECURSIVE days(d) AS (
    SELECT '2023-01-01'
    UNION ALL
    SELECT date(d, '+1 day') FROM days WHERE d < '2026-12-31'
)
INSERT INTO dim_date
SELECT CAST(strftime('%Y%m%d', d) AS INTEGER),
       d,
       CAST(strftime('%Y', d) AS INTEGER),
       (CAST(strftime('%m', d) AS INTEGER) + 2) / 3,
       strftime('%Y', d) || '-Q' || ((CAST(strftime('%m', d) AS INTEGER) + 2) / 3),
       CAST(strftime('%m', d) AS INTEGER),
       CASE strftime('%m', d) WHEN '01' THEN 'January' WHEN '02' THEN 'February' WHEN '03' THEN 'March'
            WHEN '04' THEN 'April' WHEN '05' THEN 'May' WHEN '06' THEN 'June' WHEN '07' THEN 'July'
            WHEN '08' THEN 'August' WHEN '09' THEN 'September' WHEN '10' THEN 'October'
            WHEN '11' THEN 'November' ELSE 'December' END,
       strftime('%Y-%m', d),
       CAST(strftime('%d', d) AS INTEGER),
       CAST(strftime('%w', d) AS INTEGER),
       CASE strftime('%w', d) WHEN '0' THEN 'Sunday' WHEN '1' THEN 'Monday' WHEN '2' THEN 'Tuesday'
            WHEN '3' THEN 'Wednesday' WHEN '4' THEN 'Thursday' WHEN '5' THEN 'Friday' ELSE 'Saturday' END,
       strftime('%w', d) IN ('0', '6'),
       date(d, '-' || ((CAST(strftime('%w', d) AS INTEGER) + 6) % 7) || ' days'),
       CAST(strftime('%Y', d) AS INTEGER) + (CAST(strftime('%m', d) AS INTEGER) >= 7)
FROM days;
