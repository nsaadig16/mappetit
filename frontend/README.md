# Frontend

React + TypeScript amb Vite, React Router, TanStack Query i Axios.

- **Amb Docker:** `make up` i obrir http://localhost:8080
- **En desenvolupament:** amb el backend en marxa, `npm install` i `npm run dev` → http://localhost:5173
- **Tests** (renovació del token): `npm test` (Node 22.18 o superior)

El navegador sempre crida `/api/...`; nginx (o Vite en desenvolupament) ho reenvia al backend.

| Fitxer | Què fa |
|---|---|
| `src/api.ts` | Crides a l'API, sessió (tokens) i renovació automàtica del token |
| `src/auth.ts` | Login, logout i usuari actual |
| `src/App.tsx` | Rutes, menú i protecció de pàgines |
| `src/components.tsx` | Camps de formulari i missatge d'error |
| `src/pages/` | Una pantalla per fitxer |
