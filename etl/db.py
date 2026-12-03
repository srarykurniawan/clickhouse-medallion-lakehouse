"""Helper koneksi ClickHouse dan eksekusi file SQL."""
import logging
from functools import lru_cache

import clickhouse_connect

from etl import config

log = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def get_client():
    return clickhouse_connect.get_client(
        host=config.CH_HOST,
        port=config.CH_PORT,
        username=config.CH_USER,
        password=config.CH_PASSWORD,
    )


def _strip_comments(sql: str) -> str:
    return "\n".join(line for line in sql.splitlines() if not line.strip().startswith("--"))


def split_statements(sql: str) -> list[str]:
    return [s.strip() for s in _strip_comments(sql).split(";") if s.strip()]


def run_sql_file(relative_path: str) -> int:
    """Jalankan semua statement di sql/<relative_path>. Return jumlah statement."""
    path = config.SQL_DIR / relative_path
    statements = split_statements(path.read_text(encoding="utf-8"))
    client = get_client()
    for i, stmt in enumerate(statements, 1):
        log.info("%s [%d/%d]", relative_path, i, len(statements))
        client.command(stmt)
    return len(statements)


def scalar(sql: str):
    return get_client().query(sql).result_rows[0][0]
