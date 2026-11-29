"""Analyse des résultats par un LLM local (Ollama), avec sortie JSON contrainte.

Principes :
  * le LLM reçoit des chiffres déjà calculés par pandas (il ne calcule rien) ;
  * la réponse est forcée dans un schéma JSON (paramètre ``format`` d'Ollama) ;
  * chaque appel est ajouté au journal de prompts ``logs/prompt_journal.jsonl``.
"""

from __future__ import annotations

import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
PROMPTS = ROOT / "prompts"
JOURNAL = ROOT / "logs" / "prompt_journal.jsonl"
OLLAMA_URL = "http://127.0.0.1:11434/api/chat"
DEFAULT_MODEL = "llama3.1:8b"

STATUS = ["regression", "improvement", "stable"]

RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "overall_verdict": {"type": "string", "enum": ["regression", "no_regression"]},
        "endpoints": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "endpoint": {"type": "string"},
                    "status": {"type": "string", "enum": STATUS},
                    "metric": {"type": "string", "enum": ["latency", "errors", "both", "none"]},
                    "severity": {"type": "string", "enum": ["none", "low", "medium", "high"]},
                    "v1_p95_ms": {"type": "number"},
                    "v2_p95_ms": {"type": "number"},
                    "v1_error_rate_pct": {"type": "number"},
                    "v2_error_rate_pct": {"type": "number"},
                    "justification": {"type": "string"},
                },
                "required": ["endpoint", "status", "metric", "severity", "v1_p95_ms", "v2_p95_ms",
                             "v1_error_rate_pct", "v2_error_rate_pct", "justification"],
            },
        },
        "bottlenecks": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "endpoint": {"type": "string"},
                    "evidence": {"type": "string"},
                    "probable_cause": {"type": "string"},
                },
                "required": ["endpoint", "evidence", "probable_cause"],
            },
        },
        "summary": {"type": "string"},
    },
    "required": ["overall_verdict", "endpoints", "bottlenecks", "summary"],
}

# Colonnes envoyées au LLM selon la version du prompt.
NAIVE_COLUMNS = ["v1_p50_ms", "v2_p50_ms", "v1_p95_ms", "v2_p95_ms", "v1_p99_ms", "v2_p99_ms",
                 "v1_error_rate_pct", "v2_error_rate_pct", "v1_throughput_rps", "v2_throughput_rps",
                 "v1_requests", "v2_requests"]
GUIDED_COLUMNS = NAIVE_COLUMNS + ["p95_delta_pct", "error_rate_delta_pts", "mannwhitney_p",
                                  "cliffs_delta", "fisher_errors_p"]


def _clean(value):
    if isinstance(value, float):
        if math.isnan(value):
            return None
        if abs(value) < 1e-4 and value != 0:
            return float(f"{value:.2e}")
        return round(value, 3)
    return value


def build_payload(cmp: pd.DataFrame, summary_v1: dict, summary_v2: dict, prompt_version: str) -> dict:
    cols = GUIDED_COLUMNS if prompt_version == "guided" else NAIVE_COLUMNS
    endpoints = []
    for ep, row in cmp.iterrows():
        item = {"endpoint": ep}
        item.update({c: _clean(row[c]) for c in cols if c in row})
        endpoints.append(item)
    return {"global_v1": summary_v1, "global_v2": summary_v2, "endpoints": endpoints}


def load_prompt(version: str) -> str:
    return (PROMPTS / f"{version}.md").read_text(encoding="utf-8")


def _log(entry: dict) -> None:
    JOURNAL.parent.mkdir(parents=True, exist_ok=True)
    with JOURNAL.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def analyze(cmp: pd.DataFrame, summary_v1: dict, summary_v2: dict, *, prompt_version: str = "guided",
            model: str = DEFAULT_MODEL, temperature: float = 0.0, seed: int = 42,
            scenario: str = "", tag: str = "") -> dict:
    """Appelle le LLM et retourne {'result': dict|None, 'raw': str, 'duration_s': float, ...}."""
    system = load_prompt(prompt_version)
    payload = build_payload(cmp, summary_v1, summary_v2, prompt_version)
    user = ("Voici les résultats du test de charge (v1 = référence, v2 = nouvelle version). "
            "Temps en millisecondes.\n\n```json\n" + json.dumps(payload, indent=1, ensure_ascii=False) + "\n```")
    body = {
        "model": model,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "format": RESPONSE_SCHEMA,
        "stream": False,
        "options": {"temperature": temperature, "seed": seed, "num_ctx": 4096},
    }
    t0 = time.perf_counter()
    resp = requests.post(OLLAMA_URL, json=body, timeout=600)
    resp.raise_for_status()
    duration = time.perf_counter() - t0
    data = resp.json()
    raw = data["message"]["content"]
    try:
        result, parse_error = json.loads(raw), None
    except json.JSONDecodeError as exc:
        result, parse_error = None, str(exc)
    _log({
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "scenario": scenario, "tag": tag, "model": model, "prompt_version": prompt_version,
        "temperature": temperature, "seed": seed, "duration_s": round(duration, 2),
        "prompt_tokens": data.get("prompt_eval_count"), "output_tokens": data.get("eval_count"),
        "system": system, "user": user, "response": raw, "parse_error": parse_error,
    })
    return {"result": result, "raw": raw, "duration_s": duration, "parse_error": parse_error,
            "prompt_tokens": data.get("prompt_eval_count"), "output_tokens": data.get("eval_count")}
