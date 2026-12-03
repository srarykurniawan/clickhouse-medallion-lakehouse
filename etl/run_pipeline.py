"""Orkestrasi pipeline end-to-end.

Contoh:
  python -m etl.run_pipeline                    # semua stage
  python -m etl.run_pipeline --regenerate       # buat ulang data mentah
  python -m etl.run_pipeline --stages silver gold dq
  python -m etl.run_pipeline --source cdc --stages silver gold dq
"""
import argparse
import logging
import sys
import uuid
from contextlib import contextmanager
from datetime import datetime

from etl import build_gold, config, data_quality, generate_data, load_bronze, transform_silver
from etl.db import get_client, run_sql_file

log = logging.getLogger("pipeline")
BATCH_STAGES = ["init", "generate", "bronze", "silver", "gold", "dq"]
STAGES = [*BATCH_STAGES, "cdc-init"]


@contextmanager
def tracked(run_id: str, stage: str):
    """Catat setiap stage (status + durasi) ke meta.pipeline_runs."""
    started, status, message = datetime.now(), "success", ""
    log.info("=== stage: %s ===", stage)
    try:
        yield
    except Exception as exc:  # noqa: BLE001
        status, message = "failed", str(exc)[:500]
        raise
    finally:
        try:
            get_client().insert("meta.pipeline_runs", [[run_id, stage, status, started, datetime.now(), message]],
                                column_names=["run_id", "stage", "status", "started_at", "finished_at", "message"])
        except Exception:  # noqa: BLE001  (mis. tabel meta belum ada)
            log.warning("Gagal mencatat run log untuk stage %s", stage)


def run_init() -> None:
    for f in ["00_init/00_databases.sql", "01_bronze/ddl.sql", "02_silver/ddl.sql", "03_gold/ddl.sql"]:
        run_sql_file(f)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--stages", nargs="+", choices=STAGES, default=BATCH_STAGES)
    parser.add_argument("--source", choices=["batch", "cdc"], default="batch",
                        help="source to use when transforming Silver and running data quality")
    parser.add_argument("--regenerate", action="store_true", help="paksa generate ulang data mentah")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(message)s", datefmt="%H:%M:%S")

    run_id = datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
    log.info("run_id=%s", run_id)

    for stage in args.stages:
        with tracked(run_id, stage):
            if stage == "init":
                run_init()
            elif stage == "cdc-init":
                run_init()
                run_sql_file("04_cdc/ddl.sql")
            elif stage == "generate":
                if args.regenerate or not (config.RAW_DIR / "orders.csv").exists():
                    generate_data.generate()
                else:
                    log.info("Data mentah sudah ada, skip (pakai --regenerate untuk membuat ulang)")
            elif stage == "bronze":
                load_bronze.run()
            elif stage == "silver":
                transform_silver.run(source=args.source)
            elif stage == "gold":
                build_gold.run()
            elif stage == "dq":
                if not data_quality.run(run_id, source=args.source):
                    raise RuntimeError("Data quality check gagal, lihat meta.dq_results")
    log.info("Pipeline selesai.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
