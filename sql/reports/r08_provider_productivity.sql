-- title: Provider Productivity (wRVU per FTE), 2025
-- question: Which clinic providers are above or below their specialty's productivity norm?
-- grain: One row per clinic provider for calendar year 2025.
-- definitions:
--   wRVU = synthetic work-RVU-like weight on each professional charge (office E/M codes only). Weights are illustrative, not a fee schedule.
--   wRVU per FTE = total wRVUs / provider FTE.
--   Specialty median = median wRVU per FTE among providers in the same specialty; pct_of_specialty_median compares each provider to it.
--   Visits per clinic day = completed visits / distinct days with at least one visit.
-- chart: {"type": "bar", "x": "provider_name", "y": "wrvu_per_fte", "unit": "wRVU", "limit": 20}
WITH prof AS (
    SELECT t.provider_key, SUM(t.work_rvu) AS wrvu, COUNT(*) AS billed_visits,
           COUNT(DISTINCT t.service_date_key) AS clinic_days
    FROM fact_billing_txn t
    WHERE t.txn_type = 'Charge' AND t.account_class IN ('Outpatient', 'Virtual')
      AND t.service_date_key BETWEEN 20250101 AND 20251231
    GROUP BY t.provider_key
), per_fte AS (
    SELECT pr.provider_name, pr.provider_type, pr.specialty, pr.fte, p.billed_visits, p.clinic_days,
           ROUND(p.wrvu, 0) AS wrvu, ROUND(p.wrvu / pr.fte, 0) AS wrvu_per_fte
    FROM prof p JOIN dim_provider pr ON pr.provider_key = p.provider_key
    WHERE pr.provider_key > 0
), ranked AS (
    SELECT *, ROW_NUMBER() OVER (PARTITION BY specialty ORDER BY wrvu_per_fte) AS rn,
           COUNT(*) OVER (PARTITION BY specialty) AS n
    FROM per_fte
), med AS (
    SELECT specialty, AVG(wrvu_per_fte) AS specialty_median FROM ranked
    WHERE rn IN ((n + 1) / 2, (n + 2) / 2) GROUP BY specialty
)
SELECT r.provider_name, r.provider_type, r.specialty, r.fte, r.billed_visits,
       ROUND(1.0 * r.billed_visits / r.clinic_days, 1) AS visits_per_clinic_day,
       r.wrvu, r.wrvu_per_fte, ROUND(m.specialty_median, 0) AS specialty_median_wrvu_per_fte,
       ROUND(100.0 * r.wrvu_per_fte / m.specialty_median, 0) AS pct_of_specialty_median
FROM ranked r JOIN med m ON m.specialty = r.specialty
ORDER BY r.wrvu_per_fte DESC;
