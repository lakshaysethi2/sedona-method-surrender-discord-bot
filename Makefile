.PHONY: up down logs build test

up:
	docker compose up -d

down:
	docker compose down -t1

logs:
	docker compose logs -f

build:
	docker compose build

test:
	docker compose run --rm bot pytest -v
