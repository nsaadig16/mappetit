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

report:
	$(MAKE) -C docs/report preview

report-pdf:
	$(MAKE) -C docs/report render

mongo-shell:
	docker compose exec mongo1 mongosh "mongodb://mongo1:27017,mongo2:27017,mongo3:27017/mappetit?replicaSet=rs0"

rs-status:
	docker compose exec mongo1 mongosh --quiet --eval "rs.status().members.map(m => m.name + ' ' + m.stateStr)"

cut-internet:
	docker network disconnect mappetit_egress mappetit-backend-1

restore-internet:
	docker network connect mappetit_egress mappetit-backend-1

# Ús: make loadtest u=10 tag=before  ·  make loadtest u=50 tag=after
# El login es fa un sol cop abans de començar (vegeu loadtest/locustfile.py) i tots els
# usuaris arrenquen de cop, així els 60 s són de càrrega estable.
u ?= 10
t ?= 60s
tag ?= before
loadtest:
	locust -f loadtest/locustfile.py --headless -u $(u) -r $(u) -t $(t) \
	  --host http://localhost:8000 --csv loadtest/results/$(tag)_u$(u) \
	  --html loadtest/results/$(tag)_u$(u).html
