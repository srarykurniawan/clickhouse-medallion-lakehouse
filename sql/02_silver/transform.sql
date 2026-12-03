-- Bronze -> Silver. Full refresh (TRUNCATE + INSERT) sehingga idempotent.
-- Dedup: ambil baris dengan _ingested_at terbaru per business key (LIMIT 1 BY).

TRUNCATE TABLE silver.customers;

INSERT INTO silver.customers (customer_id, full_name, email, city, province, signup_date, gender)
SELECT
    toUInt32OrZero(b.customer_id)                                  AS customer_id,
    initcap(trim(b.full_name))                                     AS full_name,
    lower(trim(b.email))                                           AS email,
    if(trim(b.city) = '', 'Unknown', initcap(trim(b.city)))        AS city,
    if(trim(b.province) = '', 'Unknown', trim(b.province))         AS province,
    toDateOrZero(b.signup_date)                                    AS signup_date,
    multiIf(
        lower(trim(b.gender)) IN ('m', 'male', 'pria'), 'Male',
        lower(trim(b.gender)) IN ('f', 'female', 'wanita'), 'Female',
        'Unknown')                                                 AS gender
FROM bronze.customers AS b
WHERE toUInt32OrZero(b.customer_id) > 0
  AND toDateOrNull(b.signup_date) IS NOT NULL
ORDER BY customer_id, b._ingested_at DESC
LIMIT 1 BY customer_id;

TRUNCATE TABLE silver.products;

INSERT INTO silver.products (product_id, product_name, category, brand, unit_price, cost_price)
SELECT
    toUInt32OrZero(b.product_id)           AS product_id,
    trim(b.product_name)                   AS product_name,
    trim(b.category)                       AS category,
    trim(b.brand)                          AS brand,
    toDecimal64OrZero(b.unit_price, 2)     AS unit_price,
    toDecimal64OrZero(b.cost_price, 2)     AS cost_price
FROM bronze.products AS b
WHERE toUInt32OrZero(b.product_id) > 0
  AND toDecimal64OrZero(b.unit_price, 2) > 0
ORDER BY product_id, b._ingested_at DESC
LIMIT 1 BY product_id;

TRUNCATE TABLE silver.orders;

INSERT INTO silver.orders (order_id, customer_id, order_ts, order_date, status, payment_method)
SELECT
    toUInt32OrZero(b.order_id)                          AS order_id,
    toUInt32OrZero(b.customer_id)                       AS customer_id,
    parseDateTimeBestEffortOrZero(b.order_timestamp)    AS order_ts,
    toDate(order_ts)                                    AS order_date,
    multiIf(
        lower(trim(b.status)) IN ('completed', 'complete', 'done', 'delivered'), 'completed',
        lower(trim(b.status)) IN ('cancelled', 'canceled', 'cancel'), 'cancelled',
        lower(trim(b.status)) IN ('returned', 'return'), 'returned',
        lower(trim(b.status)) IN ('pending', 'processing'), 'pending',
        'unknown')                                      AS status,
    replaceRegexpAll(lower(trim(b.payment_method)), '[^a-z]+', '_') AS payment_method
FROM bronze.orders AS b
WHERE toUInt32OrZero(b.order_id) > 0
  AND toUInt32OrZero(b.customer_id) > 0
  AND parseDateTimeBestEffortOrZero(b.order_timestamp) > toDateTime('2000-01-01 00:00:00')
ORDER BY order_id, b._ingested_at DESC
LIMIT 1 BY order_id;

TRUNCATE TABLE silver.order_items;

INSERT INTO silver.order_items (order_item_id, order_id, product_id, quantity, unit_price, discount_pct)
SELECT
    toUInt32OrZero(b.order_item_id)                                        AS order_item_id,
    toUInt32OrZero(b.order_id)                                             AS order_id,
    toUInt32OrZero(b.product_id)                                           AS product_id,
    toUInt16OrZero(b.quantity)                                             AS quantity,
    toDecimal64OrZero(b.unit_price, 2)                                     AS unit_price,
    least(greatest(toFloat32OrZero(b.discount_pct), 0), 90)                AS discount_pct
FROM bronze.order_items AS b
WHERE toUInt32OrZero(b.order_item_id) > 0
  AND toUInt16OrZero(b.quantity) > 0
  AND toDecimal64OrZero(b.unit_price, 2) > 0
ORDER BY order_item_id, b._ingested_at DESC
LIMIT 1 BY order_item_id;
