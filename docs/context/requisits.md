# Requisits del Projecte 2 — checklist

Resum amb paraules nostres de l'enunciat (Web Services, CD 26/27). L'original en PDF no es
puja al repo: cadascú el té a `docs/enunciat/` (ignorat per git).
Marqueu `[x]` quan un requisit estigui fet **i provat**. Entre claudàtors, on es fa al repo.

## Calendari

| Data | Fita | Pes |
|---|---|---|
| Dj 10/12 | Esborrany del diagrama d'arquitectura + funcionalitats; declarar mòduls opcionals | fins a −3 |
| Dc 16 – Dj 17/12 | Revisió a classe amb el sistema funcionant | fins a −4 |
| Dl 21/12, 23:59 | Informe PDF + enllaç al repo + diapositives PDF | 18 pts |
| Dt 22 – Dc 23/12 | Presentació (10 min) + demo en directe + preguntes (3 min) | 12 pts |

Nota sobre 30: informe 10 · repositori 8 · presentació 12 · seguiment de 0 a −10.

## Mòdul A — Integració i agregació de dades

### A1. APIs
- [x] Mínim dues APIs públiques de domini o estructura diferent (TheMealDB + REST Countries) [`ingestion/sources/`]
- [ ] Parella registrada a la taula de grups (no repetida per cap altre equip)
- [x] Documentat per a cada API: límit de peticions, si cal clau, si les condicions permeten guardar dades → justifica la freqüència d'ingesta [`docs/apis/README.md`] (ús de REST Countries confirmat amb el professor el 2026-12-16)

### A2. Capa d'ingesta (DISL) — un ETL per API [`ingestion/`]
- [x] Descarrega, normalitza i neteja les dades
- [x] Idempotent: executar-lo dos cops no crea duplicats (upsert per `_id` a MongoDB)
- [x] Respecta el límit de peticions de la font
- [x] Guarda només la part rellevant de les dades crues
- [x] Registra cada execució: inici, fi, registres descarregats, registres guardats, errors [`ingestion/base.py`, `tests/test_etl_*.py`]
- [x] S'executa en segon pla de forma programada, sense bloquejar l'API [`ingestion/scheduler.py`]

### A3. Endpoints d'ETL (només admin)
- [x] `POST /etl/{source}/run` → 202 amb identificador d'execució [`ingestion/router.py`, `tests/test_etl_endpoints.py`]
- [x] `GET /etl/{source}/results` → resultat de l'última execució
- [x] `GET /etl/{source}/history` → historial paginat

## Mòdul B — API REST

### B1. Autenticació i rols [`auth/`, `users/`]
- [x] JWT amb token d'accés i de refresc
- [x] Contrasenyes només com a hash amb sal
- [x] Rols: admin (accés total) i usuari (només recursos propis)
- [x] `POST /auth/register` — rol `user` per defecte; només un admin pot crear admins (201 / 400, 409)
- [x] `POST /auth/login` — retorna access, refresh, caducitat i rol (200 / 401)
- [x] Usuari inexistent i contrasenya incorrecta donen el **mateix** 401
- [x] `POST /auth/refresh` (200 / 401)
- [x] `POST /auth/logout` invalida el refresc (204 / 401)
- [x] `GET /users/{id}` — propi o admin (200 / 401, 403, 404)
- [x] `PUT /users/{id}` — actualització parcial, propi o admin (200 / 400, 401, 403, 404)
- [x] `DELETE /users/{id}` — soft delete, propi o admin (204 / 401, 403, 404)
- [x] `GET /users?page=&limit=&role=` — paginat, només admin (200 / 401, 403)
- [x] `PUT /users/{id}/role` — només admin (200 / 400, 401, 403, 404)
- [ ] Si canviem rutes o payloads respecte l'enunciat, justificar-ho a l'informe

### B2. Endpoints analítics [`analytics/`]
- [x] Mínim 5 endpoints analítics (8) [`analytics/router.py`, `tests/test_analytics.py`]
- [x] Mínim 3 combinen dades de les dues fonts (`coverage`, `landlocked-seafood`, `neighbours`, `correlation`)
- [x] Anàlisi amb sentit: correlacions, agregacions, tendències, filtres...
- [x] Filtres, rangs de dates i paginació on tingui sentit; tots els paràmetres validats
- [x] Dades que falten indicades explícitament a la resposta (quina font o període és incomplet)
- [x] JSON estructurat, codis d'estat coherents i **un sol format d'error** a tota l'API [`errors.py`, `tests/test_errors.py`]
- [x] Cada endpoint documentat a OpenAPI amb exemples de petició/resposta i com interpretar cada mètrica
- [x] Serveixen tant el dashboard d'usuari com el d'admin

## Mòdul C — Interfície [`frontend/`]

### C1. Dashboard d'usuari
- [x] Registre i login
- [x] Veure i explorar resums i analítiques
- [x] Gràfics superposats que comparen les dues fonts

