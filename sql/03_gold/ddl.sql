-- GOLD: star schema (dimensi + fact) dan data mart siap konsumsi BI.

-- ===== Dimensions =====
CREATE TABLE IF NOT EXISTS gold.dim_date
(
    date_key     UInt32,
    full_date    Date,
    year         UInt16,
    quarter      UInt8,
    month        UInt8,
    month_name   LowCardinality(String),
    month_start  Date,
    day_of_week  UInt8,
    day_name     LowCardinality(String),
    is_weekend   UInt8
)
ENGINE = MergeTree
ORDER BY date_key;

CREATE TABLE IF NOT EXISTS gold.dim_customer
(
    customer_id UInt32,
    full_name   String,
    email       String,
    city        LowCardinality(String),
    province    LowCardinality(String),
    gender      LowCardinality(String),
    signup_date Date
)
ENGINE = MergeTree
ORDER BY customer_id;

CREATE TABLE IF NOT EXISTS gold.dim_product
(
    product_id   UInt32,
    product_name String,
    category     LowCardinality(String),
    brand        LowCardinality(String),
    unit_price   Decimal(12, 2),
    cost_price   Decimal(12, 2),
    margin_pct   Float64
)
ENGINE = MergeTree
ORDER BY product_id;

-- ===== Fact (grain: 1 baris = 1 order item) =====
CREATE TABLE IF NOT EXISTS gold.fact_sales
(
    order_item_id   UInt32,
    order_id        UInt32,
    date_key        UInt32,
    order_date      Date,
    order_ts        DateTime,
    customer_id     UInt32,
    product_id      UInt32,
    status          LowCardinality(String),
    payment_method  LowCardinality(String),
    quantity        UInt16,
    unit_price      Decimal(12, 2),
    gross_revenue   Decimal(14, 2),
    discount_amount Decimal(14, 2),
    net_revenue     Decimal(14, 2),
    cost_amount     Decimal(14, 2),
    gross_profit    Decimal(14, 2)
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(order_date)
ORDER BY (order_date, product_id, customer_id, order_item_id);

-- ===== Data marts =====
CREATE TABLE IF NOT EXISTS gold.mart_daily_sales
(
    order_date       Date,
    total_orders     UInt32,
    completed_orders UInt32,
    cancelled_orders UInt32,
    returned_orders  UInt32,
    units_sold       UInt64,
    net_revenue      Decimal(18, 2),
    gross_profit     Decimal(18, 2)
)
ENGINE = MergeTree
ORDER BY order_date;

CREATE TABLE IF NOT EXISTS gold.mart_monthly_kpi
(
    month            Date,
    total_orders     UInt32,
    completed_orders UInt32,
    active_customers UInt32,
    net_revenue      Decimal(18, 2),
    gross_profit     Decimal(18, 2),
    gross_margin_pct Float64,
    avg_order_value  Float64,
    cancel_rate_pct  Float64,
    mom_growth_pct   Nullable(Float64)
)
ENGINE = MergeTree
ORDER BY month;

CREATE TABLE IF NOT EXISTS gold.mart_category_performance
(
    month            Date,
    category         LowCardinality(String),
    orders           UInt32,
    units_sold       UInt64,
    net_revenue      Decimal(18, 2),
    gross_profit     Decimal(18, 2),
    gross_margin_pct Float64
)
ENGINE = MergeTree
ORDER BY (month, category);

CREATE TABLE IF NOT EXISTS gold.mart_product_performance
(
    product_id       UInt32,
    product_name     String,
    category         LowCardinality(String),
    brand            LowCardinality(String),
    units_sold       UInt64,
    net_revenue      Decimal(18, 2),
    gross_profit     Decimal(18, 2),
    gross_margin_pct Float64,
    revenue_rank     UInt32
)
ENGINE = MergeTree
ORDER BY revenue_rank;

CREATE TABLE IF NOT EXISTS gold.mart_customer_rfm
(
    customer_id     UInt32,
    last_order_date Date,
    recency_days    UInt32,
    frequency       UInt32,
    monetary        Decimal(18, 2),
    r_score         UInt8,
    f_score         UInt8,
    m_score         UInt8,
    segment         LowCardinality(String)
)
ENGINE = MergeTree
ORDER BY customer_id;

CREATE TABLE IF NOT EXISTS gold.mart_province_sales
(
    province    LowCardinality(String),
    customers   UInt32,
    orders      UInt32,
    net_revenue Decimal(18, 2)
)
ENGINE = MergeTree
ORDER BY province;
