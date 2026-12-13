-- Onboarding funnel: how many customers reach each milestone of the partner lifecycle,
-- and how fast "time to first partner deal" relates to keeping the customer.
CREATE OR REPLACE TABLE activation_funnel AS
SELECT step, customers, customers * 1.0 / MAX(customers) OVER () AS share_of_signups
FROM (
    SELECT 1 AS ord, 'Signed up'                AS step, COUNT(*) AS customers FROM customers
    UNION ALL SELECT 2, 'Connected CRM',            COUNT(crm_connected_month)          FROM customers
    UNION ALL SELECT 3, 'Invited first partner',    COUNT(first_partner_invited_month)  FROM customers
    UNION ALL SELECT 4, 'First deal registered',    COUNT(first_deal_month)             FROM customers
    UNION ALL SELECT 5, 'First partner payout',     COUNT(first_payout_month)           FROM customers
)
ORDER BY ord;

-- Customers old enough to have faced their first renewal: did they stay?
CREATE OR REPLACE TABLE retention_by_time_to_first_deal AS
WITH first_renewal AS (
    SELECT customer_id, MIN(month) AS month, BOOL_OR(event = 'churn') AS churned
    FROM subscription_events
    WHERE event <> 'new'
    GROUP BY customer_id
),
c AS (
    SELECT
        c.customer_id,
        CASE
            WHEN c.first_deal_month IS NULL THEN '4. No partner deal yet'
            WHEN datediff('month', strptime(c.signup_month || '-01', '%Y-%m-%d'),
                                    strptime(c.first_deal_month || '-01', '%Y-%m-%d')) <= 2 THEN '1. First deal within 90 days'
            WHEN datediff('month', strptime(c.signup_month || '-01', '%Y-%m-%d'),
                                    strptime(c.first_deal_month || '-01', '%Y-%m-%d')) <= 5 THEN '2. First deal in 4-6 months'
            ELSE '3. First deal after 6 months'
        END AS time_to_first_deal,
        f.churned
    FROM customers c
    JOIN first_renewal f USING (customer_id)
)
SELECT time_to_first_deal,
       COUNT(*) AS customers,
       1 - AVG(CASE WHEN churned THEN 1.0 ELSE 0 END) AS first_renewal_retention
FROM c
GROUP BY time_to_first_deal
ORDER BY time_to_first_deal;
