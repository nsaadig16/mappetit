# Frontend

Encara buit. Crea'l amb:

```bash
npm create vite@latest . -- --template react-ts
npm i react-router-dom @tanstack/react-query axios recharts
```

Després afegeix un `Dockerfile` (build amb node + nginx) i descomenta el servei `frontend`
a `docker-compose.yml`.
