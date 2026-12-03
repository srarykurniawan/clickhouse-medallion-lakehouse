-- CDC Bronze -> Silver. Keep the latest Kafka event per key and discard deletes.

TRUNCATE TABLE silver.customers;

INSERT INTO silver.customers (customer_id, full_name, email, city, province, signup_date, gender)
WITH latest AS
(
    SELECT
        if(JSONExtractString(event, 'after', 'customer_id') = '',
           JSONExtractString(event, 'before', 'customer_id'),
           JSONExtractString(event, 'after', 'customer_id')) AS record_id,
        argMax(event, tuple(kafka_partition, kafka_offset)) AS latest_event
    FROM bronze.cdc_event_payload
    WHERE topic = 'ecommerce.public.customers'
      AND (JSONExtractString(event, 'after', 'customer_id') != ''
           OR JSONExtractString(event, 'before', 'customer_id') != '')
    GROUP BY record_id
)
SELECT
    toUInt32OrZero(JSONExtractString(latest_event, 'after', 'customer_id')) AS customer_id,
    initcap(trim(JSONExtractString(latest_event, 'after', 'full_name'))) AS full_name,
    lower(trim(JSONExtractString(latest_event, 'after', 'email'))) AS email,
    if(trim(JSONExtractString(latest_event, 'after', 'city')) = '', 'Unknown',
       initcap(trim(JSONExtractString(latest_event, 'after', 'city')))) AS city,
    if(trim(JSONExtractString(latest_event, 'after', 'province')) = '', 'Unknown',
       trim(JSONExtractString(latest_event, 'after', 'province'))) AS province,
    if(
        match(JSONExtractString(latest_event, 'after', 'signup_date'), '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'),
        toDateOrZero(JSONExtractString(latest_event, 'after', 'signup_date')),
        addDays(toDate('1970-01-01'), toInt32OrZero(JSONExtractString(latest_event, 'after', 'signup_date')))
    ) AS signup_date,
    multiIf(
        lower(trim(JSONExtractString(latest_event, 'after', 'gender'))) IN ('m', 'male', 'pria'), 'Male',
        lower(trim(JSONExtractString(latest_event, 'after', 'gender'))) IN ('f', 'female', 'wanita'), 'Female',
        'Unknown'
    ) AS gender
FROM latest
WHERE JSONExtractString(latest_event, 'op') != 'd'
  AND toUInt32OrZero(JSONExtractString(latest_event, 'after', 'customer_id')) > 0;

TRUNCATE TABLE silver.products;

INSERT INTO silver.products (product_id, product_name, category, brand, unit_price, cost_price)
WITH latest AS
(
    SELECT
        if(JSONExtractString(event, 'after', 'product_id') = '',
           JSONExtractString(event, 'before', 'product_id'),
           JSONExtractString(event, 'after', 'product_id')) AS record_id,
        argMax(event, tuple(kafka_partition, kafka_offset)) AS latest_event
    FROM bronze.cdc_event_payload
    WHERE topic = 'ecommerce.public.products'
      AND (JSONExtractString(event, 'after', 'product_id') != ''
           OR JSONExtractString(event, 'before', 'product_id') != '')
    GROUP BY record_id
)
SELECT
    toUInt32OrZero(JSONExtractString(latest_event, 'after', 'product_id')) AS product_id,
    trim(JSONExtractString(latest_event, 'after', 'product_name')) AS product_name,
    trim(JSONExtractString(latest_event, 'after', 'category')) AS category,
    trim(JSONExtractString(latest_event, 'after', 'brand')) AS brand,
    toDecimal64OrZero(JSONExtractString(latest_event, 'after', 'unit_price'), 2) AS unit_price,
    toDecimal64OrZero(JSONExtractString(latest_event, 'after', 'cost_price'), 2) AS cost_price
FROM latest
WHERE JSONExtractString(latest_event, 'op') != 'd'
  AND toUInt32OrZero(JSONExtractString(latest_event, 'after', 'product_id')) > 0
  AND toDecimal64OrZero(JSONExtractString(latest_event, 'after', 'unit_price'), 2) > 0;

TRUNCATE TABLE silver.orders;

