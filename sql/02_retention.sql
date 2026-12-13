-- Trailing-12-month net revenue retention (NRR), gross revenue retention (GRR) and logo retention.
-- For each month M: take every customer paying 12 months earlier, compare their ARR then and now.
CREATE OR REPLACE TABLE retention_monthly AS
WITH pairs AS (
    SELECT
        now.month,
        start.customer_id,
        start.arr AS start_arr,
        now.arr  AS end_arr
    FROM arr_by_month start
    JOIN arr_by_month now
      ON now.customer_id = start.customer_id
     AND strptime(now.month || '-01', '%Y-%m-%d')
         = strptime(start.month || '-01', '%Y-%m-%d') + INTERVAL 12 MONTH
    WHERE start.arr > 0
)
SELECT
    month,
    COUNT(*)                                             AS customers_at_start,
    SUM(start_arr)                                       AS start_arr,
    SUM(end_arr)                                         AS end_arr,
    SUM(end_arr) / SUM(start_arr)                        AS nrr,
    SUM(LEAST(end_arr, start_arr)) / SUM(start_arr)      AS grr,
    AVG(CASE WHEN end_arr > 0 THEN 1.0 ELSE 0 END)       AS logo_retention,
    SUM(GREATEST(end_arr - start_arr, 0))                AS expansion_arr,
    SUM(CASE WHEN end_arr = 0 THEN start_arr ELSE 0 END) AS churned_arr
FROM pairs
WHERE month >= '2025-06'
GROUP BY month
ORDER BY month;
