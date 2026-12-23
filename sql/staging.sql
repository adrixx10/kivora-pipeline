-- Staging: types and duplicates.
-- Reads the raw_* tables loaded by kivora/ingest.py.

DROP TABLE IF EXISTS stg_orders;
CREATE TABLE stg_orders AS
SELECT DISTINCT
    order_id,
    customer_id,
    created_at,
    updated_at,
    status,
    currency,
    CAST(total_amount AS REAL) AS total_amount,
    substr(created_at, 1, 10)   AS order_date
FROM raw_orders;

DROP TABLE IF EXISTS stg_customers;
CREATE TABLE stg_customers AS
SELECT DISTINCT
    customer_id,
    name,
    country,
    signup_date
FROM raw_customers;

DROP TABLE IF EXISTS stg_payments;
CREATE TABLE stg_payments AS
SELECT
    payment_id,
    order_id,
    paid_at,
    method,
    status,
    CAST(amount AS REAL) AS amount
FROM raw_payments;

-- Common base of the sales (docs/specs/KIV-101/spec.md, R1 to R5, R13 and R15).
-- instant, madrid_day, is_amount, show_amount and to_cents come from kivora/values.py.

-- One row per order: its last version, or the last one received if any `updated_at` is
-- unreadable. `problem` says why it is not a sale: the first reason that applies.
DROP TABLE IF EXISTS current_orders;
CREATE TABLE current_orders AS
WITH versions AS (
    SELECT
        *,
        MAX(instant(updated_at) IS NULL) OVER (PARTITION BY order_id) AS undated,
        ROW_NUMBER() OVER (PARTITION BY order_id
                           ORDER BY instant(updated_at) DESC, _day DESC, _row DESC) AS by_update,
        ROW_NUMBER() OVER (PARTITION BY order_id
                           ORDER BY _day DESC, _row DESC) AS by_arrival
    FROM raw_orders
    WHERE order_id <> ''
),
current AS (
    SELECT
        *,
        (SELECT rate_to_eur FROM ref_fx_rates f WHERE f.currency = v.currency) AS rate_to_eur
    FROM versions v
    WHERE CASE WHEN undated THEN by_arrival ELSE by_update END = 1
)
SELECT
    order_id, customer_id, created_at, total_amount, currency, rate_to_eur, _day,
    CASE
        WHEN undated THEN 'invalid_date'
        WHEN status = 'cancelled' THEN 'order_cancelled'
        WHEN NOT EXISTS (SELECT 1 FROM raw_payments p
                         WHERE p.order_id = o.order_id AND p.status = 'captured')
            THEN 'order_not_paid'
        WHEN madrid_day(created_at) IS NULL THEN 'invalid_date'
        WHEN NOT is_amount(total_amount, 1) THEN 'invalid_amount'
        WHEN rate_to_eur IS NULL THEN 'unknown_currency'
    END AS problem
FROM current o;

-- Last country known for each customer: an empty one does not erase it.
DROP TABLE IF EXISTS customer_countries;
CREATE TABLE customer_countries AS
SELECT customer_id, country
FROM (
    SELECT
        customer_id,
        country,
        ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY _day DESC, _row DESC) AS latest
    FROM raw_customers
    WHERE customer_id <> '' AND country <> ''
)
WHERE latest = 1;

-- One row per sale. All the results come from here, so they count the same.
DROP TABLE IF EXISTS sales;
CREATE TABLE sales AS
SELECT
    o.order_id,
    COALESCE(NULLIF(o.customer_id, ''), 'UNKNOWN') AS customer_id,
    COALESCE(c.country, 'UNKNOWN')                 AS country,
    madrid_day(o.created_at)                       AS sale_day,
    instant(o.created_at)                          AS created,
    o.total_amount                                 AS amount,
    o.currency,
    to_cents(o.total_amount, o.rate_to_eur)        AS gross_cents
FROM current_orders o
LEFT JOIN customer_countries c ON c.customer_id = o.customer_id
WHERE o.problem IS NULL;

-- Why every other order is not a sale. The refunds need it.
DROP TABLE IF EXISTS order_status;
CREATE TABLE order_status AS
SELECT
    order_id,
    CASE WHEN problem IN ('order_cancelled', 'order_not_paid') THEN problem
         ELSE 'order_rejected' END AS reason
FROM current_orders
WHERE problem IS NOT NULL;

-- Records that cannot be used because of a data problem. Cancelled and unpaid orders are
-- not one: they are normal business.
DROP TABLE IF EXISTS rejected;
CREATE TABLE rejected AS
SELECT
    'orders'                     AS source,
    order_id                     AS record_id,
    problem                      AS reason,
    _day                         AS day,
    show_amount(total_amount, 1) AS amount,
    currency
FROM current_orders
WHERE problem NOT IN ('order_cancelled', 'order_not_paid')
UNION ALL
SELECT 'orders', '', 'missing_id', _day, show_amount(total_amount, 1), currency
FROM raw_orders
WHERE order_id = '';
