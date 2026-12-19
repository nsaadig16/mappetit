# APIs externes: límits, condicions d'ús i freqüència d'ingesta

Notes de la tasca 3 (exploració manual amb Postman). Font per a la secció *APIs integrades*
de l'informe. Col·lecció i entorn de Postman en aquesta mateixa carpeta.

Consultat el 2026-12-07.

## Resum

| | TheMealDB | REST Countries |
|---|---|---|
| Domini | Receptes (plats, categories, ingredients, àrea d'origen) | Països (codis, població, superfície, fronteres, gentilicis) |
| Versió | v1 | v5 (la v3.1 està deprecada i ja no retorna dades) |
| URL base | `https://www.themealdb.com/api/json/v1/1` | `https://api.restcountries.com` |
| Autenticació | Clau de prova `1` dins la ruta, sense compte | Clau personal (compte gratuït) a `Authorization: Bearer` |
| Límit de peticions | No publicat; autolimitat a 1 petició/s | 20 peticions / 10 s (Cloudflare) i 1.000 peticions/mes al pla gratuït |
| Emmagatzematge | Permès copiar i modificar el que retorna l'API | Cache màxim 3 dies; prohibit descarregar el dataset per ús offline i reexposar-lo |
| Peticions per execució de l'ETL | 26 (`search.php?f=a` … `z`) | 3 (`limit=100`, `offset` 0/100/200) |
| Freqüència | Cada 12 h (`ETL_MEALDB_CRON`) | Diària a les 03:00 (`ETL_COUNTRIES_CRON`) |

## TheMealDB

**Accés.** La clau `1` és la clau de desenvolupament gratuïta, pensada per a proves i projectes
personals. Les condicions d'ús permeten fer servir el pla gratuït en projectes de
desenvolupament; només cal ser subscriptor per publicar una app en una botiga d'aplicacions.
Un projecte acadèmic hi encaixa.

**Límit de peticions.** Les condicions demanen respectar el límit de peticions, però no en
publiquen cap xifra, i la documentació tampoc. Com que la clau `1` és compartida per tots els
usuaris gratuïts, ens autolimitem a **1 petició per segon** (`MEALDB_MIN_INTERVAL_SECONDS=1.0`).

**Emmagatzematge.** Les condicions permeten copiar i modificar qualsevol contingut retornat per
l'API sempre que s'accedeixi pels endpoints oficials (no fent scraping del web). Desar les
receptes a la nostra BD és, doncs, compatible amb les condicions. Cal citar TheMealDB com a font
i no alterar els avisos de copyright de les imatges (`strMealThumb`).

**Endpoints utilitzats** (tots del pla gratuït):

| Endpoint | Ús |
|---|---|
| `search.php?f={lletra}` | ETL: totes les receptes que comencen per cada lletra (a–z) |
| `list.php?a=list` | Llista d'àrees (`strArea`) amb el país (`strCountry`): base del mapeig àrea → país |
| `list.php?c=list` | Llista de categories (inclou `Seafood`) |
| `lookup.php?i={id}` | Una recepta concreta (proves) |

**Particularitats de la resposta** (rellevants per a l'ETL):
- Un resultat buit **no és un 404**: retorna `200` amb `{"meals": null}`
  (p. ex. `lookup.php?i=999999`).
- Els ingredients arriben en 20 parells de columnes `strIngredient1..20` / `strMeasure1..20`;
  les posicions no utilitzades venen com a cadena buida o `null`.
- `idMeal` arriba com a text.
- Algunes receptes (190 de 790 el 2026-12-16) tenen `strArea` a `null` però sí `strCountry`
  (p. ex. `Brazil`): l'ETL el fa servir com a àrea.
- `list.php?a=list` retorna 195 àrees amb `strArea` i `strCountry`. Hi ha gentilicis repetits
  per a països diferents ("Dominican": Dominica i República Dominicana; "Congolese": les dues
  Repúbliques del Congo; "Channel Islander": Guernsey i Jersey), de manera que **una àrea pot
  correspondre a més d'un país**.

**Freqüència: cada 12 h.** Una execució són 26 peticions (~26 s a 1 petició/s), unes 1.560 al
mes. El catàleg canvia poc, però 12 h permet detectar receptes noves el mateix dia
(`first_seen_at`) amb una càrrega mínima sobre una clau compartida.

## REST Countries

**Versió.** La v3.1 (`restcountries.com/v3.1`) està deprecada: ara redirigeix a un JSON d'error
amb el codi `countries.version_deprecated` i sense dades. Les versions v1–v4 estan deprecades;
la v5 és l'única mantinguda. Fem servir la v5.

**Accés.** Cal un compte gratuït i una clau personal, enviada com a `Authorization: Bearer`
(o `?api-key=` com a alternativa). Cada membre de l'equip té la seva clau; al backend es llegeix
de `COUNTRIES_API_KEY` (mai al repositori).

**Límits:**
- **Quota mensual** del pla gratuït: 1.000 peticions, compartida entre totes les APIs de REST
  Countries. Passada la quota i un període de gràcia, retorna `403` fins al reinici mensual.
- **Límit de ritme:** més de 20 peticions cada 10 s retorna `429`. El genera Cloudflare
  i **no porta el format JSON d'error** de l'API.
- **`limit` per petició:** d'1 a 100 al pla gratuït (per defecte 25). Un valor per sota retorna
  `400` i un per sobre de 100 retorna `403`.

**Emmagatzematge.** Segons les condicions del servei:
- Es permet guardar respostes en cache **un màxim de tres dies**.
- No es permet descarregar el dataset complet una vegada i fer-lo servir offline.
- No es permet reexposar les dades com a API, descàrrega o feed propis.

Com ho complim:
- L'ETL diari fa que les dades guardades no tinguin mai més de 24 h en funcionament normal.
- La regla de `degraded` (dades > 2 × interval del cron = 48 h) avisa abans d'arribar als 3 dies.
- La plataforma exposa **analítica derivada** (cobertura, similitud, correlacions), no les dades
  de països tal qual. Les dades crues només són visibles per a l'admin (`/admin/raw`).

> ✅ **Confirmat amb el professor el 2026-12-16** (revisió de seguiment): aquest ús de REST Countries
> (cache de com a màxim 3 dies i només analítica derivada) és acceptable.

**Endpoints utilitzats:**

| Endpoint | Ús |
|---|---|
| `GET /countries/v5?limit=100&offset={0,100,200}&response_fields=...` | ETL: tots els països en 3 pàgines |
| `GET /countries/v5/code?q={codi}` | Un país pel codi (proves i mapeig) |
| `GET /countries/v5/landlocked/true` | Filtre per propietat (comprovació de `landlocked`) |

Camps demanats a l'ETL (`response_fields`): `codes.alpha_3`, `names.common`, `names.official`,
`region`, `subregion`, `population`, `area.kilometers`, `landlocked`, `borders`, `demonyms`,
`capitals`. La v5 ja no limita a 10 els camps de les peticions àmplies, de manera que n'hi ha
prou amb una sola crida per pàgina (abans calien dues crides a `/all` i fusionar per `cca3`).

**Particularitats de la resposta:**
- El codi alpha-3 és a `codes.alpha_3` (abans `cca3`); la superfície, a `area.kilometers`.
- `borders` és una llista de codis alpha-3 dels països veïns.
- `demonyms` és un mapa de codi d'idioma ISO 639-3 → `{m, f}`; el gentilici en anglès és
  `demonyms.eng.m`.
- `capitals` és una llista d'objectes (`capitals[].name`), no un text.
- Un filtre sense resultats retorna una **llista buida**, no un 404.

**Codis d'error i reintents** (per a `http_client.py`):

| Status | Significat | Es reintenta? |
|---|---|---|
| 400 | Paràmetres incorrectes o `limit` fora de rang | No |
| 401 | Clau absent, invàlida, caducada o revocada | No |
| 403 | Quota esgotada, `limit` per sobre del pla, compte desactivat | No |
| 404 | Ruta inexistent | No |
| 429 | Límit de 20 peticions / 10 s (Cloudflare, cos no JSON) | Sí, amb backoff |
| 5xx / timeout | Error transitori | Sí, amb backoff |

**Freqüència: diària a les 03:00.** Una execució són 3 peticions; unes 90 al mes (~9 % de la
quota), que deixen marge per a execucions manuals des del panell d'admin i per a proves. Les
dades de països canvien molt poc, i una freqüència diària manté les dades dins de la finestra
de cache de 3 dies que permeten les condicions.

## Impacte al projecte

- `config.py` i `.env.example`: `COUNTRIES_BASE_URL=https://api.restcountries.com` i nova
  variable obligatòria `COUNTRIES_API_KEY`.
- Tasca 8 (ETL de REST Countries): una sola crida paginada en lloc de dues crides a `/all`.
- Model `countries`: el codi ve de `codes.alpha_3`, la superfície de `area.kilometers`,
  el gentilici de `demonyms.eng.m` i la capital de `capitals[0].name`.
- Model `area_country_map`: com que una àrea pot correspondre a més d'un país, la clau
  primària no pot ser només `area`. A més, `strCountry` pot simplificar el mapeig de la
  tasca 10.
- `http_client.py`: no reintentar 400/401/403/404; reintentar 429 sense intentar llegir-ne
  el cos com a JSON.
- ETL de TheMealDB: tractar `{"meals": null}` com a resultat buit, no com a error.

## Fonts

- TheMealDB, documentació de l'API: https://themealdb.com/documentation
- TheMealDB, condicions d'ús: https://www.themealdb.com/terms_of_use.php
- REST Countries, documentació: https://restcountries.com/docs
- REST Countries, versions de l'API: https://restcountries.com/docs/countries/api-versions
- REST Countries, especificació OpenAPI: https://restcountries.com/rest-countries/static/helpers/openapi.json