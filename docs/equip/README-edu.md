# Edu — Autenticació, usuaris, interfície i qualitat

Responsable de: autenticació i rols (B1), infraestructura transversal de l'API (errors, logs,
request id, ús), interfície d'usuari i d'administració (Mòdul C), tests i desplegament (D).
Les tasques estan **en ordre**: fes-les de dalt a baix.

## 🎯 Fins dijous 10/12 — esborrany d'arquitectura

1. [x] **Clonar el repo**, `cp .env.example .env`, `make up` i comprovar que `/health` respon.
2. [x] **Acord inicial amb Naïm (30 min).** Tancar el format d'error, l'embolcall analític (`data`, `meta`, `quality`) i la paginació. → files del 2026-12-06 a `docs/context/decisions.md`.
3. [x] **`errors.py`**: format únic `{"error": {"code", "message", "details", "request_id"}}` i handlers per a `HTTPException`, errors de validació i excepcions no controlades.
4. [x] **`logging.py` + `middleware.py`**: logs JSON amb structlog, `X-Request-ID` a cada petició i a totes les seves línies de log, sense passwords ni tokens.
5. [x] **`pagination.py` + `envelope.py`** segons l'acord amb Naïm.
6. [x] **Model `users`** (`users/models.py`): document Pydantic + `INDEXES` amb `username` únic; registra el mòdul a `database._collect_indexes()`. Ja no hi ha Alembic: la BD és MongoDB (replica set de 3 nodes, vegeu les decisions del 2026-12-09). Els IDs són `ObjectId` (en text a l'API).
7. [x] **`auth/security.py`**: hash argon2, creació/validació de JWT d'accés i de refresc (amb `jti`).
8. [x] **Endpoints d'autenticació**: register (rol `user` per defecte; només un admin crea admins), login (mateix 401 per usuari o password erronis), refresh, logout (revoca el refresc).
9. [x] **`dependencies.py`**: `get_current_user` i `require_admin` — Naïm els necessita per a `/etl/*`.
10. [x] **Admin inicial** creat a l'arrencada des de `BOOTSTRAP_ADMIN_*`.
11. [x] Ajudar Naïm amb el diagrama d'arquitectura i la llista de funcionalitats.

## 🎯 Fins dimecres 16/12 — revisió amb el sistema funcionant

12. [x] **Endpoints d'usuaris**: GET/PUT/DELETE `/users/{id}` (propietari o admin), GET `/users` paginat amb filtre de rol, PUT `/users/{id}/role`. Soft delete.
13. [x] **CORS** restringit a `CORS_ORIGINS`.
14. [x] **Registre d'ús** (`request_log` des del middleware) i endpoints `/admin/usage` i `/admin/raw/{table}`.
15. [x] **Crear el frontend** (veure `frontend/README.md`): React + Vite + TanStack Query + Recharts. Client Axios amb interceptor que renova el token en rebre un 401.
16. [x] **Pantalles d'usuari**: registre, login, dashboard amb resums i **gràfics superposats** de les dues fonts.
   - [x] Registre, login, perfil i inici amb l'estat de l'API.
   - [x] Resums i gràfics amb Recharts: població i receptes superposades, correlació i ingredients, amb filtre per regió.
17. [x] **Dockerfile del frontend** (node build + nginx) i activar el servei a `docker-compose.yml`. Comprovar que `make up` aixeca tot des d'un clon net (inclòs el replica set de MongoDB).

## 🎯 Fins dilluns 21/12 — lliurament

18. [x] **Dashboard d'admin**: CRUD d'usuaris, dades crues, llançar ETLs i veure'n l'estat i l'historial, estadístiques d'ús i salut de cada font.
   - [x] CRUD d'usuaris.
   - [x] Fonts i ETL (`/admin/etl`), ús de l'API (`/admin/usage`) i dades crues (`/admin/raw`).
19. [x] **Mostrar dades degradades a la UI**: avís visible quan `quality.degraded` és cert i edat de les dades.
20. [x] **Tests** (entre tots dos, mínim 10): autenticació (register, login, 401 indistingible, refresh, logout) i permisos d'usuaris (403/404).
21. [x] **CI** (`.github/workflows/ci.yml` ja hi és): fer que passi en verd.
   - [x] S'executa a cada push i PR (abans només a mà) i passa en local amb les mateixes condicions (Mongo d'un node, sense Redis).
   - [x] Comprovar que surt en verd a la pestanya Actions de GitHub.
22. [x] **README** final: instal·lació, exemples de crides (curl), variables d'entorn.
23. [ ] **Informe — les teves seccions**: autenticació i flux de tokens, documentació de l'API, estratègia de logs amb exemples, captures de les interfícies, **informe d'ús d'IA** (eines, models, prompts, codi generat, què ha funcionat i què no), guia de desplegament.
   - [x] Autenticació i flux de tokens, documentació de l'API, logs, captures de les interfícies i guia de desplegament.
   - [ ] Informe d'ús d'IA: falten els prompts reals, un exemple de codi generat i l'avaluació (secció *Use of AI*).
24. [ ] **Diapositives** en PDF.
25. [ ] Apuntar les **hores dedicades** per mòdul.

## 🎤 22–23/12 — presentació

26. [ ] Assajar la demo: registre/login, insights de l'usuari, dashboard d'admin llançant un ETL.
