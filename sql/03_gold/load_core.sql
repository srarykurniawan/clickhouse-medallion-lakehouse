-- Silver -> Gold (dimensi + fact). Full refresh, idempotent.

TRUNCATE TABLE gold.dim_date;

INSERT INTO gold.dim_date
SELECT
    toYYYYMMDD(d)                 AS date_key,
    d                             AS full_date,
    toYear(d)                     AS year,
    toQuarter(d)                  AS quarter,
    toMonth(d)                    AS month,
    formatDateTime(d, '%M')       AS month_name,
    toStartOfMonth(d)             AS month_start,
    toDayOfWeek(d)                AS day_of_week,
    formatDateTime(d, '%W')       AS day_name,
    toDayOfWeek(d) IN (6, 7)      AS is_weekend
FROM (SELECT toDate('2024-01-01') + number AS d FROM numbers(1500));

TRUNCATE TABLE gold.dim_customer;

INSERT INTO gold.dim_customer
SELECT customer_id, full_name, email, city, province, gender, signup_date
FROM silver.customers;

TRUNCATE TABLE gold.dim_product;

INSERT INTO gold.dim_product
SELECT
    product_id, product_name, category, brand, unit_price, cost_price,
    round((toFloat64(unit_price) - toFloat64(cost_price)) / toFloat64(unit_price) * 100, 2) AS margin_pct
FROM silver.products;

TRUNCATE TABLE gold.fact_sales;

INSERT INTO gold.fact_sales
SELECT
    oi.order_item_id,
    oi.order_id,
    toYYYYMMDD(o.order_date)                                                        AS date_key,
    o.order_date,
    o.order_ts,
    o.customer_id,
    oi.product_id,
    o.status,
    o.payment_method,
    oi.quantity,
    oi.unit_price,
    toDecimal64(oi.quantity * toFloat64(oi.unit_price), 2)                          AS gross_revenue,
    toDecimal64(round(oi.quantity * toFloat64(oi.unit_price) * oi.discount_pct / 100, 2), 2) AS discount_amount,
    gross_revenue - discount_amount                                                 AS net_revenue,
    toDecimal64(oi.quantity * toFloat64(p.cost_price), 2)                           AS cost_amount,
    net_revenue - cost_amount                                                       AS gross_profit
FROM silver.order_items AS oi
INNER JOIN silver.orders    AS o ON oi.order_id   = o.order_id
INNER JOIN silver.products  AS p ON oi.product_id = p.product_id
INNER JOIN silver.customers AS c ON o.customer_id = c.customer_id;
