"""Démarre / arrête le système sous test dans un sous-processus uvicorn."""

import os
import subprocess
import sys
import time
from contextlib import contextmanager

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@contextmanager
def running_server(version: str, scenario: str, port: int = 8099):
    env = dict(os.environ, APP_VERSION=version, SCENARIO=scenario, PYTHONPATH=ROOT)
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "sut.app:app", "--port", str(port), "--log-level", "warning"],
        cwd=ROOT, env=env)
    base = f"http://127.0.0.1:{port}"
    try:
        for _ in range(120):
            if proc.poll() is not None:
                raise RuntimeError(f"le serveur s'est arrêté (code {proc.returncode})")
            try:
                health = requests.get(base + "/health", timeout=1).json()
                break
            except requests.RequestException:
                time.sleep(0.5)
        else:
            raise RuntimeError("le serveur n'a pas démarré en 60 s")
        if health["version"] != version:
            raise RuntimeError(f"un autre serveur écoute déjà sur le port {port}: {health}")
        yield base, health
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
