"""Konfigurasi terpusat: koneksi ClickHouse, path, dan kontrak skema sumber."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

CH_HOST = os.getenv("CLICKHOUSE_HOST", "localhost")
CH_PORT = int(os.getenv("CLICKHOUSE_HTTP_PORT", "8123"))
CH_USER = os.getenv("CLICKHOUSE_USER", "default")
CH_PASSWORD = os.getenv("CLICKHOUSE_PASSWORD", "clickhouse")

POSTGRES_HOST = os.getenv("POSTGRES_HOST", "localhost")
POSTGRES_PORT = int(os.getenv("POSTGRES_PORT", "5432"))
POSTGRES_DB = os.getenv("POSTGRES_DB", "ecommerce")
POSTGRES_ADMIN_USER = os.getenv("POSTGRES_ADMIN_USER", "ecommerce")
POSTGRES_ADMIN_PASSWORD = os.getenv("POSTGRES_ADMIN_PASSWORD", "ecommerce_dev_password")
DEBEZIUM_USER = os.getenv("DEBEZIUM_USER", "debezium")
DEBEZIUM_PASSWORD = os.getenv("DEBEZIUM_PASSWORD", "debezium_dev_password")
DEBEZIUM_CONNECT_URL = os.getenv("DEBEZIUM_CONNECT_URL", "http://localhost:8083").rstrip("/")
KAFKA_TOPIC_PREFIX = "ecommerce"
KAFKA_BOOTSTRAP_SERVERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")

RAW_DIR = ROOT / "data" / "raw"
SQL_DIR = ROOT / "sql"
DEBEZIUM_CONFIG = ROOT / "config" / "debezium" / "postgres-connector.json"

# Kontrak skema file sumber (urutan kolom CSV == urutan kolom tabel bronze)
SOURCE_TABLES: dict[str, list[str]] = {
    "customers": ["customer_id", "full_name", "email", "city", "province", "signup_date", "gender"],
    "products": ["product_id", "product_name", "category", "brand", "unit_price", "cost_price"],
    "orders": ["order_id", "customer_id", "order_timestamp", "status", "payment_method"],
    "order_items": ["order_item_id", "order_id", "product_id", "quantity", "unit_price", "discount_pct"],
}
