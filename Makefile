COMPOSE ?= docker compose

.PHONY: help setup up down logs migrate superuser seed test lint build prod-up prod-down backup

help:
	@echo "setup       Copy .env.example to .env (does not overwrite)"
	@echo "up          Start the development stack"
	@echo "down        Stop the development stack"
	@echo "logs        Follow service logs"
	@echo "migrate     Apply Django migrations"
	@echo "superuser   Create a Django administrator"
	@echo "seed        Load safe demo/reference data"
	@echo "test        Run backend and frontend tests"
	@echo "lint        Run backend and frontend linters"
	@echo "build       Build production images"
	@echo "prod-up     Start the production stack"
	@echo "prod-down   Stop the production stack"
	@echo "backup      Write a PostgreSQL custom-format backup to ./backups"

setup:
	@test -f .env || cp .env.example .env

up:
	$(COMPOSE) up --build

down:
	$(COMPOSE) down

logs:
	$(COMPOSE) logs -f --tail=200

migrate:
	$(COMPOSE) exec backend python manage.py migrate

superuser:
	$(COMPOSE) exec backend python manage.py createsuperuser

seed:
	$(COMPOSE) exec backend python manage.py seed_initial_data

test:
	$(COMPOSE) exec backend pytest
	$(COMPOSE) exec frontend npm test

lint:
	$(COMPOSE) exec backend ruff check .
	$(COMPOSE) exec frontend npm run lint

build:
	$(COMPOSE) -f docker-compose.prod.yml build

prod-up:
	$(COMPOSE) -f docker-compose.prod.yml up -d --build

prod-down:
	$(COMPOSE) -f docker-compose.prod.yml down

backup:
	@mkdir -p backups
	$(COMPOSE) -f docker-compose.prod.yml exec -T db sh -c 'pg_dump -U "$$POSTGRES_USER" -d "$$POSTGRES_DB" -Fc' > "backups/planmyvalentine-$$(date +%Y%m%d-%H%M%S).dump"
