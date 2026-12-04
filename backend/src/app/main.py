"""Punt d'entrada: crea l'app, registra middleware, routers, gestors d'errors i el scheduler."""
from fastapi import FastAPI

app = FastAPI(title="mappetit API", version="0.1.0")


@app.get("/health")
async def health() -> dict:
    # TODO (Naïm): estat de la BD i de cada font externa (últim èxit, últim error)
    return {"status": "ok"}
