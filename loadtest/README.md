# Resultats de la prova de càrrega (N2)

Fitxers CSV generats per Locust amb `make loadtest u=<usuaris> tag=<before|after>`.
Per a cada execució: `*_stats.csv` (resum per endpoint), `*_stats_history.csv` (evolució
segon a segon), `*_failures.csv` i `*_exceptions.csv` (errors).

## Mètode

- Eina: Locust 2.48, sense interfície (`--headless`), 60 s per execució.
- Dos nivells de càrrega: 10 i 50 usuaris virtuals, tots arrencats de cop.
- Cada usuari espera entre 0,5 i 1,5 s entre peticions; tasques: `/analytics/similarity`
  (pes 3, sense paràmetres: matriu de totes les cuines) i `/health` (pes 1).
- Un sol login abans de començar i token compartit (vegeu `loadtest/locustfile.py`).
- Només contra la nostra plataforma (`http://localhost:8000`), mai contra les APIs públiques.

## Entorn

| | |
|---|---|
| Màquina | Lenovo Ideapad 1 AMN157 |
| CPU | AMD Ryzen 5 7520U with Radeon Graphics; 8 cores |
| RAM | 13 Gi |
| Sistema operatiu | Fedora Linux KDE Plasma Desktop Edition (Linux 7.3.4-100.fc43.x86_64)|
| Docker | 29.10.1, build c48360f |
| Desplegament | `make up`: backend (1 procés uvicorn), MongoDB replica set de 3 nodes, Redis, tot al mateix portàtil que Locust |
| Dades | 790 receptes, 250 països |
| Commit "abans" | 85fa610 |
| Commit "després" | d5fd5f6 |

Locust i la plataforma comparteixen màquina: les xifres absolutes depenen d'aquest portàtil;
el que és comparable és l'abans i el després, mesurats a la mateixa màquina i amb les mateixes dades.

## Resultats

| Execució | Endpoint | Peticions/s | Mediana (ms) | p95 (ms) | Errors |
|---|---|---|---|---|---|
| abans, 10 usuaris | `/analytics/similarity` | 6,8 | 79 | 180 | 0 % |
| abans, 10 usuaris | `/health` | 2,4 | 17 | 87 | 0 % |
| abans, 50 usuaris | `/analytics/similarity` | 28,3 | 280 | 740 | 0 % |
| abans, 50 usuaris | `/health` | 9,8 | 180 | 500 | 0,17 % (1 × 503) |
| després, 10 usuaris | `/analytics/similarity` | <!-- --> | <!-- --> | <!-- --> | <!-- --> |
| després, 10 usuaris | `/health` | <!-- --> | <!-- --> | <!-- --> | <!-- --> |
| després, 50 usuaris | `/analytics/similarity` | <!-- --> | 31 | 91 | 0 % |
| després, 50 usuaris | `/health` | <!-- --> | 24 | 80 | 0 % |

La millora aplicada (cache Redis de `/analytics/similarity`) i el diagnòstic del coll d'ampolla
estan a `docs/context/decisions.md` (files del 2026-12-19).