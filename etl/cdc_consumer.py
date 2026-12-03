"""Consume Debezium events from Kafka and persist them to the ClickHouse Bronze log."""
import logging
import time

from confluent_kafka import Consumer, KafkaError, KafkaException, Message

from etl import config
from etl.db import get_client

log = logging.getLogger(__name__)
BATCH_SIZE = 500
FLUSH_INTERVAL_SECONDS = 1.0
TOPICS = [f"{config.KAFKA_TOPIC_PREFIX}.public.{table}" for table in config.SOURCE_TABLES]


def _persist(messages: list[Message]) -> None:
    if not messages:
        return
    rows = []
    for message in messages:
        value = message.value()
        if value is not None:
            rows.append((
                message.topic(),
                message.partition(),
                message.offset(),
                value.decode("utf-8"),
            ))
    if rows:
        get_client().insert(
            "bronze.cdc_events",
            rows,
            column_names=["topic", "kafka_partition", "kafka_offset", "payload"],
        )


def _commit(consumer: Consumer) -> None:
    committed = consumer.commit(asynchronous=False)
    if committed:
        errors = [partition.error for partition in committed if partition.error is not None]
        if errors:
            raise KafkaException(errors[0])


def _wait_for_topics(consumer: Consumer) -> None:
    last_wait_log = 0.0
    while True:
        try:
            metadata = consumer.list_topics(timeout=5)
        except KafkaException as error:
            missing = TOPICS
            detail = str(error)
        else:
            missing = [
                topic for topic in TOPICS
                if topic not in metadata.topics or metadata.topics[topic].error is not None
            ]
            detail = ", ".join(missing)
        if not missing:
            return
        now = time.monotonic()
        if now - last_wait_log >= 30:
            log.warning("Waiting for Debezium topics: %s", detail)
            last_wait_log = now
        time.sleep(5)


def run() -> None:
    consumer = Consumer({
        "bootstrap.servers": config.KAFKA_BOOTSTRAP_SERVERS,
        "group.id": "clickhouse-cdc-consumer-v1",
        "auto.offset.reset": "earliest",
        "enable.auto.commit": False,
    })
    pending: list[Message] = []
    last_flush = time.monotonic()
    last_missing_topic_log = 0.0
    total = 0
    try:
        _wait_for_topics(consumer)
        consumer.subscribe(TOPICS)
        log.info("Consuming CDC topics: %s", ", ".join(TOPICS))
        while True:
            message = consumer.poll(1.0)
            if message is not None:
                error = message.error()
                if error is not None:
                    if error.code() == KafkaError._PARTITION_EOF:
                        continue
                    if error.code() == KafkaError.UNKNOWN_TOPIC_OR_PART:
                        now = time.monotonic()
                        if now - last_missing_topic_log >= 30:
                            log.warning("Waiting for Debezium to create the subscribed Kafka topics")
                            last_missing_topic_log = now
                        continue
                    raise KafkaException(error)
                if message.value() is None:
                    _persist(pending)
                    _commit(consumer)
                    total += len(pending)
                    pending.clear()
                    last_flush = time.monotonic()
                    continue
                pending.append(message)

            if pending and (
                len(pending) >= BATCH_SIZE
                or time.monotonic() - last_flush >= FLUSH_INTERVAL_SECONDS
            ):
                _persist(pending)
                _commit(consumer)
                total += len(pending)
                log.info("Persisted %d CDC events (total=%d)", len(pending), total)
                pending.clear()
                last_flush = time.monotonic()
    finally:
        consumer.close()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(message)s")
    run()


if __name__ == "__main__":
    main()
