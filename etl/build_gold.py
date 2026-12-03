"""SILVER -> GOLD: star schema (dim + fact) lalu data marts."""
import logging

from etl.db import run_sql_file, scalar

log = logging.getLogger(__name__)

MARTS = ["mart_daily_sales", "mart_monthly_kpi", "mart_category_performance",
         "mart_product_performance", "mart_customer_rfm", "mart_province_sales"]


def run() -> None:
    run_sql_file("03_gold/load_core.sql")
    run_sql_file("03_gold/load_marts.sql")
    for t in ["dim_date", "dim_customer", "dim_product", "fact_sales", *MARTS]:
        log.info("gold.%-28s %7d baris", t, scalar(f"SELECT count() FROM gold.{t}"))
