"""ST-11 load test: 20 concurrent buyers search and open listings for 5 minutes.

    locust -f tests_stt/perf/locustfile.py --headless -u 20 -r 4 -t 5m --host http://127.0.0.1:8100 --csv <out>

Uses the buyer accounts created by seed_perf.py (perfbuyer1..20@example.com, password in PERF_PASSWORD).
"""
import itertools
import os
import random

from locust import HttpUser, between, task

PASSWORD = os.environ.get("PERF_PASSWORD", "Perf-Test-Passw0rd")
_numbers = itertools.count(1)
MINERALS = ["Cassiterite", "Coltan", "Wolframite", "Beryl"]


class Buyer(HttpUser):
    wait_time = between(1, 3)

    def on_start(self):
        n = (next(_numbers) - 1) % 20 + 1
        r = self.client.post("/api/auth/login", json={"email": f"perfbuyer{n}@example.com", "password": PASSWORD}, name="POST /api/auth/login")
        self.client.headers["Authorization"] = "Bearer " + r.json()["access_token"]
        self.listing_ids = []

    @task(3)
    def search(self):
        params = {"mineral_type": random.choice(MINERALS), "min_grade": random.choice([0, 30, 50, 70])}
        r = self.client.get("/api/listings", params=params, name="GET /api/listings (search)")
        if r.ok and r.json():
            self.listing_ids = [x["id"] for x in r.json()[:20]]

    @task(1)
    def open_listing(self):
        if self.listing_ids:
            self.client.get(f"/api/listings/{random.choice(self.listing_ids)}", name="GET /api/listings/{id}")
