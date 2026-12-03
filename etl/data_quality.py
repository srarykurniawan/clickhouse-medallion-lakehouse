"""Data quality checks lintas layer. Hasil disimpan ke meta.dq_results."""
import logging
from dataclasses import dataclass
from typing import Callable

from etl import config
from etl.db import get_client, scalar

log = logging.getLogger(__name__)


@dataclass
class Check:
    name: str
    layer: str
    sql: str
    rule: Callable[[float], bool]
    expected: str


CHECKS = [
    Check("bronze_orders_not_empty", "bronze", "SELECT count() FROM bronze.orders", lambda v: v > 0, "> 0"),
    Check("silver_customers_unique_pk", "silver",
          "SELECT count() - uniqExact(customer_id) FROM silver.customers", lambda v: v == 0, "= 0"),
    Check("silver_orders_unique_pk", "silver",
          "SELECT count() - uniqExact(order_id) FROM silver.orders", lambda v: v == 0, "= 0"),
    Check("silver_orders_status_known", "silver",
          "SELECT countIf(status NOT IN ('completed','cancelled','returned','pending')) FROM silver.orders",
          lambda v: v == 0, "= 0"),
    Check("silver_items_positive_values", "silver",
          "SELECT countIf(quantity <= 0 OR unit_price <= 0) FROM silver.order_items", lambda v: v == 0, "= 0"),
    Check("silver_items_rejection_rate_pct", "silver",
          "SELECT round(100 * (1 - (SELECT count() FROM silver.order_items) / "
          "(SELECT uniqExact(order_item_id) FROM bronze.order_items)), 2)", lambda v: v < 5, "< 5 %"),
    Check("gold_fact_no_orphan_product", "gold",
          "SELECT count() FROM gold.fact_sales WHERE product_id NOT IN (SELECT product_id FROM gold.dim_product)",
          lambda v: v == 0, "= 0"),
    Check("gold_fact_no_orphan_customer", "gold",
          "SELECT count() FROM gold.fact_sales WHERE customer_id NOT IN (SELECT customer_id FROM gold.dim_customer)",
          lambda v: v == 0, "= 0"),
    Check("gold_fact_no_orphan_date", "gold",
          "SELECT count() FROM gold.fact_sales WHERE date_key NOT IN (SELECT date_key FROM gold.dim_date)",
          lambda v: v == 0, "= 0"),
    Check("gold_revenue_fact_vs_daily_mart", "gold",
          "SELECT abs(toFloat64((SELECT sumIf(net_revenue, status = 'completed') FROM gold.fact_sales)) "
          "- toFloat64((SELECT sum(net_revenue) FROM gold.mart_daily_sales)))", lambda v: v < 0.01, "< 0.01"),
    Check("gold_revenue_daily_vs_monthly_mart", "gold",
          "SELECT abs(toFloat64((SELECT sum(net_revenue) FROM gold.mart_daily_sales)) "
          "- toFloat64((SELECT sum(net_revenue) FROM gold.mart_monthly_kpi)))", lambda v: v < 0.01, "< 0.01"),
    Check("gold_rfm_scores_in_range", "gold",
          "SELECT countIf(r_score NOT BETWEEN 1 AND 5 OR f_score NOT BETWEEN 1 AND 5 OR m_score NOT BETWEEN 1 AND 5) "
          "FROM gold.mart_customer_rfm", lambda v: v == 0, "= 0"),
]

_cdc_topics = [f"{config.KAFKA_TOPIC_PREFIX}.public.{table}" for table in config.SOURCE_TABLES]
_cdc_topic_values = ", ".join(f"'{topic}'" for topic in _cdc_topics)

CDC_CHECKS = [
    Check("cdc_events_not_empty", "bronze",
          "SELECT count() FROM bronze.cdc_events", lambda v: v > 0, "> 0"),
    Check("cdc_source_topics_present", "bronze",
          f"SELECT uniqExact(topic) FROM bronze.cdc_events WHERE topic IN ({_cdc_topic_values})",
          lambda v: v == len(_cdc_topics), f"= {len(_cdc_topics)}"),
]


def run(run_id: str, source: str = "batch") -> bool:
    results, all_passed = [], True
    if source == "cdc":
        checks = [c for c in CHECKS if c.name not in {
            "bronze_orders_not_empty",
            "silver_items_rejection_rate_pct",
        }] + CDC_CHECKS
    elif source == "batch":
        checks = CHECKS
    else:
        raise ValueError(f"Unknown data quality source: {source}")

    for c in checks:
        actual = float(scalar(c.sql))
        passed = c.rule(actual)
        all_passed &= passed
        log.info("[%s] %-6s %-42s actual=%s expected %s", "PASS" if passed else "FAIL", c.layer, c.name, actual, c.expected)
        results.append([run_id, c.name, c.layer, int(passed), actual, c.expected])
    get_client().insert("meta.dq_results", results,
                        column_names=["run_id", "check_name", "layer", "passed", "actual", "expected"])
    return all_passed
