-- title: Accounts Receivable Aging as of 2025-12-31
-- question: How much money is still owed, by whom, and how old is it?
-- grain: One row per financial class per aging bucket.
-- definitions:
--   Balance = sum of all transactions posted on or before 2025-12-31 (charges minus payments and adjustments). Only accounts with a balance over $0.00 are counted.
--   Age = days from service (discharge) date to 2025-12-31.
--   Buckets: 0-30, 31-60, 61-90, 91-120, 120+ days. pct_of_class = share of that financial class's open balance.
-- chart: {"type": "bar", "x": "financial_class", "y": "open_balance", "series": "aging_bucket", "stacked": true, "unit": "$"}
WITH acct AS (
    SELECT t.account_id, t.account_payer_key,
           MIN(t.service_date_key) AS service_date_key,
           ROUND(SUM(t.amount), 2) AS balance
    FROM fact_billing_txn t
    WHERE t.post_date_key <= 20251231
    GROUP BY t.account_id, t.account_payer_key
    HAVING ROUND(SUM(t.amount), 2) > 0
), aged AS (
    SELECT a.*, py.financial_class,
           CAST(julianday('2025-12-31') - julianday(d.full_date) AS INTEGER) AS age_days
    FROM acct a
    JOIN dim_payer py ON py.payer_key = a.account_payer_key
    JOIN dim_date d ON d.date_key = a.service_date_key
), bucketed AS (
    SELECT *, CASE WHEN age_days <= 30 THEN '0-30' WHEN age_days <= 60 THEN '31-60'
                   WHEN age_days <= 90 THEN '61-90' WHEN age_days <= 120 THEN '91-120' ELSE '120+' END AS aging_bucket,
              CASE WHEN age_days <= 30 THEN 1 WHEN age_days <= 60 THEN 2 WHEN age_days <= 90 THEN 3
                   WHEN age_days <= 120 THEN 4 ELSE 5 END AS bucket_order
    FROM aged
)
SELECT financial_class, aging_bucket,
       COUNT(*) AS open_accounts,
       ROUND(SUM(balance), 0) AS open_balance,
       ROUND(100.0 * SUM(balance) / SUM(SUM(balance)) OVER (PARTITION BY financial_class), 1) AS pct_of_class
FROM bucketed
GROUP BY financial_class, aging_bucket, bucket_order
ORDER BY financial_class, bucket_order;
