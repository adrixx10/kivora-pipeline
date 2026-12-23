-- Sales per day and country.
-- Contract: docs/data-contracts/daily_sales.md
-- The amounts are added in whole cents and written with two decimals.

DROP TABLE IF EXISTS daily_sales;
CREATE TABLE daily_sales AS
SELECT
    sale_day AS sales_date,
    country,
    COUNT(*) AS orders_count,
    printf('%d.%02d', SUM(gross_cents) / 100, SUM(gross_cents) % 100) AS gross_amount
FROM sales
GROUP BY sale_day, country
ORDER BY sales_date, country;
