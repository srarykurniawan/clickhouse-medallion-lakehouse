-- BRONZE: data mentah apa adanya (semua kolom String) + kolom lineage.
-- Append-only. Setiap load punya _batch_id sehingga bisa diaudit / di-replay.
CREATE TABLE IF NOT EXISTS bronze.customers
(
    customer_id  String,
    full_name    String,
    email        String,
    city         String,
    province     String,
    signup_date  String,
    gender       String,
    _source_file LowCardinality(String),
    _batch_id    String,
    _ingested_at DateTime DEFAULT now()
)
ENGINE = MergeTree
ORDER BY (_batch_id, customer_id)
TTL _ingested_at + INTERVAL 180 DAY;

CREATE TABLE IF NOT EXISTS bronze.products
(
    product_id   String,
    product_name String,
    category     String,
    brand        String,
    unit_price   String,
    cost_price   String,
    _source_file LowCardinality(String),
    _batch_id    String,
    _ingested_at DateTime DEFAULT now()
)
ENGINE = MergeTree
ORDER BY (_batch_id, product_id)
TTL _ingested_at + INTERVAL 180 DAY;

CREATE TABLE IF NOT EXISTS bronze.orders
(
    order_id        String,
    customer_id     String,
    order_timestamp String,
    status          String,
    payment_method  String,
    _source_file    LowCardinality(String),
    _batch_id       String,
    _ingested_at    DateTime DEFAULT now()
)
ENGINE = MergeTree
ORDER BY (_batch_id, order_id)
TTL _ingested_at + INTERVAL 180 DAY;

CREATE TABLE IF NOT EXISTS bronze.order_items
(
    order_item_id String,
    order_id      String,
    product_id    String,
    quantity      String,
    unit_price    String,
    discount_pct  String,
    _source_file  LowCardinality(String),
    _batch_id     String,
    _ingested_at  DateTime DEFAULT now()
)
ENGINE = MergeTree
ORDER BY (_batch_id, order_item_id)
TTL _ingested_at + INTERVAL 180 DAY;
