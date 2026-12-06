.PHONY: up down logs build test lint migrate revision context cut-internet restore-internet loadtest

up:
	docker compose up -d --build

down:
	docker compose down

logs:
	docker compose logs -f backend

test:
	docker compose run --rm backend pytest -q

lint:
	docker compose run --rm backend ruff check src tests

migrate:
	docker compose run --rm backend alembic upgrade head

revision:
	docker compose run --rm backend alembic revision --autogenerate -m "$(m)"

cut-internet:
	docker network disconnect mappetit_egress mappetit-backend-1

restore-internet:
	docker network connect mappetit_egress mappetit-backend-1

loadtest:
	locust -f loadtest/locustfile.py --headless -u $(u) -r 5 -t $(t) \
	  --host http://localhost:8000 --csv loadtest/results/run_u$(u)
