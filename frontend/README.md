# Frontend

React + TypeScript amb Vite, React Router, TanStack Query i Axios.

- **Amb Docker:** `make up` i obrir http://localhost:8080
- **En desenvolupament:** amb el backend en marxa, `npm install` i `npm run dev` → http://localhost:5173
- **Tests** (renovació del token i passos de les receptes): `npm test` (Node 22.18 o superior)

El navegador sempre crida `/api/...`; nginx (o Vite en desenvolupament) ho reenvia al backend.

| Fitxer | Què fa |
|---|---|
| `src/api.ts` | Crides a l'API, sessió (tokens) i renovació automàtica del token |
| `src/auth.ts` | Login, logout i usuari actual |
| `src/App.tsx` | Rutes, menú i protecció de pàgines |
| `src/navigation.ts` | Apartats del menú |
| `src/queries.ts` | Consultes a l'API i filtres desats a la URL |
| `src/components.tsx` | Peces comunes: formularis, filtres, targetes de recepta, avisos de qualitat |
| `src/icons.tsx` | Icones del menú i logotip |
| `src/style.css` | Tots els estils; els colors, les ombres i els radis són variables a `:root` |
| `src/charts.tsx` | Gràfics i taules |
| `src/WorldMap.tsx` | Mapamundi: zoom, arrossegar i triar país |
| `src/world.json` | Formes dels països, generades amb `scripts/build-map.mjs` (les instruccions són al fitxer) |
| `src/steps.ts` | Separa les instruccions d'una recepta en passos |
| `src/pages/` | Una pantalla per fitxer; `insights/` són les anàlisis i `admin/` les de l'administrador |
