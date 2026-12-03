CREATE TABLE IF NOT EXISTS bronze.cdc_events
(
    topic           LowCardinality(String),
    kafka_partition UInt32,
    kafka_offset    UInt64,
    payload         String,
    received_at     DateTime64(3) DEFAULT now64(3)
)
ENGINE = MergeTree
ORDER BY (topic, kafka_partition, kafka_offset);

CREATE VIEW IF NOT EXISTS bronze.cdc_event_payload AS
SELECT
    topic,
    kafka_partition,
    kafka_offset,
    if(JSONHas(payload, 'payload'), JSONExtractRaw(payload, 'payload'), payload) AS event
FROM bronze.cdc_events;
