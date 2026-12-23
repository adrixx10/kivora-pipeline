-- The 10 customers who bought the most over the whole period
-- (docs/specs/KIV-101/spec.md, R19).
-- The amounts are added and compared in whole cents and written with two decimals.

DROP TABLE IF EXISTS top_customers;
CREATE TABLE top_customers AS
SELECT
    customer_id,
    COUNT(*) AS orders_count,
    printf('%d.%02d', SUM(gross_cents) / 100, SUM(gross_cents) % 100) AS gross_amount
FROM sales
GROUP BY customer_id
ORDER BY SUM(gross_cents) DESC, customer_id
LIMIT 10;
