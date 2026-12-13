-- One row per customer per month with the ARR in force that month (0 after churn).
CREATE OR REPLACE TABLE arr_by_month AS
WITH months AS (
    SELECT strftime(d, '%Y-%m') AS month
    FROM range(DATE '2024-01-01', DATE '2026-12-01', INTERVAL 1 MONTH) t(d)
),
grid AS (
    SELECT c.customer_id, c.plan, m.month
    FROM customers c
    JOIN months m ON m.month >= c.signup_month
)
SELECT
    g.customer_id,
    g.plan,
    g.month,
    COALESCE((
        SELECT e.arr_after
        FROM subscription_events e
        WHERE e.customer_id = g.customer_id AND e.month <= g.month
        ORDER BY e.month DESC, (e.event = 'churn') DESC
        LIMIT 1
    ), 0) AS arr
FROM grid g;
