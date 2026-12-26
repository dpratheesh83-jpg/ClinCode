.PHONY: demo test verify seed up down ps logs db-init app clean
PYTHON ?= python3
COMPOSE = docker compose -p clincode

demo:
	$(PYTHON) scripts/run_demo.py

test:
	$(PYTHON) -m pytest tests/ -v

verify:
	$(PYTHON) scripts/verify_m1.py

seed:
	$(PYTHON) scripts/seed_db.py

up:
	$(COMPOSE) up -d --build

app:
	$(COMPOSE) --profile app up -d --build

down:
	$(COMPOSE) down

ps:
	$(COMPOSE) ps

logs:
	$(COMPOSE) logs -f --tail=100

db-init:
	$(COMPOSE) exec -T postgres psql -U $${DB_USER:-clincode} -d $${DB_NAME:-clincode} -f /docker-entrypoint-initdb.d/01_init.sql

clean:
	find . -name "__pycache__" -type d -exec rm -rf {} +
