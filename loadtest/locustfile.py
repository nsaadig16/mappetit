"""Loadtests (never against the APIs, just against our own platform)"""
from locust import HttpUser, between, task


class ApiUser(HttpUser):
    wait_time = between(0.5, 1.5)

    def on_start(self):
        # TODO: login amb un usuari de proves i guardar el token
        self.headers = {}

    @task(3)
    def similarity(self):
        self.client.get("/analytics/similarity?countries=ESP,ITA,FRA,MEX,JPN",
                        headers=self.headers, name="/analytics/similarity")

    @task(1)
    def health(self):
        self.client.get("/health", name="/health")
