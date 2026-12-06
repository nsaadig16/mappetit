# Decisions de disseny i convencions

Font per a la secció d'arquitectura de l'informe (decisions **i alternatives descartades**).
Afegiu una fila cada cop que es prengui una decisió nova; no esborreu files, marqueu-les com a
substituïdes si canvien.

## Convencions

- **Idioma:** documentació, docstrings i comentaris en català; identificadors de codi en anglès.
- **Estructura del backend:** un paquet per domini a `backend/src/app/` (`auth`, `users`,
  `ingestion`, `analytics`, `admin`, `health`), cadascun amb `router.py`, `service.py`,
  `models.py` i `schemas.py` segons calgui. Els routers no contenen lògica de negoci.
- **Configuració:** tota a `config.py` (pydantic-settings) llegida de `.env`; cada variable nova
  també a `.env.example`.
- **BD:** SQLAlchemy 2 async + asyncpg; tot canvi d'esquema via migració d'Alembic
  (`make revision m="..."`). Coordineu-vos abans de crear-ne una per no bifurcar l'historial.
- **Errors:** un sol format a tota l'API, definit a `errors.py`:
  `{"error": {"code", "message", "details", "request_id"}}`.
- **Respostes analítiques:** embolcall de `envelope.py` amb `data`, `meta` i `quality`.
- **Paginació:** esquema comú de `pagination.py` (per tancar a l'acord inicial).
- **Crides externes:** sempre a través de `ingestion/http_client.py` (timeout + reintents).
- **Logs:** JSON amb structlog, amb `request_id`; mai passwords ni tokens.
- **Git:** commits convencionals (`feat:`, `fix:`, `docs:`, `chore:`...); canvis a `main` via PR.

## Taula de decisions

| Data | Decisió | Motiu | Alternatives descartades |
|---|---|---|---|
| 2026-12-04 | APIs: TheMealDB + REST Countries | Domini i estructura diferents (receptes vs. països), cosa que exigeix l'enunciat; es poden creuar per àrea/país | *per completar* |
| 2026-12-04 | Backend amb FastAPI (Python 3.12) | *per completar* | *per completar* |
| 2026-12-04 | PostgreSQL 17 com a BD | Permet upserts idempotents amb `ON CONFLICT` per als ETL | *per completar* |
| 2026-12-04 | Redis per a cache | Cache d'analítica i candidat per a la millora del load test | *per completar* |
| 2026-12-04 | APScheduler dins del procés del backend per als ETL programats | ETL en segon pla sense bloquejar l'API i sense un servei extra | *per completar* |
| 2026-12-04 | Xarxes Docker `internal` (sense sortida) i `egress` (només backend) | Permet simular la caiguda de les fonts a la demo tallant només `egress` (`make cut-internet`) | *per completar* |
| 2026-12-04 | JWT d'accés + refresc (amb `jti` per revocar) i hash argon2 | *per completar* | *per completar* |
| 2026-12-04 | Frontend amb React + Vite + TanStack Query + Recharts | *per completar* | *per completar* |
