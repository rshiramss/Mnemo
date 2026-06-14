.PHONY: install up down run test schema logs

install:
	python -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt

up:
	docker compose up -d

down:
	docker compose down

# Re-apply schema to a running DB (idempotent)
schema:
	docker compose exec -T db psql -U mnemo -d mnemo < schema.sql

run:
	. .venv/bin/activate && uvicorn app:app --host 0.0.0.0 --port 8090 --reload

test:
	. .venv/bin/activate && python test_contract.py

logs:
	docker compose logs -f db
