.PHONY: up down logs build test lint mongo-shell rs-status context cut-internet restore-internet loadtest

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

mongo-shell:
	docker compose exec mongo1 mongosh "mongodb://mongo1:27017,mongo2:27017,mongo3:27017/mappetit?replicaSet=rs0"

rs-status:
	docker compose exec mongo1 mongosh --quiet --eval "rs.status().members.map(m => m.name + ' ' + m.stateStr)"

cut-internet:
	docker network disconnect mappetit_egress mappetit-backend-1

restore-internet:
	docker network connect mappetit_egress mappetit-backend-1

loadtest:
	locust -f loadtest/locustfile.py --headless -u $(u) -r 5 -t $(t) \
	  --host http://localhost:8000 --csv loadtest/results/run_u$(u)
