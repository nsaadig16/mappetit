"""Mappetit load test with Locust (never against the public APIs, only against our platform)."""
import os

import requests
from locust import HttpUser, between, events, task

# Test user shared by all the virtual users; it is created if it does not exist.
USERNAME = os.getenv("LOADTEST_USERNAME", "loadtest")
PASSWORD = os.getenv("LOADTEST_PASSWORD", "loadtest-password")

_token: str | None = None


@events.test_start.add_listener
def login_once(environment, **_kwargs):
    """Registers the test user and logs in only once, before the load.

    The argon2 hash is slow on purpose: if each virtual user logged in, the startup
    would saturate the backend and contaminate the measurements.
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
    """Authenticated user that queries the analytics and the state of the platform."""

    wait_time = between(0.5, 1.5)

    def on_start(self):
        """Uses the shared token obtained in `login_once`."""
        self.headers = {"Authorization": f"Bearer {_token}"}

    @task(3)
    def similarity(self):
        """Most expensive analytics endpoint: Jaccard matrix between all the cuisines."""
        self.client.get("/analytics/similarity", headers=self.headers, name="/analytics/similarity")

    @task(1)
    def health(self):
        """Lightweight reference endpoint (DB + state of the sources)."""
        self.client.get("/health", name="/health")
