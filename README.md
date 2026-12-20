# Mappetit

Plataforma que creua les receptes de **TheMealDB** amb les dades dels països de **REST Countries**
per respondre preguntes com quins països tenen més receptes de les que tocaria per població, si
els veïns cuinen amb els mateixos ingredients o si el peix és només cosa dels països amb costa.

Projecte 2 (Web Services) de Computació Distribuïda, UdL 2026/27 · Naïm Saadi Gallego i Eduard Térmens Botanch.

**Stack:** FastAPI (Python 3.12) · MongoDB (replica set de 3 nodes) · Redis · React + Vite · nginx · Docker Compose.
L'arquitectura és a [`docs/architecture/`](docs/architecture/) i les decisions de disseny a
[`docs/context/decisions.md`](docs/context/decisions.md).

## Instal·lació

Cal **Docker** amb Docker Compose, **make** i una clau gratuïta de [REST Countries](https://restcountries.com)
(TheMealDB fa servir la clau pública de prova `1` i no en necessita cap).

```bash
git clone git@github.com:nsaadig16/mappetit.git
cd mappetit
cp .env.example .env
```

Edita `.env` i canvia com a mínim els tres valors `change-me`:

| Variable | Valor |
|---|---|
| `JWT_SECRET` | Una cadena llarga i aleatòria: `openssl rand -hex 32` |
| `BOOTSTRAP_ADMIN_PASSWORD` | La contrasenya de l'admin inicial (usuari `admin`) |
| `COUNTRIES_API_KEY` | La teva clau de REST Countries |

I aixeca-ho tot amb una sola comanda:

```bash
make up
```

| Servei | Adreça |
|---|---|
| Web | http://localhost:8080 |
| API | http://localhost:8000 |
| Documentació interactiva (OpenAPI) | http://localhost:8000/docs |

La primera vegada el replica set triga uns segons a triar primari. Uns 10 s després d'arrencar,
l'API llança sola l'ETL de cada font que no tingui dades de les últimes 24 h; TheMealDB triga
uns 30 s (1 petició per segon). Pots seguir-ho amb `make logs` o a la pàgina *Data sources* de l'admin.

## Comandes

| Comanda | Què fa |
|---|---|
| `make up` | Construeix i arrenca tots els serveis |
| `make down` | Els atura (les dades es queden als volums de MongoDB) |
| `make logs` | Logs JSON del backend en directe |
| `make test` | Tests del backend contra el replica set (base de dades separada `mappetit_test`) |
| `make lint` | Ruff sobre el backend |
| `make mongo-shell` · `make rs-status` | Consola de MongoDB · estat de cada node del replica set |
| `make cut-internet` · `make restore-internet` | Talla i restaura la sortida a internet del backend (escenari de fallada) |
| `make loadtest u=10 tag=before` | Prova de càrrega amb Locust (vegeu [`loadtest/README.md`](loadtest/README.md)) |

Els tests del frontend s'executen amb `cd frontend && npm ci && npm test` (Node 22.18 o superior).

## Variables d'entorn

Totes es llegeixen de `.env`; la plantilla és [`.env.example`](.env.example). Les marcades amb * són obligatòries:
l'API no arrenca si falten.

| Variable | Per defecte | Què és |
|---|---|---|
| `MONGODB_URL`* | `mongodb://mongo1:27017,mongo2:27017,mongo3:27017/?replicaSet=rs0` | Connexió al replica set |
| `MONGODB_DB` | `mappetit` | Nom de la base de dades |
| `REDIS_URL` | `redis://redis:6379/0` | Cache de `/analytics/similarity` (si Redis cau, es calcula igualment) |
| `ANALYTICS_CACHE_TTL_SECONDS` | `21600` | Vida de cada resultat a la cache; `0` la desactiva |
| `JWT_SECRET`* | — | Clau per signar els tokens |
| `JWT_ALGORITHM` | `HS256` | Algorisme de signatura |
| `ACCESS_TOKEN_TTL_MINUTES` | `15` | Vida del token d'accés |
| `REFRESH_TOKEN_TTL_DAYS` | `7` | Vida del token de refresc |
| `BOOTSTRAP_ADMIN_USERNAME` | `admin` | Admin creat a l'arrencada si no existeix |
| `BOOTSTRAP_ADMIN_PASSWORD`* | — | Contrasenya d'aquest admin |
| `MEALDB_BASE_URL` | `https://www.themealdb.com/api/json/v1/1` | API de TheMealDB |
| `COUNTRIES_BASE_URL` | `https://api.restcountries.com` | API de REST Countries v5 |
| `COUNTRIES_API_KEY`* | — | Clau personal de REST Countries |
| `HTTP_TIMEOUT_SECONDS` | `10` | Timeout de cada crida externa |
| `HTTP_MAX_RETRIES` | `4` | Intents màxims per crida (timeout, xarxa, 5xx i 429) |
| `MEALDB_MIN_INTERVAL_SECONDS` | `1` | Interval mínim entre peticions a TheMealDB |
| `ETL_MEALDB_CRON` | `0 */12 * * *` | Quan s'executa l'ETL de TheMealDB (cron, UTC) |
| `ETL_COUNTRIES_CRON` | `0 3 * * *` | Quan s'executa l'ETL de REST Countries (cron, UTC) |
| `ETL_SCHEDULER_ENABLED` | `true` | `false` desactiva els ETL programats |
| `CORS_ORIGINS` | `http://localhost:5173,http://localhost:8080` | Orígens de la UI, separats per comes |
| `LOG_LEVEL` | `INFO` | Nivell dels logs |

## Exemples de crides a l'API

Tots els exemples són contra `http://localhost:8000`. L'admin inicial és `admin` amb la contrasenya de
`BOOTSTRAP_ADMIN_PASSWORD`.

**Registre** (rol `user` per defecte; només un admin pot crear admins):

```bash
curl -X POST http://localhost:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"username": "ana", "email": "ana@example.com", "password": "una-contrasenya-llarga"}'
```

**Login**: retorna el token d'accés (15 min), el de refresc (7 dies), la caducitat en segons i el rol.

```bash
curl -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username": "ana", "password": "una-contrasenya-llarga"}'
```

```json
{"access_token": "eyJhbGciOiJI…", "refresh_token": "eyJhbGciOiJI…", "token_type": "bearer", "expires_in": 900, "role": "user"}
```

La resta d'endpoints porten el token d'accés a la capçalera `Authorization`:

```bash
TOKEN=eyJhbGciOiJI…   # el valor de access_token

# Receptes i població per regió (combina les dues fonts)
curl "http://localhost:8000/analytics/coverage?group_by=region&limit=2" -H "Authorization: Bearer $TOKEN"
```

```json
{
  "data": {
    "summary": {"total_recipes": 790, "mapped_recipes": 790, "countries": 250, "countries_with_recipes": 63, "country_coverage": 0.252},
    "items": [
      {"region": "Europe", "countries": 53, "countries_with_recipes": 21, "population": 738119726, "recipes": 317, "recipes_per_million": 0.4295},
      {"region": "Americas", "countries": 56, "countries_with_recipes": 18, "population": 1047659150, "recipes": 208, "recipes_per_million": 0.1985}
    ]
  },
  "meta": {"page": 1, "limit": 2, "total": 6, "pages": 3, "filters": {"group_by": "region", "region": null, "min_recipes": 0, "sort": "recipes"}},
  "quality": {"degraded": false, "sources": {"mealdb": {"last_success": "…", "age_hours": 23.1, "last_error": null}, "countries": {"…": "…"}}, "missing": ["…"]}
}
```

Totes les respostes analítiques porten `quality`: si una font falla o les seves dades són massa antigues,
`degraded` és `true` i `age_hours` diu l'antiguitat de les dades que s'estan servint.

```bash
# Els veïns comparteixen més ingredients que la resta? (Jaccard + test de Mann-Whitney)
curl "http://localhost:8000/analytics/neighbours?limit=5" -H "Authorization: Bearer $TOKEN"

# Ingredients més usats en una regió
curl "http://localhost:8000/analytics/ingredients/top?region=Asia&limit=10" -H "Authorization: Bearer $TOKEN"

# Renovar el token d'accés i tancar la sessió (revoca el token de refresc)
curl -X POST http://localhost:8000/auth/refresh -H "Content-Type: application/json" -d '{"refresh_token": "…"}'
curl -X POST http://localhost:8000/auth/logout  -H "Content-Type: application/json" -d '{"refresh_token": "…"}'

# Estat de la base de dades i de cada font (públic)
curl http://localhost:8000/health
```

**Només admin**: llançar un ETL (respon 202 amb el `run_id`) i consultar-ne el resultat i l'historial.

```bash
curl -X POST http://localhost:8000/etl/mealdb/run -H "Authorization: Bearer $TOKEN"
curl http://localhost:8000/etl/mealdb/results -H "Authorization: Bearer $TOKEN"
curl "http://localhost:8000/etl/countries/history?page=1&limit=20" -H "Authorization: Bearer $TOKEN"
curl "http://localhost:8000/users?page=1&limit=20&role=user" -H "Authorization: Bearer $TOKEN"
```

**Errors**: totes les respostes d'error tenen el mateix format, amb el `request_id` que també surt a la
capçalera `X-Request-ID` i a totes les línies de log d'aquella petició.

```bash
curl "http://localhost:8000/analytics/coverage?limit=500" -H "Authorization: Bearer $TOKEN"
```

```json
{"error": {"code": "VALIDATION_ERROR", "message": "Invalid request", "details": [{"field": "limit", "issue": "Input should be less than or equal to 100"}], "request_id": "294f57e8247e4560986d6e0b299cd85b"}}
```

## Endpoints

La llista completa, amb exemples i com interpretar cada mètrica, és a http://localhost:8000/docs.

| Grup | Endpoints | Accés |
|---|---|---|
| Autenticació | `POST /auth/register` · `/auth/login` · `/auth/refresh` · `/auth/logout` | Públic (crear un admin requereix ser admin) |
| Usuaris | `GET /users?page=&limit=&role=` · `PUT /users/{id}/role` | Admin |
| | `GET` · `PUT` · `DELETE /users/{id}` | El mateix usuari o admin |
| Analítica | `GET /analytics/coverage` · `/ingredients/top` · `/catalog/categories` · `/catalog/growth` · `/similarity` · `/neighbours` · `/correlation` · `/landlocked-seafood` | Usuari autenticat |
| Receptes | `GET /recipes` · `GET /recipes/{id}` | Usuari autenticat |
| ETL | `POST /etl/{source}/run` · `GET /etl/{source}/results` · `/history` · `/runs/{run_id}` (`source`: `mealdb` o `countries`) | Admin |
| Administració | `GET /admin/usage?days=` · `GET /admin/raw/{table}` | Admin |
| Salut | `GET /health` | Públic |

## Escenari de fallada

```bash
make cut-internet   # el backend perd la sortida a internet
# El port 8000 queda tallat amb la xarxa egress: l'API es crida a través de la web (8080/api)
curl -X POST http://localhost:8080/api/etl/mealdb/run -H "Authorization: Bearer $TOKEN"   # l'ETL reintenta i falla
curl http://localhost:8080/api/health   # la font surt com a failing, amb l'últim error
make restore-internet
```

Mentre la font falla, l'analítica continua servint les dades guardades amb `quality.degraded = true`, i la
web ho mostra amb un avís a dalt de cada pàgina.

## Estructura del repositori

| Carpeta | Contingut |
|---|---|
| `backend/` | API FastAPI: un paquet per domini a `src/app/` (`auth`, `users`, `ingestion`, `analytics`, `recipes`, `admin`, `health`) i tests a `tests/` |
| `frontend/` | Web React (vegeu [`frontend/README.md`](frontend/README.md)) |
| `loadtest/` | Prova de càrrega amb Locust i resultats |
| `docs/` | APIs externes, arquitectura, decisions i informe |
