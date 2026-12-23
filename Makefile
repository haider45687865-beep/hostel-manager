.PHONY: install backend-install frontend-install dev db-up db-setup migrate lint test frontend-test typecheck build compose-config

install: backend-install frontend-install

backend-install:
	cd backend && pdm install -G test

frontend-install:
	cd frontend && npm ci

dev:
	docker compose up -d --build db
	docker compose --profile admin run --rm db-setup
	docker compose --profile migration run --build --rm migrations
	docker compose up --build

db-up:
	docker compose up -d db

db-setup:
	docker compose --profile admin run --rm db-setup

migrate:
	cd backend && pdm run alembic upgrade head

lint:
	cd backend && pdm run lint
	cd frontend && npm run lint

test:
	cd backend && pdm run test
	cd frontend && npm test

frontend-test:
	cd frontend && npm test

typecheck:
	cd backend && pdm run typecheck
	cd frontend && npm run typecheck

build:
	cd frontend && npm run typecheck && npm run build

compose-config:
	docker compose config -q