### C2. Dashboard d'admin
- [x] Login
- [x] CRUD d'usuaris
- [x] Veure les dades crues
- [x] Llançar ETLs i veure'n l'estat i l'historial
- [x] Estadístiques d'ús (peticions per endpoint, per usuari, taxa d'errors) i salut de cada font

### Ús d'IA a la UI
- [ ] Anotar eines, models i prompts mentre es fa (cal a l'informe, amb exemples de codi generat i què ha funcionat i què no)

## Mòdul D — Desplegament
- [x] Arrenca des d'un clon net amb una sola comanda documentada (`make up`)
- [ ] (Opcional, es valora) desplegament al núvol

## Requisits no funcionals

### N1. Resiliència
- [x] Timeout explícit a totes les crides externes
- [x] Reintents amb backoff exponencial i màxim d'intents per a timeout, 5xx i 429
- [x] Cap reintent per a la resta de 4xx [`ingestion/http_client.py`, `tests/test_http_client.py`]
- [x] Si una font cau, es continuen servint les dades guardades i la resposta diu quina antiguitat tenen
- [x] Un ETL que falla mai tomba l'API
- [x] `GET /health`: estat de la BD i de cada font (últim èxit, últim error) [`health/`, `tests/test_health.py`]
- [x] Escenari de fallada preparat per a la demo (desconnectar la xarxa `egress`) [`make cut-internet`; provat el 2026-12-21]

### N2. Prova de càrrega [`loadtest/`]
- [x] Eina: Locust [`loadtest/locustfile.py`, `make loadtest`]
- [x] Mínim 2 endpoints, un d'ells analític (`/analytics/similarity` i `/health`)
- [x] Dos nivells de càrrega (10 i 50 usuaris), mínim 60 s cadascun
- [x] Per a cada execució: peticions/s, latència mediana i p95, taxa d'errors
- [x] Identificar el coll d'ampolla principal (Jaccard a Python a l'event loop)
- [x] Aplicar com a mínim una millora (índex, cache, precomputació) i comparar abans/després (cache Redis) [`loadtest/README.md`]
- [x] Mai contra les APIs públiques, només contra la nostra plataforma

### N3. Seguretat, observabilitat i tests
- [x] Cap secret al repo; configuració per variables d'entorn amb plantilla (`.env.example`)
- [x] Tota l'entrada validada
- [x] CORS restringit als orígens de la nostra UI
- [x] Logs estructurats en JSON
- [x] Cada petició té un identificador que apareix a totes les seves línies de log
- [x] Mai es loguegen contrasenyes ni tokens [`logging.py`, `tests/test_infra.py`]
- [x] Mínim 10 tests automàtics, que cobreixin:
  - [x] autenticació [`tests/test_auth.py`, `tests/test_users.py`]
  - [x] un ETL amb l'API externa mockejada [`tests/test_etl_*.py`]
  - [x] dos endpoints analítics [`tests/test_analytics.py`]

## Millores opcionals (no obligatòries, poden pujar la nota del criteri)
- [ ] Circuit breaker per font externa
- [ ] Rate limiting per usuari
- [x] CI que executa els tests a cada push i PR [`.github/workflows/ci.yml`]
- [ ] Actualitzacions en directe al dashboard (WebSockets / SSE)
- [ ] Rotació del token de refresc

Mòduls opcionals E (gRPC) i F (quàntica): **descartats**.

## Lliurables

### Informe (PDF)
- [x] Resum amb les funcionalitats principals
- [x] Diagrama d'arquitectura + decisions de disseny **i alternatives descartades** (`docs/context/decisions.md`)
- [x] APIs integrades: per què, límits, pipeline d'ingesta
- [x] Model de dades, lògica d'agregació i fórmules
- [x] Documentació de l'API: llista d'endpoints, flux d'autenticació, exemples de petició/resposta
- [x] Estratègia de resiliència i resultat de l'escenari de fallada
- [x] Prova de càrrega: mètode, resultats i millora aplicada
- [x] Estratègia de logs amb exemples
- [x] Captures de les interfícies d'usuari i d'admin
- [ ] Informe d'ús d'IA a la UI, amb prompts i exemples
- [x] Guia de desplegament
- [ ] Hores dedicades per cada membre a cada mòdul

### Repositori (GitHub)
- [x] README amb instal·lació, exemples de crides a l'API i plantilla de variables d'entorn [`README.md`]
- [x] Tests automàtics inclosos [`backend/tests/`, `frontend/src/*.test.ts`]
- [x] L'historial de commits mostra la feina dels dos membres

### Presentació (diapositives en PDF)
- [ ] 10 min + 3 min de preguntes; parlen els dos
- [ ] Sistema funcionant en directe
- [ ] Una ingesta real de les dues APIs
- [ ] Insights agregats per a un usuari concret
- [ ] Escenari de fallada
- [ ] Explicar la lògica d'anàlisi i defensar les decisions de disseny

## Ús d'IA i integritat acadèmica
- [ ] Declarar tot ús d'IA generativa (eina i prompts), no només a la UI
- [ ] Tots dos hem de poder explicar qualsevol part del sistema