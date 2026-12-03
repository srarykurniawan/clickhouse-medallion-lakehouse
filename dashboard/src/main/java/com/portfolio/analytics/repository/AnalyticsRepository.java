package com.portfolio.analytics.repository;

import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

import com.portfolio.analytics.model.Models.CategoryPerformance;
import com.portfolio.analytics.model.Models.KpiSummary;
import com.portfolio.analytics.model.Models.MonthlyKpi;
import com.portfolio.analytics.model.Models.PipelineStatus;
import com.portfolio.analytics.model.Models.ProductPerformance;
import com.portfolio.analytics.model.Models.ProvinceSales;
import com.portfolio.analytics.model.Models.RecentCdcEvent;
import com.portfolio.analytics.model.Models.SegmentSummary;

@Repository
public class AnalyticsRepository {

    private final JdbcTemplate jdbc;

    public AnalyticsRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    private static Double nullableDouble(ResultSet rs, String col) throws SQLException {
        double value = rs.getDouble(col);
        return rs.wasNull() ? null : value;
    }

    private static String dateConditions(String alias, LocalDate from, LocalDate to) {
        StringBuilder conditions = new StringBuilder("1 = 1");
        if (from != null) {
            conditions.append(" AND ").append(alias).append(".order_date >= toDate('").append(from).append("')");
        }
        if (to != null) {
            conditions.append(" AND ").append(alias).append(".order_date <= toDate('").append(to).append("')");
        }
        return conditions.toString();
    }

    public KpiSummary kpiSummary(LocalDate from, LocalDate to) {
        double[] totals = jdbc.queryForObject("""
                SELECT toFloat64(sumIf(f.net_revenue, f.status = 'completed')) AS revenue,
                       toFloat64(sumIf(f.gross_profit, f.status = 'completed')) AS profit,
                       uniqExactIf(f.order_id, f.status = 'completed') AS orders,
                       uniqExactIf(f.customer_id, f.status = 'completed') AS customers
                FROM gold.fact_sales AS f
                WHERE %s
                """.formatted(dateConditions("f", from, to)),
                (rs, i) -> new double[]{
                        rs.getDouble("revenue"),
                        rs.getDouble("profit"),
                        rs.getDouble("orders"),
                        rs.getDouble("customers")
                });

        List<MonthlyKpi> monthly = monthlyKpi(from, to);
        MonthlyKpi latest = monthly.isEmpty() ? null : monthly.get(monthly.size() - 1);
        double revenue = totals[0];
        double profit = totals[1];
        long orders = (long) totals[2];
        return new KpiSummary(
                revenue,
                profit,
                revenue == 0 ? 0 : Math.round(profit / revenue * 10000) / 100.0,
                orders,
                (long) totals[3],
                orders == 0 ? 0 : Math.round(revenue / orders),
                latest == null ? "" : latest.month(),
                latest == null ? 0 : latest.netRevenue(),
                latest == null ? null : latest.momGrowthPct());
    }

    public List<MonthlyKpi> monthlyKpi(LocalDate from, LocalDate to) {
        String query = """
                SELECT formatDateTime(month, '%Y-%m') AS month_label,
                       toFloat64(net_revenue) AS net_revenue,
                       toFloat64(gross_profit) AS gross_profit,
                       completed_orders, active_customers,
                       round(toFloat64(gross_profit) / greatest(toFloat64(net_revenue), 1) * 100, 2) AS gross_margin_pct,
                       round(toFloat64(net_revenue) / greatest(completed_orders, 1), 2) AS avg_order_value,
                       round(cancelled_orders * 100.0 / greatest(total_orders, 1), 2) AS cancel_rate_pct,
                       if(previous_revenue = 0, NULL,
                          round((toFloat64(net_revenue) - previous_revenue) / previous_revenue * 100, 2)) AS mom_growth_pct
                FROM
                (
                    SELECT *,
                           lagInFrame(toFloat64(net_revenue), 1, 0.0) OVER (
                               ORDER BY month ASC ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
                           ) AS previous_revenue
                    FROM
                    (
                        SELECT toStartOfMonth(f.order_date) AS month,
                               uniqExact(f.order_id) AS total_orders,
                               uniqExactIf(f.order_id, f.status = 'completed') AS completed_orders,
                               uniqExactIf(f.order_id, f.status = 'cancelled') AS cancelled_orders,
                               uniqExactIf(f.customer_id, f.status = 'completed') AS active_customers,
                               sumIf(f.net_revenue, f.status = 'completed') AS net_revenue,
                               sumIf(f.gross_profit, f.status = 'completed') AS gross_profit
                        FROM gold.fact_sales AS f
                        WHERE __DATE_CONDITIONS__
                        GROUP BY month
                    )
                )
                ORDER BY month
                """.replace("__DATE_CONDITIONS__", dateConditions("f", from, to));
        return jdbc.query(query, (rs, i) -> new MonthlyKpi(
                rs.getString("month_label"),
                rs.getDouble("net_revenue"),
                rs.getDouble("gross_profit"),
                rs.getLong("completed_orders"),
                rs.getLong("active_customers"),
                rs.getDouble("gross_margin_pct"),
                rs.getDouble("avg_order_value"),
                rs.getDouble("cancel_rate_pct"),
                nullableDouble(rs, "mom_growth_pct")));
    }

