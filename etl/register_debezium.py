"""Create or update the PostgreSQL Debezium connector through Kafka Connect REST."""
import json
import logging
import os
import time
from string import Template
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from etl import config

log = logging.getLogger(__name__)
CONNECTOR_NAME = "ecommerce-postgres"


def _request(method: str, url: str, payload: dict | None = None) -> dict:
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request = Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"} if data is not None else {},
        method=method,
    )
    with urlopen(request, timeout=10) as response:
        content = response.read().decode("utf-8")
        return json.loads(content) if content else {}


def _wait_for_connect() -> None:
    url = f"{config.DEBEZIUM_CONNECT_URL}/"
    for attempt in range(30):
        try:
            _request("GET", url)
            return
        except URLError as exc:
            if attempt == 29:
                raise RuntimeError(f"Kafka Connect did not become ready at {url}") from exc
            time.sleep(2)


def register() -> dict:
    document = json.loads(config.DEBEZIUM_CONFIG.read_text(encoding="utf-8"))
    substitutions = {
        **os.environ,
        "POSTGRES_DB": config.POSTGRES_DB,
        "DEBEZIUM_USER": config.DEBEZIUM_USER,
        "DEBEZIUM_PASSWORD": config.DEBEZIUM_PASSWORD,
    }
    document["config"] = {
        key: Template(value).substitute(substitutions) if isinstance(value, str) else value
        for key, value in document["config"].items()
    }
    connector_url = f"{config.DEBEZIUM_CONNECT_URL}/connectors/{CONNECTOR_NAME}"
    _wait_for_connect()

    try:
        _request("GET", connector_url)
    except HTTPError as exc:
        if exc.code != 404:
            raise
        return _request(
            "POST",
            f"{config.DEBEZIUM_CONNECT_URL}/connectors",
            document,
        )

    return _request(
        "PUT",
        f"{connector_url}/config",
        document["config"],
    )


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    register()
    log.info("Connector %s registered or updated.", CONNECTOR_NAME)


if __name__ == "__main__":
    main()
