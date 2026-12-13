-- Health-score inputs for every renewal decision, measured in the 3 months that end
-- 2 months BEFORE the renewal (so the score is an early warning, not a hindsight label).
-- Each metric is ranked within the customer's plan, so a Starter account is compared with Starter accounts.
CREATE OR REPLACE TABLE renewal_features AS
WITH decisions AS (
    SELECT customer_id, month AS renewal_month, (event = 'churn') AS churned
    FROM subscription_events
    WHERE event IN ('renewal', 'expansion', 'contraction', 'churn')
),
windowed AS (
    SELECT
        d.customer_id, d.renewal_month, d.churned, c.plan, c.stripe_connected,
        AVG(u.active_partners)         AS active_partners,
        AVG(u.deals_registered)        AS deals,
        AVG(u.referrals_submitted)     AS referrals,
        AVG(u.payouts_processed)       AS payouts,
        AVG(u.partner_sourced_revenue) AS partner_revenue,
        AVG(u.admin_logins)            AS logins,
        AVG(u.ai_agent_runs)           AS ai_runs,
        AVG(u.support_tickets)         AS tickets,
        AVG(u.active_seats)            AS seats
    FROM decisions d
    JOIN customers c USING (customer_id)
    JOIN monthly_usage u
      ON u.customer_id = d.customer_id
     AND strptime(u.month || '-01', '%Y-%m-%d')
         BETWEEN strptime(d.renewal_month || '-01', '%Y-%m-%d') - INTERVAL 4 MONTH
             AND strptime(d.renewal_month || '-01', '%Y-%m-%d') - INTERVAL 2 MONTH
    GROUP BY ALL
)
SELECT
    *,
    -- 0-100 component scores (percent rank within plan)
    100 * (0.5 * PERCENT_RANK() OVER (PARTITION BY plan ORDER BY active_partners)
         + 0.5 * PERCENT_RANK() OVER (PARTITION BY plan ORDER BY deals + referrals))       AS partner_activity,
    100 * (0.6 * PERCENT_RANK() OVER (PARTITION BY plan ORDER BY logins)
         + 0.4 * PERCENT_RANK() OVER (PARTITION BY plan ORDER BY ai_runs))                 AS product_adoption,
    100 * (0.5 * PERCENT_RANK() OVER (PARTITION BY plan ORDER BY payouts)
         + 0.3 * PERCENT_RANK() OVER (PARTITION BY plan ORDER BY partner_revenue)
         + 0.2 * CASE WHEN stripe_connected THEN 1 ELSE 0 END)                              AS value_delivered,
    100 * (0.7 * (1 - PERCENT_RANK() OVER (PARTITION BY plan ORDER BY tickets))
         + 0.3 * PERCENT_RANK() OVER (PARTITION BY plan ORDER BY seats))                   AS relationship
FROM windowed;