INSERT INTO silver.orders (order_id, customer_id, order_ts, order_date, status, payment_method)
WITH latest AS
(
    SELECT
        if(JSONExtractString(event, 'after', 'order_id') = '',
           JSONExtractString(event, 'before', 'order_id'),
           JSONExtractString(event, 'after', 'order_id')) AS record_id,
        argMax(event, tuple(kafka_partition, kafka_offset)) AS latest_event
    FROM bronze.cdc_event_payload
    WHERE topic = 'ecommerce.public.orders'
      AND (JSONExtractString(event, 'after', 'order_id') != ''
           OR JSONExtractString(event, 'before', 'order_id') != '')
    GROUP BY record_id
)
SELECT
    toUInt32OrZero(JSONExtractString(latest_event, 'after', 'order_id')) AS order_id,
    toUInt32OrZero(JSONExtractString(latest_event, 'after', 'customer_id')) AS customer_id,
    if(
        match(JSONExtractString(latest_event, 'after', 'order_timestamp'), '^[0-9]{10,}$'),
        toDateTime(intDiv(toInt64OrZero(JSONExtractString(latest_event, 'after', 'order_timestamp')), 1000000)),
        parseDateTimeBestEffortOrZero(JSONExtractString(latest_event, 'after', 'order_timestamp'))
    ) AS order_ts,
    toDate(order_ts) AS order_date,
    multiIf(
        lower(trim(JSONExtractString(latest_event, 'after', 'status'))) IN ('completed', 'complete', 'done', 'delivered'), 'completed',
        lower(trim(JSONExtractString(latest_event, 'after', 'status'))) IN ('cancelled', 'canceled', 'cancel'), 'cancelled',
        lower(trim(JSONExtractString(latest_event, 'after', 'status'))) IN ('returned', 'return'), 'returned',
        lower(trim(JSONExtractString(latest_event, 'after', 'status'))) IN ('pending', 'processing'), 'pending',
        'unknown'
    ) AS status,
    replaceRegexpAll(lower(trim(JSONExtractString(latest_event, 'after', 'payment_method'))), '[^a-z]+', '_') AS payment_method
FROM latest
WHERE JSONExtractString(latest_event, 'op') != 'd'
  AND toUInt32OrZero(JSONExtractString(latest_event, 'after', 'order_id')) > 0
  AND toUInt32OrZero(JSONExtractString(latest_event, 'after', 'customer_id')) > 0
  AND order_ts > toDateTime('2000-01-01 00:00:00');

TRUNCATE TABLE silver.order_items;

INSERT INTO silver.order_items (order_item_id, order_id, product_id, quantity, unit_price, discount_pct)
WITH latest AS
(
    SELECT
        if(JSONExtractString(event, 'after', 'order_item_id') = '',
           JSONExtractString(event, 'before', 'order_item_id'),
           JSONExtractString(event, 'after', 'order_item_id')) AS record_id,
        argMax(event, tuple(kafka_partition, kafka_offset)) AS latest_event
    FROM bronze.cdc_event_payload
    WHERE topic = 'ecommerce.public.order_items'
      AND (JSONExtractString(event, 'after', 'order_item_id') != ''
           OR JSONExtractString(event, 'before', 'order_item_id') != '')
    GROUP BY record_id
)
SELECT
    toUInt32OrZero(JSONExtractString(latest_event, 'after', 'order_item_id')) AS order_item_id,
    toUInt32OrZero(JSONExtractString(latest_event, 'after', 'order_id')) AS order_id,
    toUInt32OrZero(JSONExtractString(latest_event, 'after', 'product_id')) AS product_id,
    toUInt16OrZero(JSONExtractString(latest_event, 'after', 'quantity')) AS quantity,
    toDecimal64OrZero(JSONExtractString(latest_event, 'after', 'unit_price'), 2) AS unit_price,
    least(greatest(toFloat32OrZero(JSONExtractString(latest_event, 'after', 'discount_pct')), 0), 90) AS discount_pct
FROM latest
WHERE JSONExtractString(latest_event, 'op') != 'd'
  AND toUInt32OrZero(JSONExtractString(latest_event, 'after', 'order_item_id')) > 0
  AND toUInt16OrZero(JSONExtractString(latest_event, 'after', 'quantity')) > 0
  AND toDecimal64OrZero(JSONExtractString(latest_event, 'after', 'unit_price'), 2) > 0;
