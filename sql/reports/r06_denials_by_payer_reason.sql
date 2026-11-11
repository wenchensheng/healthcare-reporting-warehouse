-- title: Claim Denial Rate by Payer and Reason
-- question: Which payers deny the most claims, for what reasons, and how many dollars are tied up?
-- grain: One row per payer per denial reason (claims adjudicated in 2024-2025).
-- definitions:
--   Claim = one billing account sent to a payer (self-pay accounts are not claims).
--   Adjudicated claim = the payer either paid it or denied it on or before 2025-12-31.
--   Initial denial = the account's first payer response is a denial. Denial rate = initial denials / adjudicated claims for that payer.
--   Denied charges = total charges on the denied accounts.
-- chart: {"type": "bar", "x": "payer_name", "y": "reason_denial_rate_pct", "series": "denial_reason", "stacked": true, "unit": "%"}
WITH charges AS (
    SELECT account_id, SUM(amount) AS charges FROM fact_billing_txn WHERE txn_type = 'Charge' GROUP BY account_id
), first_response AS (
    SELECT account_id, account_payer_key, txn_type, denial_reason_name,
           ROW_NUMBER() OVER (PARTITION BY account_id ORDER BY post_date_key, CASE txn_type WHEN 'Denial' THEN 0 ELSE 1 END) AS rn
    FROM fact_billing_txn
    WHERE txn_type = 'Denial' OR (txn_type = 'Payment' AND is_patient_payment = 0)
), claims AS (
    SELECT fr.account_id, fr.account_payer_key, fr.txn_type = 'Denial' AS denied, fr.denial_reason_name, c.charges
    FROM first_response fr JOIN charges c ON c.account_id = fr.account_id
    WHERE fr.rn = 1
), payer_totals AS (
    SELECT account_payer_key, COUNT(*) AS adjudicated_claims, SUM(denied) AS denied_claims FROM claims GROUP BY 1
)
SELECT py.payer_name, py.financial_class, c.denial_reason_name AS denial_reason,
       COUNT(*) AS denials,
       pt.adjudicated_claims,
       ROUND(100.0 * COUNT(*) / pt.adjudicated_claims, 2) AS reason_denial_rate_pct,
       ROUND(100.0 * pt.denied_claims / pt.adjudicated_claims, 1) AS payer_denial_rate_pct,
       ROUND(SUM(c.charges), 0) AS denied_charges
FROM claims c
JOIN payer_totals pt ON pt.account_payer_key = c.account_payer_key
JOIN dim_payer py ON py.payer_key = c.account_payer_key
WHERE c.denied = 1
GROUP BY py.payer_name, py.financial_class, c.denial_reason_name
ORDER BY payer_denial_rate_pct DESC, py.payer_name, denials DESC;
