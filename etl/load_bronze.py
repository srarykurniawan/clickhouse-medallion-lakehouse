"""RAW CSV -> BRONZE. Append-only, semua kolom String, plus kolom lineage."""
import csv
import logging
import uuid

from etl import config
from etl.db import get_client

log = logging.getLogger(__name__)


def load_table(table: str, columns: list[str], batch_id: str) -> int:
    path = config.RAW_DIR / f"{table}.csv"
    if not path.exists():
        raise FileNotFoundError(f"{path} tidak ditemukan. Jalankan stage 'generate' dulu.")
    with path.open(newline="", encoding="utf-8") as f:
        rows = [[row[c] for c in columns] + [path.name, batch_id] for row in csv.DictReader(f)]
    get_client().insert(f"bronze.{table}", rows, column_names=columns + ["_source_file", "_batch_id"])
    log.info("bronze.%-12s +%d baris (batch %s)", table, len(rows), batch_id)
    return len(rows)


def run() -> str:
    batch_id = uuid.uuid4().hex[:12]
    for table, columns in config.SOURCE_TABLES.items():
        load_table(table, columns, batch_id)
    return batch_id
