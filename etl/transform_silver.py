"""BRONZE -> SILVER: cleansing, casting, standardisasi, deduplikasi (lihat sql/02_silver/transform.sql)."""
import logging

from etl import config
from etl.db import get_client, run_sql_file, scalar

log = logging.getLogger(__name__)

TABLES = ["customers", "products", "orders", "order_items"]


def _validate_cdc_snapshot() -> None:
    topics = {
        row[0]
        for row in get_client().query("SELECT DISTINCT topic FROM bronze.cdc_events").result_rows
    }
    expected = {f"{config.KAFKA_TOPIC_PREFIX}.public.{table}" for table in TABLES}
    missing = sorted(expected - topics)
    if missing:
        raise RuntimeError(
            "CDC events are not available for all source tables: "
            + ", ".join(missing)
            + ". Check the Debezium connector and wait for its initial snapshot."
        )


def run(source: str = "batch") -> None:
    if source == "cdc":
        _validate_cdc_snapshot()
        run_sql_file("02_silver/transform_cdc.sql")
    elif source == "batch":
        run_sql_file("02_silver/transform.sql")
    else:
        raise ValueError(f"Unknown Silver source: {source}")

    for t in TABLES:
        silver = scalar(f"SELECT count() FROM silver.{t}")
        if source == "cdc":
            events = scalar(
                f"SELECT count() FROM bronze.cdc_events "
                f"WHERE topic = '{config.KAFKA_TOPIC_PREFIX}.public.{t}'"
            )
            log.info("silver.%-12s %7d rows (CDC events: %d)", t, silver, events)
        else:
            bronze = scalar(f"SELECT count() FROM bronze.{t}")
            log.info("silver.%-12s %7d rows (bronze: %d)", t, silver, bronze)
