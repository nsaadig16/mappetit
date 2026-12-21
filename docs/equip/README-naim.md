# Naïm — Dades, ETL, analítica i rendiment

Responsable de: infraestructura (Docker), model de dades, ingesta (Mòdul A), analítica (B2),
resiliència (N1) i proves de càrrega (N2). Les tasques estan **en ordre**: fes-les de dalt a baix.

## 🎯 Fins dijous 10/12 — esborrany d'arquitectura

1. [x] **Repositori i entorn.** Crear el repo a GitHub, pujar l'esquelet, afegir la parella com a col·laboradora, protegir `main` (merge via PR).
2. [x] **Acord inicial amb Edu (30 min).** Tancar junts: format d'error (`errors.py`), embolcall analític (`envelope.py`: `data`, `meta`, `quality`) i esquema de paginació. Edu els implementa; tu els fas servir.
3. [x] **Explorar les APIs a mà** (curl/Bruno) i apuntar per a l'informe: límits, clau (`1` de test a TheMealDB), condicions d'ús. → `docs/apis/README.md` + col·lecció de Postman. Resultat: REST Countries v3.1 està deprecada; fem servir la v5 (clau personal, 1.000 peticions/mes, cache màx. 3 dies).
   - [x] Confirmar amb el professor que l'ús de REST Countries (cache ≤ 3 dies, només analítica derivada) és acceptable. → Acceptat el 2026-12-16.
4. [x] **`config.py` + `database.py`** (settings, engine async, sessió, `Base`) i `alembic/env.py` funcionant.
   - [x] Migrar a MongoDB (replica set de 3 nodes): `AsyncMongoClient`, `init_db()` amb els índexs, `check_database()` amb `ping`. Alembic eliminat.
5. [x] **Models d'ingesta** (`ingestion/models.py`): `countries`, `meals`, `meal_ingredients`, `area_country_map`, `etl_runs`. Primera migració (`658ec5da8dad`).
   - [x] Adaptar a REST Countries v5: `(area, cca3)` únic a `area_country_map` (una àrea pot ser més d'un país).
   - [x] Passar els models a documents de MongoDB (`ingestion/models.py`): ingredients incrustats a `meals`, índexs a `INDEXES`.
6. [x] **`http_client.py`**: timeout explícit, reintents amb backoff exponencial per a timeout/5xx/429, cap reintent per a la resta de 4xx (400/401/403/404). El 429 de REST Countries el genera Cloudflare: no llegir-ne el cos com a JSON.
7. [x] **`BaseETL`** (`ingestion/base.py`): crea la fila a `etl_runs`, compta *fetched/stored*, desa errors, marca l'estat final. Un ETL que falla **mai** tomba l'API.
8. [x] **ETL REST Countries** (v5): `GET /countries/v5?limit=100&offset={0,100,200}&response_fields=...` amb `Authorization: Bearer`, mapejar `codes.alpha_3`, `area.kilometers`, `demonyms.eng.m`, `capitals[0].name`; upsert idempotent (`update_one(..., upsert=True)` + `content_hash`).
9. [x] **ETL TheMealDB**: `search.php?f=a..z` amb ~1 petició/s, normalitzar ingredients (minúscules, sense espais), upsert idempotent, `first_seen_at` (`$setOnInsert`) / `last_seen_at` (`$set`). `{"meals": null}` és un resultat buit, no un error.
10. [x] **Mapeig `strArea` → `cca3`** (`mapping.py`) per demònim + excepcions manuals; llistar les àrees no mapejades. Aprofitar `strCountry` de `list.php?a=list` i tenir en compte els gentilicis compartits ("Dominican", "Congolese"...).
   - Fet per gentilici + taula manual (`MANUAL_AREA_MAP`), sense `list.php?a=list`; es recalcula en acabar qualsevol dels dos ETL.
11. [x] **Diagrama d'arquitectura** (draw.io o Mermaid a `docs/architecture/`) i llista de funcionalitats per lliurar el 10/12.

## 🎯 Fins dimecres 16/12 — revisió amb el sistema funcionant

12. [x] **Scheduler** (`scheduler.py`) amb APScheduler + endpoints A3 (`/etl/{source}/run` → 202 amb `run_id`, `/results`, `/history` paginat). Protegits amb `require_admin` de Edu.
13. [x] **`GET /health`**: estat de la BD i de cada font (últim èxit, últim error, edat de les dades).
14. [x] **Analítica — funcions pures** a `analytics/service.py`: Jaccard, Spearman, agregacions. Escriu-les abans que els endpoints; les consultes, com a pipelines d'agregació a `analytics/queries.py`.
15. [x] **Endpoints analítics** (mínim 5, 3 creuats): `coverage`, `ingredients/top`, `landlocked-seafood`, `similarity`, `neighbours`, `correlation`, `catalog/categories`, `catalog/growth`. Validació de paràmetres, rangs de dates i paginació on toqui.
   - Fets els 8 (4 creuats: `coverage`, `landlocked-seafood`, `neighbours`, `correlation`; `ingredients/top`, `similarity` i `catalog/categories` també creuen amb el filtre `region`). Tests a `tests/test_analytics.py`.
16. [x] **Bloc `quality`** a cada resposta: frescor per font, `degraded`, i què falta (àrees no mapejades, països sense receptes).
17. [x] **Documentació OpenAPI**: exemples de petició/resposta i com interpretar cada mètrica (al `description` de cada endpoint).
18. [x] Passar a Edu la llista d'endpoints i exemples de resposta perquè pugui fer els gràfics.

## 🎯 Fins dilluns 21/12 — lliurament

19. [x] **Escenari de fallada**: `make cut-internet` durant una execució d'ETL; comprovar reintents, `/health` amb l'error i analítica servint dades guardades amb `degraded: true`. Fer captures i logs per a l'informe.
   - Fet el 2026-12-21: logs, `/health` i captures (`no_internet.png`, `degraded.png`) a la secció de resiliència de l'informe.
20. [x] **Load test "abans"**: Locust contra `/analytics/similarity` i un altre endpoint, a 10 i 50 usuaris, 60 s cadascun. Desar CSV a `loadtest/results/`.
21. [x] **Millora**: precomputar la matriu de similitud en acabar l'ETL de TheMealDB (col·lecció o Redis) i/o afegir índexs. Repetir el test ("després").
   - Feta amb una cache Redis de `/analytics/similarity` en lloc de precomputar la matriu (decisions del 2026-12-19). A 50 usuaris, mediana 280 → 31 ms i p95 740 → 91 ms (`loadtest/README.md`).
22. [x] **Tests del teu àmbit**: ETL amb l'API mockejada (respx), idempotència, reintents, dos endpoints analítics.
23. [x] **Informe — les teves seccions**: APIs i límits, pipeline d'ingesta, model de dades, fórmules (Jaccard, Spearman, per càpita), resiliència (inclòs el replica set de MongoDB), load test (taula RPS, mediana, p95, errors).
24. [ ] Apuntar les **hores dedicades** per mòdul (es demanen a l'informe).

## 🎤 22–23/12 — presentació

25. [ ] Assajar la demo: ETL real de les dues APIs + escenari de fallada en < 3 min.
