"""Prova de càrrega de Mappetit amb Locust (mai contra les APIs públiques, només contra la nostra plataforma)."""
import os

import requests
from locust import HttpUser, between, events, task

# Usuari de proves compartit per tots els usuaris virtuals; es crea si no existeix.
USERNAME = os.getenv("LOADTEST_USERNAME", "loadtest")
PASSWORD = os.getenv("LOADTEST_PASSWORD", "loadtest-password")

_token: str | None = None


@events.test_start.add_listener
def login_once(environment, **_kwargs):
    """Registra l'usuari de proves i hi fa login una sola vegada, abans de la càrrega.

    El hash argon2 és lent a propòsit: si cada usuari virtual fes login, l'arrencada
    saturaria el backend i contaminaria les mesures.
    """
    global _token
    creds = {"username": USERNAME, "password": PASSWORD}
    reg = requests.post(f"{environment.host}/auth/register", json=creds, timeout=30)
    if reg.status_code not in (201, 409):
        raise RuntimeError(f"register failed: {reg.status_code} {reg.text}")
    resp = requests.post(f"{environment.host}/auth/login", json=creds, timeout=30)
    resp.raise_for_status()
    _token = resp.json()["access_token"]


class ApiUser(HttpUser):
    """Usuari autenticat que consulta l'analítica i l'estat de la plataforma."""

    wait_time = between(0.5, 1.5)

    def on_start(self):
        """Fa servir el token compartit obtingut a `login_once`."""
        self.headers = {"Authorization": f"Bearer {_token}"}

    @task(3)
    def similarity(self):
        """Endpoint analític més costós: matriu de Jaccard entre totes les cuines."""
        self.client.get("/analytics/similarity", headers=self.headers, name="/analytics/similarity")

    @task(1)
    def health(self):
        """Endpoint lleuger de referència (BD + estat de les fonts)."""
        self.client.get("/health", name="/health")
