.PHONY: up down install pipeline regenerate dq dashboard clean cdc-up cdc-init cdc-seed cdc-register cdc-refresh

ifeq ($(OS),Windows_NT)
VENV_PYTHON = .venv/Scripts/python.exe
else
VENV_PYTHON = .venv/bin/python
endif

up:
	docker compose up -d --build --wait

down:
	docker compose down

install:
	python -m venv .venv
	$(VENV_PYTHON) -m pip install -r requirements.txt

pipeline:
	docker compose --profile tools run --rm etl etl.run_pipeline

regenerate:
	docker compose --profile tools run --rm etl etl.run_pipeline --regenerate

dq:
	docker compose --profile tools run --rm etl etl.run_pipeline --stages dq

dashboard:
	docker compose up -d --build --wait dashboard

cdc-up:
	docker compose --profile cdc up -d --build --wait

cdc-init:
	docker compose --profile tools run --rm etl etl.run_pipeline --stages cdc-init

cdc-seed:
	docker compose --profile cdc --profile tools run --rm etl etl.seed_postgres

cdc-register:
	docker compose --profile cdc --profile tools run --rm etl etl.register_debezium

cdc-refresh:
	docker compose --profile tools run --rm etl etl.run_pipeline --source cdc --stages silver gold dq

clean:
	docker compose down -v
