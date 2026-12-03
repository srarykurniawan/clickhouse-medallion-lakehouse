-- Satu database per layer medallion + satu database untuk metadata pipeline.
CREATE DATABASE IF NOT EXISTS bronze;
CREATE DATABASE IF NOT EXISTS silver;
CREATE DATABASE IF NOT EXISTS gold;
CREATE DATABASE IF NOT EXISTS meta;

CREATE TABLE IF NOT EXISTS meta.pipeline_runs
(
    run_id      String,
    stage       LowCardinality(String),
    status      LowCardinality(String),
    started_at  DateTime,
    finished_at DateTime,
    message     String
)
ENGINE = MergeTree
ORDER BY (started_at, run_id);

CREATE TABLE IF NOT EXISTS meta.dq_results
(
    run_id     String,
    check_name String,
    layer      LowCardinality(String),
    passed     UInt8,
    actual     Float64,
    expected   String,
    checked_at DateTime DEFAULT now()
)
ENGINE = MergeTree
ORDER BY (checked_at, check_name);