    public List<CategoryPerformance> categories(LocalDate from, LocalDate to) {
        String query = """
                SELECT p.category,
                       sum(f.quantity) AS units,
                       toFloat64(sum(f.net_revenue)) AS revenue,
                       toFloat64(sum(f.gross_profit)) AS profit,
                       round(profit / greatest(revenue, 1) * 100, 2) AS margin_pct
                FROM gold.fact_sales AS f
                INNER JOIN gold.dim_product AS p ON f.product_id = p.product_id
                WHERE f.status = 'completed' AND %s
                GROUP BY p.category
                ORDER BY revenue DESC
                """.formatted(dateConditions("f", from, to));
        return jdbc.query(query, (rs, i) -> new CategoryPerformance(
                rs.getString("category"),
                rs.getLong("units"),
                rs.getDouble("revenue"),
                rs.getDouble("profit"),
                rs.getDouble("margin_pct")));
    }

    public List<ProductPerformance> topProducts(
            int limit, String category, String province, LocalDate from, LocalDate to) {
        StringBuilder conditions = new StringBuilder("f.status = 'completed' AND ")
                .append(dateConditions("f", from, to));
        List<Object> parameters = new ArrayList<>();
        if (category != null && !category.isBlank()) {
            conditions.append(" AND p.category = ?");
            parameters.add(category);
        }
        if (province != null && !province.isBlank()) {
            conditions.append(" AND c.province = ?");
            parameters.add(province);
        }
        parameters.add(limit);

        String query = """
                SELECT toUInt32(row_number() OVER (ORDER BY net_revenue DESC)) AS revenue_rank,
                       product_name, category, brand, units_sold, net_revenue, gross_profit,
                       round(gross_profit / greatest(net_revenue, 1) * 100, 2) AS gross_margin_pct
                FROM
                (
                    SELECT p.product_id,
                           p.product_name,
                           p.category,
                           p.brand,
                           sum(f.quantity) AS units_sold,
                           toFloat64(sum(f.net_revenue)) AS net_revenue,
                           toFloat64(sum(f.gross_profit)) AS gross_profit
                    FROM gold.fact_sales AS f
                    INNER JOIN gold.dim_product AS p ON f.product_id = p.product_id
                    INNER JOIN gold.dim_customer AS c ON f.customer_id = c.customer_id
                    WHERE %s
                    GROUP BY p.product_id, p.product_name, p.category, p.brand
                )
                ORDER BY net_revenue DESC
                LIMIT ?
                """.formatted(conditions);
        return jdbc.query(query, (rs, i) -> new ProductPerformance(
                rs.getLong("revenue_rank"),
                rs.getString("product_name"),
                rs.getString("category"),
                rs.getString("brand"),
                rs.getLong("units_sold"),
                rs.getDouble("net_revenue"),
                rs.getDouble("gross_profit"),
                rs.getDouble("gross_margin_pct")), parameters.toArray());
    }

    public List<SegmentSummary> rfmSegments(LocalDate from, LocalDate to) {
        String query = """
                WITH filtered_sales AS
                (
                    SELECT f.customer_id, f.order_id, f.order_date, f.net_revenue
                    FROM gold.fact_sales AS f
                    WHERE f.status = 'completed' AND %s
                ),
                customer_rfm AS
                (
                    SELECT customer_id,
                           dateDiff('day', max(order_date), (SELECT max(order_date) FROM filtered_sales)) AS recency_days,
                           uniqExact(order_id) AS frequency,
                           sum(net_revenue) AS monetary
                    FROM filtered_sales
                    GROUP BY customer_id
                ),
                scored AS
                (
                    SELECT customer_id, monetary,
                           toUInt8(intDiv((row_number() OVER (ORDER BY recency_days DESC) - 1) * 5, count() OVER ()) + 1) AS r_score,
                           toUInt8(intDiv((row_number() OVER (ORDER BY frequency ASC) - 1) * 5, count() OVER ()) + 1) AS f_score,
                           toUInt8(intDiv((row_number() OVER (ORDER BY monetary ASC) - 1) * 5, count() OVER ()) + 1) AS m_score
                    FROM customer_rfm
                )
                SELECT segment, count() AS customers, toFloat64(sum(monetary)) AS monetary
                FROM
                (
                    SELECT monetary,
                           multiIf(
                               r_score >= 4 AND f_score >= 4 AND m_score >= 4, 'Champions',
                               r_score >= 3 AND f_score >= 3, 'Loyal',
                               r_score >= 4 AND f_score <= 2, 'New Customers',
                               r_score <= 2 AND f_score >= 3, 'At Risk',
                               r_score <= 2 AND f_score <= 2, 'Lost',
                               'Potential') AS segment
                    FROM scored
                )
                GROUP BY segment
                ORDER BY monetary DESC
                """.formatted(dateConditions("f", from, to));
        return jdbc.query(query, (rs, i) -> new SegmentSummary(
                rs.getString("segment"), rs.getLong("customers"), rs.getDouble("monetary")));
    }

