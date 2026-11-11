-- title: Access: Third Next Available (approximation)
-- question: How long do patients wait for an in-person visit in each clinic, and which clinics have an access problem?
-- grain: One row per clinic per booking quarter (bookings made 2024-01-01 to 2025-09-30).
-- definitions:
--   Lead days = appointment date minus the date the appointment was booked.
--   True third-next-available (TNA) counts days to the third open slot on a provider template. Templates are not in this model, so TNA proxy = the 25th-percentile lead days of in-person bookings: the wait that the quickest quarter of patients got. Like TNA, it ignores one-off openings from cancellations but tracks real supply.
--   Median lead days are shown separately for New and Return patients. Bookings after 2025-09-30 are excluded so late quarters are not cut short by the end of the data.
-- chart: {"type": "line", "x": "booking_quarter", "y": "tna_proxy_days", "series": "department_name", "unit": "days"}
WITH bookings AS (
    SELECT a.department_key, d.year_quarter, a.visit_type, a.lead_days
    FROM fact_appointment a
    JOIN dim_date d ON d.date_key = a.booked_date_key
    JOIN dim_department dd ON dd.department_key = a.department_key
    WHERE a.care_modality = 'in_person'
      AND dd.care_setting = 'Clinic'
      AND d.full_date BETWEEN '2024-01-01' AND '2025-09-30'
), ranked AS (
    SELECT b.*,
           ROW_NUMBER() OVER (PARTITION BY department_key, year_quarter ORDER BY lead_days) AS rn_all,
           COUNT(*) OVER (PARTITION BY department_key, year_quarter) AS n_all,
           ROW_NUMBER() OVER (PARTITION BY department_key, year_quarter, visit_type ORDER BY lead_days) AS rn_type,
           COUNT(*) OVER (PARTITION BY department_key, year_quarter, visit_type) AS n_type
    FROM bookings b
)
SELECT dd.department_name,
       r.year_quarter AS booking_quarter,
       MIN(CASE WHEN r.rn_all >= 0.25 * r.n_all THEN r.lead_days END) AS tna_proxy_days,
       MIN(CASE WHEN r.visit_type = 'New' AND r.rn_type >= 0.5 * r.n_type THEN r.lead_days END) AS median_lead_days_new,
       MIN(CASE WHEN r.visit_type = 'Return' AND r.rn_type >= 0.5 * r.n_type THEN r.lead_days END) AS median_lead_days_return,
       ROUND(100.0 * AVG(r.lead_days <= 14), 1) AS pct_within_14_days,
       COUNT(*) AS in_person_bookings
FROM ranked r
JOIN dim_department dd ON dd.department_key = r.department_key
GROUP BY dd.department_name, r.year_quarter
ORDER BY dd.department_name, r.year_quarter;
