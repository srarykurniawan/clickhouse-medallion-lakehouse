-- Gold fact/dim -> Data marts. Revenue hanya menghitung order berstatus 'completed'.

TRUNCATE TABLE gold.mart_daily_sales;

INSERT INTO gold.mart_daily_sales
SELECT
    order_date,
    uniqExact(order_id)                           AS total_orders,
    uniqExactIf(order_id, status = 'completed')   AS completed_orders,
    uniqExactIf(order_id, status = 'cancelled')   AS cancelled_orders,
    uniqExactIf(order_id, status = 'returned')    AS returned_orders,
    sumIf(quantity, status = 'completed')         AS units_sold,
    sumIf(net_revenue, status = 'completed')      AS net_revenue,
    sumIf(gross_profit, status = 'completed')     AS gross_profit
FROM gold.fact_sales
GROUP BY order_date;

TRUNCATE TABLE gold.mart_monthly_kpi;

INSERT INTO gold.mart_monthly_kpi
SELECT
    month, total_orders, completed_orders, active_customers, net_revenue, gross_profit,
    round(toFloat64(gross_profit) / greatest(toFloat64(net_revenue), 1) * 100, 2)  AS gross_margin_pct,
    round(toFloat64(net_revenue) / greatest(completed_orders, 1), 2)               AS avg_order_value,
    round(cancelled_orders * 100.0 / greatest(total_orders, 1), 2)                 AS cancel_rate_pct,
    if(prev_revenue = 0, NULL, round((toFloat64(net_revenue) - prev_revenue) / prev_revenue * 100, 2)) AS mom_growth_pct
FROM
(
    SELECT
        month, total_orders, completed_orders, cancelled_orders, active_customers, net_revenue, gross_profit,
        lagInFrame(toFloat64(net_revenue), 1, 0.0) OVER (
            ORDER BY month ASC ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
        ) AS prev_revenue
    FROM
    (
        SELECT
            toStartOfMonth(order_date)                      AS month,
            uniqExact(order_id)                             AS total_orders,
            uniqExactIf(order_id, status = 'completed')     AS completed_orders,
            uniqExactIf(order_id, status = 'cancelled')     AS cancelled_orders,
            uniqExactIf(customer_id, status = 'completed')  AS active_customers,
            sumIf(net_revenue, status = 'completed')        AS net_revenue,
            sumIf(gross_profit, status = 'completed')       AS gross_profit
        FROM gold.fact_sales
        GROUP BY month
    )
);

TRUNCATE TABLE gold.mart_category_performance;

INSERT INTO gold.mart_category_performance
SELECT
    toStartOfMonth(f.order_date)                                    AS month,
    p.category                                                      AS category,
    uniqExact(f.order_id)                                           AS orders,
    sum(f.quantity)                                                 AS units_sold,
    sum(f.net_revenue)                                              AS net_revenue,
    sum(f.gross_profit)                                             AS gross_profit,
    round(toFloat64(sum(f.gross_profit)) / greatest(toFloat64(sum(f.net_revenue)), 1) * 100, 2) AS gross_margin_pct
FROM gold.fact_sales AS f
INNER JOIN gold.dim_product AS p ON f.product_id = p.product_id
WHERE f.status = 'completed'
GROUP BY month, category;

TRUNCATE TABLE gold.mart_product_performance;

INSERT INTO gold.mart_product_performance
SELECT
    product_id, product_name, category, brand, units_sold, net_revenue, gross_profit,
    round(toFloat64(gross_profit) / greatest(toFloat64(net_revenue), 1) * 100, 2) AS gross_margin_pct,
    toUInt32(row_number() OVER (ORDER BY net_revenue DESC))                       AS revenue_rank
FROM
(
    SELECT
        p.product_id AS product_id, p.product_name AS product_name, p.category AS category, p.brand AS brand,
        sum(f.quantity) AS units_sold, sum(f.net_revenue) AS net_revenue, sum(f.gross_profit) AS gross_profit
    FROM gold.fact_sales AS f
    INNER JOIN gold.dim_product AS p ON f.product_id = p.product_id
    WHERE f.status = 'completed'
    GROUP BY p.product_id, p.product_name, p.category, p.brand
);

TRUNCATE TABLE gold.mart_customer_rfm;

INSERT INTO gold.mart_customer_rfm
SELECT
    customer_id, last_order_date, recency_days, frequency, monetary, r_score, f_score, m_score,
    multiIf(
        r_score >= 4 AND f_score >= 4 AND m_score >= 4, 'Champions',
        r_score >= 3 AND f_score >= 3, 'Loyal',
        r_score >= 4 AND f_score <= 2, 'New Customers',
        r_score <= 2 AND f_score >= 3, 'At Risk',
        r_score <= 2 AND f_score <= 2, 'Lost',
        'Potential') AS segment
FROM
(
    SELECT
        customer_id, last_order_date, recency_days, frequency, monetary,
        toUInt8(intDiv((row_number() OVER (ORDER BY recency_days DESC) - 1) * 5, count() OVER ()) + 1) AS r_score,
        toUInt8(intDiv((row_number() OVER (ORDER BY frequency ASC)     - 1) * 5, count() OVER ()) + 1) AS f_score,
        toUInt8(intDiv((row_number() OVER (ORDER BY monetary ASC)      - 1) * 5, count() OVER ()) + 1) AS m_score
    FROM
    (
        SELECT
            customer_id,
            max(order_date)                                                                    AS last_order_date,
            toUInt32(dateDiff('day', max(order_date), (SELECT max(order_date) FROM gold.fact_sales))) AS recency_days,
            toUInt32(uniqExact(order_id))                                                      AS frequency,
            sum(net_revenue)                                                                   AS monetary
        FROM gold.fact_sales
        WHERE status = 'completed'
        GROUP BY customer_id
    )
);

TRUNCATE TABLE gold.mart_province_sales;

INSERT INTO gold.mart_province_sales
SELECT
    c.province                                  AS province,
    uniqExact(f.customer_id)                    AS customers,
    uniqExact(f.order_id)                       AS orders,
    sum(f.net_revenue)                          AS net_revenue
FROM gold.fact_sales AS f
INNER JOIN gold.dim_customer AS c ON f.customer_id = c.customer_id
WHERE f.status = 'completed'
GROUP BY province;
