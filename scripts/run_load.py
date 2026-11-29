"""Exécute la campagne de tests de charge : pour chaque scénario, v1 puis v2.

Usage :
    python scripts/run_load.py                          # tous les scénarios, 30 s par version
    python scripts/run_load.py --scenarios mixed --duration 20s --users 20

Résultat : results/<scénario>/{v1,v2}.jtl.csv + meta.json
"""

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sut.scenarios import SCENARIOS  # noqa: E402
from sut.server import running_server  # noqa: E402


def run_locust(base: str, jtl: Path, users: int, spawn_rate: int, duration: str) -> None:
    env = dict(os.environ, JTL_OUT=str(jtl))
    cmd = [sys.executable, "-m", "locust", "-f", str(ROOT / "load" / "locustfile.py"), "--headless",
           "-u", str(users), "-r", str(spawn_rate), "-t", duration, "--host", base,
           "--only-summary", "--loglevel", "WARNING"]
    jtl.unlink(missing_ok=True)  # ne jamais réutiliser silencieusement un ancien résultat
    proc = subprocess.run(cmd, cwd=ROOT, env=env, check=False, stdout=subprocess.DEVNULL)
    if proc.returncode not in (0, 1):  # Locust renvoie 1 quand des requêtes ont échoué : c'est attendu
        raise RuntimeError(f"Locust a échoué (code {proc.returncode}). Lancez le script avec "
                           r"le Python du projet : .\.venv\Scripts\python")
    if not jtl.exists() or jtl.stat().st_size < 100:
        raise RuntimeError(f"Locust n'a produit aucun résultat dans {jtl}. Vérifiez que vous utilisez "
                           r"le Python du projet : .\.venv\Scripts\python scripts\run_load.py")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--scenarios", nargs="*", default=list(SCENARIOS))
    p.add_argument("--users", type=int, default=20)
    p.add_argument("--spawn-rate", type=int, default=10)
    p.add_argument("--duration", default="30s")
    p.add_argument("--out", default=str(ROOT / "results"))
    args = p.parse_args()

    for scenario in args.scenarios:
        out = Path(args.out) / scenario
        out.mkdir(parents=True, exist_ok=True)
        for version in ("v1", "v2"):
            print(f"[{scenario}] {version}: {args.users} utilisateurs pendant {args.duration}…", flush=True)
            t0 = time.time()
            with running_server(version, scenario) as (base, _):
                run_locust(base, out / f"{version}.jtl.csv", args.users, args.spawn_rate, args.duration)
            print(f"[{scenario}] {version}: terminé en {time.time() - t0:.0f} s", flush=True)
        meta = {
            "scenario": scenario,
            "description": SCENARIOS[scenario]["description"],
            "users": args.users,
            "duration": args.duration,
            "executed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        (out / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
