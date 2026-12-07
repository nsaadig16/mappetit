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
- **Paginació:** esquema comú de `pagination.py` (`page/limit`, vegeu la taula de decisions).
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
| 2026-12-06 | Format únic d'error `{"error": {code, message, details, request_id}}` per a tots els status (400–500) | L'enunciat exigeix un sol format d'error a tota l'API; el `request_id` permet trobar la petició als logs | Format per defecte de FastAPI (`{"detail": ...}`); formats diferents per mòdul |
| 2026-12-06 | `code` d'error com a text en majúscules d'una llista tancada a `errors.py` (`VALIDATION_ERROR`, `INVALID_CREDENTIALS`, `TOKEN_EXPIRED`, `FORBIDDEN`, `NOT_FOUND`, `CONFLICT`, `SOURCE_UNAVAILABLE`, `INTERNAL_ERROR`) | El frontend pot distingir casos amb el mateix status HTTP; una llista tancada evita codis inventats a cada mòdul | `code` numèric (redundant amb el status HTTP); codis lliures |
| 2026-12-06 | `details`: llista de camps erronis (`[{"field", "issue"}]`) als errors de validació, `null` a la resta | Forma previsible per al frontend; mostra quin paràmetre falla | Objecte lliure; text concatenat dins de `message` |
| 2026-12-06 | Errors de validació retornen 400 amb el nostre format, no el 422 de FastAPI | L'enunciat demana 400 als endpoints d'usuaris; un sol status per a entrada invàlida a tota l'API | Mantenir el 422 per defecte de FastAPI |
| 2026-12-06 | Excepcions no controlades → 500 `INTERNAL_ERROR` amb missatge genèric; la traça només al log, amb el mateix `request_id` | No exposar detalls interns al client i poder depurar igualment | Retornar la traça o el missatge de l'excepció |
| 2026-12-06 | Login fallit sempre 401 `INVALID_CREDENTIALS` amb el mateix missatge, tant si l'usuari no existeix com si la contrasenya és incorrecta | Requisit de seguretat de l'enunciat: no revelar quins comptes existeixen | Missatges diferents per usuari inexistent i contrasenya errònia |
| 2026-12-06 | `request_id` a la capçalera `X-Request-ID` de totes les respostes i dins del JSON d'error; missatges d'error en anglès | Traçabilitat entre client i logs; anglès coherent amb codis i OpenAPI | `request_id` només als logs; missatges en català |
| 2026-12-06 | Embolcall `{data, meta, quality}` a tots els endpoints `/analytics/*` (també els no paginats, amb `meta` buit); la resta de llistats (`/users`, `/etl/*/history`) només `{data, meta}` | Una sola forma per al frontend; `quality` només té sentit on hi ha dades externes | Embolcall diferent per endpoint; `quality` a totes les respostes |
| 2026-12-06 | `quality = {degraded, sources: {<font>: {last_success, age_hours, last_error}}, missing: [...]}` | Cobreix N1 (dir l'edat de les dades quan una font cau) i B2 (dir què falta) | Només un booleà `degraded`; informar-ho en capçaleres |
| 2026-12-06 | `degraded = true` si l'últim ETL d'alguna font ha fallat o si les seves dades superen 2× l'interval del seu cron | Regla simple i explicable que s'adapta a la freqüència de cada font | Llindar fix en hores per a totes les fonts; només en cas d'error |
| 2026-12-06 | Paginació `page/limit` (per defecte 1/20, màx. 100); `limit` > 100 → 400 `VALIDATION_ERROR`; pàgina fora de rang → 200 amb llista buida; `meta: {page, limit, total, pages}` | És la forma de l'enunciat (`?page=1&limit=20`); validar tots els paràmetres | `offset/limit`; paginació per cursor; retallar `limit` sense avisar |
| 2026-12-06 | IDs enters autoincrementals a totes les taules (també `run_id` dels ETL) — *matisada el 2026-12-07: les entitats de les fonts externes fan servir la seva clau natural* | Simple i suficient per a una sola BD | UUID (més útil si hi hagués diversos serveis o IDs generats al client) |
| 2026-12-06 | Tests contra PostgreSQL real dins de Docker (`make test`) amb fixtures comunes a `conftest.py` (client, usuari, admin i els seus tokens) | Els ETL fan servir `ON CONFLICT` i tipus de Postgres que SQLite no reprodueix igual | SQLite en memòria per als tests |
| 2026-12-06 | Logs JSON amb `timestamp`, `level`, `event`, `request_id` i `user_id` si n'hi ha; els ETL fan servir `run_id` en lloc de `request_id` | Poder seguir una petició o una execució d'ETL a tots els logs | Logs en text pla; logs d'ETL sense identificador |
| 2026-12-06 | `request_log` desa la plantilla de ruta (`/users/{user_id}`), no la ruta real | Les estadístiques "peticions per endpoint" agrupen bé | Ruta real (cada ID seria un endpoint diferent) |
| 2026-12-06 | Soft delete d'usuaris (`deleted_at`): no poden fer login, els seus tokens deixen de valer (`get_current_user` ho comprova), no surten a `GET /users` i el nom d'usuari no es pot reutilitzar | Comportament coherent i fàcil de provar; no perdre l'historial d'ús | Esborrat físic; permetre reutilitzar el nom d'usuari |
| 2026-12-06 | Primera migració: Naïm (taules d'ingesta); Edu genera la de `users` a sobre | Evitar dos `head` a Alembic | Migracions en paral·lel i `alembic merge heads` |
| 2026-12-06 | Desplegament al núvol: es decideix el 17/12, després de la revisió | L'enunciat l'anima però no l'exigeix; primer els requisits obligatoris | Comprometre-s'hi ara |
| 2026-12-06 | Settings amb `pydantic-settings` en una instància única (`get_settings()` amb `lru_cache`); variables obligatòries sense valor per defecte (`DATABASE_URL`, `JWT_SECRET`, `BOOTSTRAP_ADMIN_PASSWORD`) | L'app no arrenca si falta un secret, en lloc de fer servir un valor insegur | Llegir `os.environ` a cada mòdul; valors per defecte per als secrets |
| 2026-12-06 | `naming_convention` a la `MetaData` de `Base` (`pk_`, `fk_`, `uq_`, `ix_`, `ck_`) | Noms de restriccions deterministes: Alembic pot generar `downgrade` i esborrar-les pel nom | Deixar que Postgres posi noms automàtics |
| 2026-12-06 | Alembic async (`create_async_engine` + `run_sync`) amb la mateixa `DATABASE_URL` de `settings`; `env.py` importa tots els mòduls de models i activa `compare_type` | Un sol driver (asyncpg) i una sola font de configuració; `--autogenerate` detecta totes les taules i els canvis de tipus | Driver síncron (psycopg) només per a Alembic; URL duplicada a `alembic.ini` |
| 2026-12-06 | Pool de connexions `pool_size=10`, `max_overflow=10`, `pool_pre_ping=True`; `check_database()` amb timeout de 2 s per a `/health` | Recupera connexions trencades si la BD es reinicia; `/health` no es penja si la BD no respon | Pool per defecte (5); `/health` sense timeout |
| 2026-12-06 | Volums de `backend/src` i `backend/alembic` muntats al contenidor del backend | Les migracions generades amb `make revision` apareixen al repo i el codi es pot editar sense reconstruir la imatge | Reconstruir la imatge a cada canvi; copiar les migracions a mà |
| 2026-12-07 | REST Countries **v5** (`https://api.restcountries.com`) en lloc de la v3.1 | La v3.1 (i v1–v4) està deprecada i ja no retorna dades; la v5 és l'única mantinguda | Seguir amb la v3.1 (retorna error `countries.version_deprecated`); canviar de font de països |
| 2026-12-07 | Clau personal de REST Countries a `COUNTRIES_API_KEY`, enviada a la capçalera `Authorization: Bearer` | La v5 exigeix clau; a la capçalera no queda a les URL que es loguegen | Paràmetre `?api-key=` a la URL (acabaria als logs) |
| 2026-12-07 | ETL de REST Countries amb una sola crida paginada (`limit=100`, 3 pàgines) i `response_fields` | La v5 ja no limita a 10 els camps; 3 peticions per execució dins de la quota de 1.000/mes | Dues crides a `/all` amb camps diferents i fusionar per `cca3` (necessari a la v3.1) |
| 2026-12-07 | Freqüència d'ingesta: TheMealDB cada 12 h, REST Countries diària a les 03:00 | ~1.560 peticions/mes a una clau compartida de TheMealDB; ~90/mes (~9 % de la quota) a REST Countries, i les dades no superen mai els 3 dies de cache permesos | Execució horària (massa càrrega i quota); setmanal (incompleix el límit de 3 dies de cache de REST Countries) |
| 2026-12-07 | Autolimitar TheMealDB a 1 petició/s (`MEALDB_MIN_INTERVAL_SECONDS`) | No publica cap límit i la clau `1` és compartida per tots els usuaris gratuïts | Sense límit (risc de bloqueig); descarregar en paral·lel |
| 2026-12-07 | De REST Countries només s'exposa analítica derivada; les dades crues només a l'admin (`/admin/raw`) | Les condicions prohibeixen reexposar el dataset com a API o descàrrega (pendent de confirmar amb el professor) | Endpoint públic `/countries` amb les dades tal qual |
| 2026-12-07 | Clau natural de la font com a PK de les entitats externes: `countries.cca3` i `meals.id` = `idMeal` (sense autoincrement) | L'upsert `ON CONFLICT` és directe sobre la clau de la font i les relacions (`borders`, mapeig d'àrees) usen el mateix codi | ID autoincremental + columna única amb la clau externa |
| 2026-12-07 | Columna `content_hash` (SHA-256) a `countries` i `meals` | L'upsert només actualitza `updated_at`/el contingut si el registre ha canviat; permet comptar canvis reals per execució | Comparar camp a camp; reescriure sempre |
| 2026-12-07 | `meals.first_seen_at` (només en inserir) i `last_seen_at` (a cada execució) | `first_seen_at` és la base de `/analytics/catalog/growth`; `last_seen_at` detecta receptes que desapareixen | Només `updated_at` (no distingeix alta de modificació) |
| 2026-12-07 | `meal_ingredients` amb PK composta `(meal_id, ingredient)`, ingredient normalitzat com a text i `ON DELETE CASCADE` | Consultes de Jaccard i top d'ingredients directes amb un `GROUP BY ingredient`; sense duplicats per recepta | Taula `ingredients` separada amb ID i taula pont; 20 columnes com a la font |
| 2026-12-07 | Llistes i objectes petits com a tipus de Postgres: `borders`/`tags` en `ARRAY`, `languages` en `JSONB` | Es llegeixen sempre sencers amb la fila; evita taules auxiliars | Taules relacionals per a cada llista; text separat per comes |
| 2026-12-07 | Valors tancats (`etl_runs.source`, `trigger`, `status`; `area_country_map.method`) amb `CHECK` en lloc d'`ENUM` de Postgres | Afegir un valor és només canviar el `CHECK` en una migració; noms deterministes per la `naming_convention` | `ENUM` de Postgres (alterar-lo a Alembic és feixuc); text lliure |
| 2026-12-07 | `area_country_map` amb clau primària `(area, cca3)` i `method` (`demonym`/`manual`) — *pendent d'aplicar al model; la primera migració encara té PK només `area`* | Hi ha gentilicis compartits per més d'un país ("Dominican", "Congolese", "Channel Islander"); `method` permet explicar a l'informe com s'ha fet cada mapeig | PK només `area` (perd països); triar un sol país per àrea |
