.PHONY: up down logs build test prepare

HOST_UID := $(shell id -u)
HOST_GID := $(shell id -g)
export HOST_UID
export HOST_GID

prepare:
	mkdir -p sessions
	chmod u+rwx sessions || true
	test -w sessions || (echo "ERROR: ./sessions is not writable. Run: sudo chown -R $$(id -u):$$(id -g) sessions" && exit 1)
	test ! -e sessions/sedona_state.json || test -r sessions/sedona_state.json -a -w sessions/sedona_state.json || (echo "ERROR: ./sessions/sedona_state.json is not readable/writable. Run: sudo chown -R $$(id -u):$$(id -g) sessions" && exit 1)

up: prepare
	docker compose up -d

down:
	docker compose down -t1

logs:
	docker compose logs -f

build: prepare
	docker compose build

test: prepare
	docker compose run --rm bot pytest -v
