"""Profil de charge Locust pour le système sous test.

En plus des CSV agrégés de Locust, chaque requête est écrite dans un fichier
au format JTL CSV de JMeter (une ligne par requête). Cela permet :
  * de calculer nous-mêmes les percentiles exacts avec pandas ;
  * de faire des tests statistiques sur les échantillons bruts ;
  * de réutiliser l'analyseur avec de vrais fichiers JTL produits par JMeter.

Le chemin du fichier est donné par la variable d'environnement JTL_OUT.
"""

import csv
import os
import random
import time

from locust import HttpUser, between, events, task

WORDS = ["solar", "panel", "cable", "inverter", "battery", "lamp", "pump", "kit"]
JTL_FIELDS = ["timeStamp", "elapsed", "label", "responseCode", "success", "bytes", "allThreads"]

_jtl_file = None
_jtl_writer = None
_env = None


@events.test_start.add_listener
def _open_jtl(environment, **_):
    global _jtl_file, _jtl_writer, _env
    _env = environment
    path = os.environ.get("JTL_OUT")
    if path:
        _jtl_file = open(path, "w", newline="", encoding="utf-8")
        _jtl_writer = csv.writer(_jtl_file)
        _jtl_writer.writerow(JTL_FIELDS)


@events.request.add_listener
def _write_sample(request_type, name, response_time, response_length, response, exception, context,
                  start_time=None, **_):
    if _jtl_writer is None:
        return
    code = getattr(response, "status_code", 0) if response is not None else 0
    ts = int((start_time or time.time()) * 1000)
    users = _env.runner.user_count if _env and _env.runner else ""
    _jtl_writer.writerow([ts, round(response_time, 2), f"{request_type} {name}", code,
                          "true" if exception is None else "false", response_length or 0, users])


@events.test_stop.add_listener
def _close_jtl(**_):
    if _jtl_file:
        _jtl_file.close()


class Shopper(HttpUser):
    wait_time = between(0.2, 0.6)

    @task(4)
    def browse(self):
        self.client.get(f"/products?page={random.randint(1, 50)}", name="/products")

    @task(4)
    def product(self):
        self.client.get(f"/products/{random.randint(1, 20_000)}", name="/products/{id}")

    @task(2)
    def search(self):
        self.client.get(f"/search?q={random.choice(WORDS)}", name="/search")

    @task(2)
    def orders(self):
        self.client.get("/orders", name="/orders")

    @task(3)
    def checkout(self):
        items = [{"product_id": random.randint(1, 20_000), "qty": random.randint(1, 3)}
                 for _ in range(random.randint(1, 4))]
        self.client.post("/checkout", json={"customer": f"client{random.randint(1, 80)}", "items": items},
                         name="/checkout")
