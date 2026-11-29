"""Système sous test : une petite API e-commerce (FastAPI + SQLite).

La version et le scénario sont choisis par variables d'environnement :

    APP_VERSION = v1 | v2
    SCENARIO    = baseline | slow-endpoint | n-plus-one | errors | improvement | mixed

La v1 est la référence. La v2 active les comportements décrits dans
``sut/scenarios.py``. Chaque requête SQL ajoute une petite latence simulée
(``DB_LATENCY_MS``) pour imiter un aller-retour vers une vraie base de données :
c'est ce qui rend le problème N+1 visible.
"""

import os
import random
import sqlite3
import tempfile
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from sut.scenarios import active_flags

VERSION = os.environ.get("APP_VERSION", "v1")
SCENARIO = os.environ.get("SCENARIO", "baseline")
FLAGS = active_flags(VERSION, SCENARIO)
DB_LATENCY = float(os.environ.get("DB_LATENCY_MS", "2")) / 1000
BASE_ERROR_RATE = 0.005  # erreurs de paiement « normales », présentes dans les deux versions
DB_PATH = Path(tempfile.gettempdir()) / f"perf_sut_{os.getpid()}.db"

N_PRODUCTS = 20_000
N_RATINGS = 60_000
N_ORDERS = 400

@asynccontextmanager
async def lifespan(_app):
    seed()
    yield


app = FastAPI(title="Demo shop", version=VERSION, lifespan=lifespan)
_rng = random.Random()
_rng_lock = threading.Lock()
_search_index: dict[str, list[int]] = {}

WORDS = ["solar", "panel", "cable", "inverter", "battery", "lamp", "pump", "kit",
         "mount", "fuse", "meter", "charger", "sensor", "relay", "switch", "box"]


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def query(conn, sql, params=()):
    """Exécute une requête en ajoutant la latence réseau simulée d'une vraie base."""
    time.sleep(DB_LATENCY)
    return conn.execute(sql, params).fetchall()


