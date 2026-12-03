-- SILVER: data bersih, bertipe benar, ter-deduplikasi, nilai sudah distandarisasi.
CREATE TABLE IF NOT EXISTS silver.customers
(
    customer_id UInt32,
    full_name   String,
    email       String,
    city        LowCardinality(String),
    province    LowCardinality(String),
    signup_date Date,
    gender      LowCardinality(String),
    _loaded_at  DateTime DEFAULT now()
)
ENGINE = MergeTree
ORDER BY customer_id;

CREATE TABLE IF NOT EXISTS silver.products
(
    product_id   UInt32,
    product_name String,
    category     LowCardinality(String),
    brand        LowCardinality(String),
    unit_price   Decimal(12, 2),
    cost_price   Decimal(12, 2),
    _loaded_at   DateTime DEFAULT now()
)
ENGINE = MergeTree
ORDER BY product_id;

CREATE TABLE IF NOT EXISTS silver.orders
(
    order_id       UInt32,
    customer_id    UInt32,
    order_ts       DateTime,
    order_date     Date,
    status         LowCardinality(String),
    payment_method LowCardinality(String),
    _loaded_at     DateTime DEFAULT now()
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(order_date)
ORDER BY (order_date, order_id);

CREATE TABLE IF NOT EXISTS silver.order_items
(
    order_item_id UInt32,
    order_id      UInt32,
    product_id    UInt32,
    quantity      UInt16,
    unit_price    Decimal(12, 2),
    discount_pct  Float32,
    _loaded_at    DateTime DEFAULT now()
)
ENGINE = MergeTree
ORDER BY (order_id, order_item_id);
