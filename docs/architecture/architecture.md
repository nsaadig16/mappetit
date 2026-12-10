# Mappetit — Funcionalitats

**Equip:** Naïm Saadi Gallego · Eduard Térmens Botanch
**APIs:** TheMealDB (receptes) + REST Countries v5 (països)
**Stack:** FastAPI · MongoDB (replica set de 3 nodes) · React + Vite · Docker Compose

Mappetit relaciona la cuina del món amb dades geogràfiques i demogràfiques dels països: quins
països tenen receptes, què hi cuinen i si la geografia (mida, població, accés al mar, veïns)
s'hi relaciona.

## Mòduls opcionals

**No implementem els mòduls E (gRPC) ni F (quantum).** Ens centrem en els mòduls obligatoris.

---

## Mòdul A — Ingesta de dades (DISL)

| Font | Què n'extraiem | Límit / freqüència |
|---|---|---|
| TheMealDB | Receptes: nom, categoria, àrea (`strArea`), ingredients normalitzats | Clau de test `1`; ~1 petició/s; `search.php?f=a..z` |
| REST Countries v5 | `cca3`, nom, superfície, població, demònim, capital, regió, sense litoral, fronteres | Clau personal; 1.000 peticions/mes; cache màx. 3 dies |

- ETL per a cada font sobre una classe comuna `BaseETL`: desa a `etl_runs` l'inici, el final,
  els registres obtinguts i desats, i els errors.
- **Idempotent:** upsert per clau natural (`idMeal`, `cca3`) i `content_hash`.
- **Mapeig `strArea` → `cca3`** per demònim, amb excepcions manuals. Les àrees no mapejades es llisten.
- **Execució en segon pla** amb APScheduler, sense bloquejar l'API.

| Endpoint | Funció | Accés |
|---|---|---|
| `POST /etl/{source}/run` | Llança un ETL; retorna 202 amb `run_id` | Admin |
| `GET /etl/{source}/results` | Resultat de l'última execució | Admin |
| `GET /etl/{source}/history` | Historial paginat d'execucions | Admin |

## Mòdul B1 — Autenticació i rols

Rols: `admin` i `user`. JWT d'accés i de refresc, contrasenyes amb argon2.

| Endpoint | Funció | Accés |
|---|---|---|
| `POST /auth/register` | Crear compte (rol `user` per defecte; només un admin crea admins) | Públic |
| `POST /auth/login` | Retorna els tokens, la caducitat i el rol; mateix 401 per a usuari o contrasenya erronis | Públic |
| `POST /auth/refresh` | Nou token d'accés a partir del de refresc | Amb token |
| `POST /auth/logout` | Revoca el token de refresc | Amb token |
| `GET/PUT/DELETE /users/{id}` | Perfil, edició parcial, soft delete | Propietari o admin |
| `GET /users` | Llista paginada amb filtre per rol | Admin |
| `PUT /users/{id}/role` | Canviar el rol | Admin |

## Mòdul B2 — Endpoints analítics

Totes les respostes fan servir l'embolcall `data` · `meta` · `quality`. El bloc `quality` indica
la frescor de cada font, `degraded` i les dades que falten (àrees no mapejades, països sense receptes).

| Endpoint | Què calcula | Fonts |
|---|---|---|
| `GET /analytics/coverage` | Receptes per país i per regió, receptes per milió d'habitants, països sense receptes | **Creuat** |
| `GET /analytics/landlocked-seafood` | Proporció de receptes amb peix o marisc en països sense litoral i en països amb costa | **Creuat** |
| `GET /analytics/neighbours` | Similitud (Jaccard d'ingredients) entre països veïns i entre països no veïns | **Creuat** |
| `GET /analytics/correlation` | Correlació de Spearman entre una variable del país (superfície, població) i el nombre o la diversitat de receptes | **Creuat** |
| `GET /analytics/similarity` | Matriu de similitud de Jaccard entre cuines a partir dels ingredients | TheMealDB (+ països) |
| `GET /analytics/ingredients/top` | Ingredients més freqüents, filtrables per àrea, regió i categoria; paginat | TheMealDB (+ països) |
| `GET /analytics/catalog/categories` | Distribució de receptes per categoria, filtrable per àrea | TheMealDB |
| `GET /analytics/catalog/growth` | Receptes noves al llarg del temps (`first_seen_at`), amb rang de dates | TheMealDB |

Hi ha 8 endpoints, 4 dels quals creuen les dues fonts (se'n demanen 5, amb 3 creuats). Tots validen
els paràmetres i fan servir el format d'error únic `{"error": {code, message, details, request_id}}`.
Es documenten a OpenAPI amb exemples i amb una explicació de com interpretar cada mètrica.

## Mòdul C — Interfície

**C1. Dashboard d'usuari:** registre i login; resums agregats; gràfics superposats de les dues fonts
(p. ex. receptes per país sobre població, o marisc a països amb i sense litoral); avís visible quan les
dades estan degradades.

**C2. Dashboard d'admin:** CRUD d'usuaris; dades crues (`/admin/raw/{col·lecció}`); llançar ETLs i
veure'n l'estat i l'historial; estadístiques d'ús (`/admin/usage`: peticions per endpoint i per usuari,
taxa d'errors); salut de cada font.

## Mòdul D — Desplegament

`make up` des d'un clon net aixeca el frontend, l'API i el replica set de MongoDB amb Docker Compose.
La configuració ve de variables d'entorn, amb plantilla `.env.example`.

---

## Requisits no funcionals

**N1. Resiliència**
- `http_client` amb timeout explícit i reintents amb backoff exponencial per a timeouts, 5xx i 429.
  La resta de 4xx no es reintenten.
- Si una font cau, l'API continua servint les dades guardades i indica quina edat tenen. Un ETL fallit no tomba l'API.
- `GET /health` informa de l'estat de la BD i de cada font (últim èxit, últim error, edat de les dades).
- **Escenari de fallada de la demo:** tallar la connexió a internet durant una execució d'ETL i mostrar
  els reintents, l'error a `/health` i l'analítica servint dades guardades amb `degraded: true`.

**N2. Prova de càrrega**
- Eina: Locust, contra `/analytics/similarity` i un altre endpoint, a 10 i 50 usuaris durant 60 s cadascun.
- Mètriques: peticions per segon, mediana i p95 de latència, taxa d'errors.
- Millora prevista: precalcular la matriu de similitud en acabar l'ETL i/o afegir índexs. Es comparen les xifres d'abans i de després.

**N3. Seguretat, observabilitat i tests**
- Sense secrets al repositori. CORS restringit a l'origen del frontend.
- Logs JSON amb structlog, `X-Request-ID` a totes les línies de log, sense contrasenyes ni tokens.
- Mínim 10 tests: autenticació, un ETL amb l'API mockejada (respx) i dos endpoints analítics. CI amb GitHub Actions.