def seed() -> None:
    rnd = random.Random(42)  # données identiques pour v1 et v2
    if DB_PATH.exists():
        DB_PATH.unlink()
    conn = connect()
    conn.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE products(id INTEGER PRIMARY KEY, name TEXT, price REAL, avg_rating REAL);
        CREATE TABLE ratings(id INTEGER PRIMARY KEY, product_id INTEGER, stars INTEGER);
        CREATE TABLE orders(id INTEGER PRIMARY KEY, customer TEXT, total REAL);
        CREATE TABLE order_items(id INTEGER PRIMARY KEY, order_id INTEGER, product_id INTEGER, qty INTEGER);
        CREATE INDEX idx_items_order ON order_items(order_id);
    """)
    products = [(i, f"{rnd.choice(WORDS)} {rnd.choice(WORDS)} {i}", round(rnd.uniform(5, 900), 2), 0.0)
                for i in range(1, N_PRODUCTS + 1)]
    conn.executemany("INSERT INTO products VALUES (?,?,?,?)", products)
    ratings = [(i, rnd.randint(1, N_PRODUCTS), rnd.randint(1, 5)) for i in range(1, N_RATINGS + 1)]
    conn.executemany("INSERT INTO ratings VALUES (?,?,?)", ratings)
    avgs = conn.execute("SELECT product_id, AVG(stars) FROM ratings GROUP BY product_id").fetchall()
    conn.executemany("UPDATE products SET avg_rating = ? WHERE id = ?", [(a, pid) for pid, a in avgs])
    item_id = 1
    for oid in range(1, N_ORDERS + 1):
        conn.execute("INSERT INTO orders VALUES (?,?,?)", (oid, f"client{rnd.randint(1, 80)}", 0))
        for _ in range(rnd.randint(2, 6)):
            conn.execute("INSERT INTO order_items VALUES (?,?,?,?)",
                         (item_id, oid, rnd.randint(1, N_PRODUCTS), rnd.randint(1, 4)))
            item_id += 1
    conn.commit()
    if "search_index" in FLAGS:
        for row in conn.execute("SELECT id, name FROM products"):
            for word in set(row["name"].split()):
                _search_index.setdefault(word, []).append(row["id"])
    conn.close()



@app.get("/health")
def health():
    return {"status": "ok", "version": VERSION, "scenario": SCENARIO, "flags": sorted(FLAGS)}


@app.get("/products")
def list_products(page: int = 1):
    conn = connect()
    rows = query(conn, "SELECT id, name, price FROM products ORDER BY id LIMIT 50 OFFSET ?", ((page - 1) * 50,))
    conn.close()
    return [dict(r) for r in rows]


@app.get("/products/{product_id}")
def get_product(product_id: int):
    conn = connect()
    rows = query(conn, "SELECT * FROM products WHERE id = ?", (product_id,))
    if not rows:
        conn.close()
        raise HTTPException(404, "product not found")
    product = dict(rows[0])
    if "slow_product" in FLAGS:
        # Régression : la note est recalculée à chaque appel (scan de la table ratings,
        # pas d'index sur product_id) et un service de recommandation est appelé en série.
        avg = query(conn, "SELECT AVG(stars) AS a FROM ratings WHERE product_id = ?", (product_id,))
        product["avg_rating"] = avg[0]["a"] or 0
        time.sleep(0.05)  # appel synchrone au service de recommandation
    conn.close()
    return product


@app.get("/search")
def search(q: str):
    conn = connect()
    if "search_index" in FLAGS:
        ids = _search_index.get(q.lower(), [])[:20]
        marks = ",".join("?" * len(ids)) or "NULL"
        rows = query(conn, f"SELECT id, name, price FROM products WHERE id IN ({marks})", ids)
    else:
        # v1 : LIKE '%q%' sur toute la table (pas d'index utilisable)
        rows = query(conn, "SELECT id, name, price FROM products WHERE name LIKE ? LIMIT 20", (f"%{q}%",))
        # le LIKE s'arrête dès 20 résultats ; on force un parcours complet comme un ORDER BY réel
        query(conn, "SELECT COUNT(*) FROM products WHERE name LIKE ?", (f"%{q}%",))
    conn.close()
    return [dict(r) for r in rows]


@app.get("/orders")
def list_orders(customer: str | None = None):
    conn = connect()
    if "n_plus_one" in FLAGS:
        orders = [dict(r) for r in query(conn, "SELECT * FROM orders ORDER BY id DESC LIMIT 30")]
        for o in orders:  # Régression N+1 : une requête par commande
            o["items"] = [dict(r) for r in query(
                conn, "SELECT product_id, qty FROM order_items WHERE order_id = ?", (o["id"],))]
    else:
        rows = query(conn, """
            SELECT o.id, o.customer, o.total, i.product_id, i.qty
            FROM (SELECT * FROM orders ORDER BY id DESC LIMIT 30) o
            JOIN order_items i ON i.order_id = o.id ORDER BY o.id DESC""")
        by_id: dict[int, dict] = {}
        for r in rows:
            o = by_id.setdefault(r["id"], {"id": r["id"], "customer": r["customer"], "total": r["total"], "items": []})
            o["items"].append({"product_id": r["product_id"], "qty": r["qty"]})
        orders = list(by_id.values())
    conn.close()
    return orders


class CheckoutItem(BaseModel):
    product_id: int
    qty: int


class Checkout(BaseModel):
    customer: str
    items: list[CheckoutItem]


@app.post("/checkout")
def checkout(body: Checkout):
    with _rng_lock:
        draw = _rng.random()
    error_rate = BASE_ERROR_RATE + (0.08 if "checkout_errors" in FLAGS else 0)
    if draw < error_rate:
        time.sleep(0.03)
        raise HTTPException(500, "payment service timeout")
    conn = connect()
    ids = [it.product_id for it in body.items]
    marks = ",".join("?" * len(ids))
    prices = {r["id"]: r["price"] for r in query(conn, f"SELECT id, price FROM products WHERE id IN ({marks})", ids)}
    total = sum(prices.get(it.product_id, 0) * it.qty for it in body.items)
    time.sleep(DB_LATENCY)
    conn.execute("INSERT INTO orders(customer, total) VALUES (?, ?)", (body.customer, total))
    conn.commit()
    conn.close()
    return {"status": "paid", "total": round(total, 2)}
