-- check: Dollar reconciliation, source vs warehouse
-- Rule: total posted dollars by transaction type match the valid source rows to the cent.
WITH s AS (
    SELECT txn_type, ROUND(SUM(amount), 2) AS amt, COUNT(*) AS n FROM src.src_billing_txn WHERE amount IS NOT NULL GROUP BY txn_type
), w AS (
    SELECT txn_type, ROUND(SUM(amount), 2) AS amt, COUNT(*) AS n FROM fact_billing_txn GROUP BY txn_type
)
SELECT s.txn_type, s.amt AS source_amount, w.amt AS warehouse_amount, s.n AS source_rows, w.n AS warehouse_rows
FROM s LEFT JOIN w ON w.txn_type = s.txn_type
WHERE w.amt IS NULL OR ABS(s.amt - w.amt) > 0.005 OR s.n <> w.n;
