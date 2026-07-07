.PHONY: up down logs build test

up:
	docker compose up -d

down:
	docker compose down

logs:
	docker compose logs -f

build:
	docker compose build

test:
	docker compose run --rm bot pytest -v