    public List<ProvinceSales> provinces(LocalDate from, LocalDate to) {
        String query = """
                SELECT c.province,
                       uniqExact(f.customer_id) AS customers,
                       uniqExact(f.order_id) AS orders,
                       toFloat64(sum(f.net_revenue)) AS net_revenue
                FROM gold.fact_sales AS f
                INNER JOIN gold.dim_customer AS c ON f.customer_id = c.customer_id
                WHERE f.status = 'completed' AND %s
                GROUP BY c.province
                ORDER BY net_revenue DESC
                """.formatted(dateConditions("f", from, to));
        return jdbc.query(query, (rs, i) -> new ProvinceSales(
                rs.getString("province"),
                rs.getLong("customers"),
                rs.getLong("orders"),
                rs.getDouble("net_revenue")));
    }

    public PipelineStatus pipelineStatus() {
        return jdbc.queryForObject("""
                SELECT if(count() = 0, 'unknown',
                          if(countIf(status = 'failed') > 0, 'failed', 'success')) AS pipeline_status,
                       if(count() = 0, '', argMax(stage, started_at)) AS last_stage,
                       if((SELECT count() FROM meta.pipeline_runs WHERE stage = 'gold' AND status = 'success') = 0, '',
                          formatDateTime(
                              (SELECT max(finished_at) FROM meta.pipeline_runs WHERE stage = 'gold' AND status = 'success'),
                              '%Y-%m-%d %H:%i:%S')) AS gold_updated_at,
                       if(count() = 0, '', argMax(message, started_at)) AS message
                FROM meta.pipeline_runs
                WHERE run_id = (
                    SELECT run_id FROM meta.pipeline_runs ORDER BY started_at DESC LIMIT 1
                )
                """, (rs, i) -> new PipelineStatus(
                rs.getString("pipeline_status"),
                rs.getString("last_stage"),
                rs.getString("gold_updated_at"),
                rs.getString("message")));
    }

    public List<RecentCdcEvent> recentCdcEvents(int limit) {
        String query = """
                WITH events AS
                (
                    SELECT received_at, topic, kafka_partition, kafka_offset,
                           if(JSONHas(payload, 'payload'), JSONExtractRaw(payload, 'payload'), payload) AS event
                    FROM bronze.cdc_events
                )
                SELECT formatDateTime(received_at, '%Y-%m-%d %H:%i:%S') AS received_at,
                       arrayElement(splitByChar('.', topic), 3) AS table_name,
                       multiIf(
                           JSONExtractString(event, 'op') = 'r', 'SNAPSHOT',
                           JSONExtractString(event, 'op') = 'c', 'INSERT',
                           JSONExtractString(event, 'op') = 'u', 'UPDATE',
                           JSONExtractString(event, 'op') = 'd', 'DELETE',
                           'UNKNOWN') AS operation,
                       multiIf(
                           topic = 'ecommerce.public.customers',
                               if(JSONExtractString(event, 'after', 'customer_id') = '',
                                  JSONExtractString(event, 'before', 'customer_id'),
                                  JSONExtractString(event, 'after', 'customer_id')),
                           topic = 'ecommerce.public.products',
                               if(JSONExtractString(event, 'after', 'product_id') = '',
                                  JSONExtractString(event, 'before', 'product_id'),
                                  JSONExtractString(event, 'after', 'product_id')),
                           topic = 'ecommerce.public.orders',
                               if(JSONExtractString(event, 'after', 'order_id') = '',
                                  JSONExtractString(event, 'before', 'order_id'),
                                  JSONExtractString(event, 'after', 'order_id')),
                           topic = 'ecommerce.public.order_items',
                               if(JSONExtractString(event, 'after', 'order_item_id') = '',
                                  JSONExtractString(event, 'before', 'order_item_id'),
                                  JSONExtractString(event, 'after', 'order_item_id')),
                           '') AS record_key,
                       substring(
                           if(JSONHas(event, 'after') AND JSONExtractRaw(event, 'after') != 'null',
                              JSONExtractRaw(event, 'after'), JSONExtractRaw(event, 'before')),
                           1, 180) AS detail
                FROM events
                ORDER BY received_at DESC, kafka_partition DESC, kafka_offset DESC
                LIMIT ?
                """;
        return jdbc.query(query, (rs, i) -> new RecentCdcEvent(
                rs.getString("received_at"),
                rs.getString("table_name"),
                rs.getString("operation"),
                rs.getString("record_key"),
                rs.getString("detail")), limit);
    }
}
