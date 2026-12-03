"""Seed the PostgreSQL CDC source from the current cleaned ClickHouse Silver tables."""
import logging

import psycopg

from etl import config
from etl.db import get_client

log = logging.getLogger(__name__)

SEED_TABLES = [
    (
        "customers",
        ("customer_id", "full_name", "email", "city", "province", "signup_date", "gender"),
        "SELECT customer_id, full_name, email, city, province, signup_date, gender FROM silver.customers",
    ),
    (
        "products",
        ("product_id", "product_name", "category", "brand", "unit_price", "cost_price"),
        "SELECT product_id, product_name, category, brand, unit_price, cost_price FROM silver.products",
    ),
    (
        "orders",
        ("order_id", "customer_id", "order_timestamp", "status", "payment_method"),
        "SELECT order_id, customer_id, order_ts, status, payment_method FROM silver.orders",
    ),
    (
        "order_items",
        ("order_item_id", "order_id", "product_id", "quantity", "unit_price", "discount_pct"),
        """
        SELECT oi.order_item_id, oi.order_id, oi.product_id, oi.quantity, oi.unit_price, oi.discount_pct
        FROM silver.order_items AS oi
        INNER JOIN silver.orders AS o ON oi.order_id = o.order_id
        INNER JOIN silver.products AS p ON oi.product_id = p.product_id
        """,
    ),
]


def seed() -> None:
    ch = get_client()
    with psycopg.connect(
        host=config.POSTGRES_HOST,
        port=config.POSTGRES_PORT,
        dbname=config.POSTGRES_DB,
        user=config.POSTGRES_ADMIN_USER,
        password=config.POSTGRES_ADMIN_PASSWORD,
    ) as pg:
        for table, columns, select_sql in SEED_TABLES:
            rows = ch.query(select_sql).result_rows
            if not rows:
                raise RuntimeError(
                    f"silver.{table} is empty; run the existing batch pipeline before seeding PostgreSQL."
                )
            insert_columns = ", ".join(column.rsplit(".", 1)[-1] for column in columns)
            placeholders = ", ".join(["%s"] * len(columns))
            sql = (
                f"INSERT INTO public.{table} ({insert_columns}) VALUES ({placeholders}) "
                f"ON CONFLICT ({columns[0].rsplit('.', 1)[-1]}) DO NOTHING"
            )
            with pg.cursor() as cursor:
                cursor.executemany(sql, rows)
            log.info("Processed public.%-12s %7d source rows", table, len(rows))


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    seed()


if __name__ == "__main__":
    main()
