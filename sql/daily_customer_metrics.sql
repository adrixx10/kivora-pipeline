-- Purchases and refunds per customer and day (docs/specs/KIV-101/spec.md, R11 and R12).
-- Sales and refunds are added up separately before joining them: a direct JOIN between
-- orders and refunds would multiply the amounts.
-- The amounts are added in whole cents and written with two decimals.

DROP TABLE IF EXISTS daily_customer_metrics;
CREATE TABLE daily_customer_metrics AS
WITH movements AS (
    SELECT
        sale_day         AS metric_date,
        customer_id,
        COUNT(*)         AS orders_count,
        SUM(gross_cents) AS gross,
        0                AS refunded,
        0                AS refunds_count
    FROM sales
    GROUP BY sale_day, customer_id
    UNION ALL
    SELECT refund_day, customer_id, 0, 0, SUM(refund_cents), COUNT(*)
    FROM accepted_refunds
    GROUP BY refund_day, customer_id
),
days AS (
    SELECT
        metric_date,
        customer_id,
        SUM(orders_count)           AS orders_count,
        SUM(gross)                  AS gross,
        SUM(refunded)               AS refunded,
        SUM(gross) - SUM(refunded)  AS net,
        SUM(refunds_count)          AS refunds_count
    FROM movements
    GROUP BY metric_date, customer_id
),
-- Every customer here has some sale, and the same country in all of them.
countries AS (
    SELECT customer_id, MAX(country) AS country
    FROM sales
    GROUP BY customer_id
)
SELECT
    d.metric_date,
    d.customer_id,
    c.country,
    d.orders_count,
    printf('%d.%02d', d.gross / 100, d.gross % 100)       AS gross_amount,
    printf('%d.%02d', d.refunded / 100, d.refunded % 100) AS refunded_amount,
    -- The sign goes apart: -50 cents are 0 whole euros, which would lose it.
    printf('%s%d.%02d', CASE WHEN d.net < 0 THEN '-' ELSE '' END,
           ABS(d.net) / 100, ABS(d.net) % 100)            AS net_amount,
    d.refunds_count,
    (SELECT MAX(s.sale_day) FROM sales s
     WHERE s.customer_id = d.customer_id
       AND s.sale_day <= d.metric_date)                   AS last_purchase_date
FROM days d
JOIN countries c ON c.customer_id = d.customer_id
ORDER BY d.metric_date, d.customer_id;
