"""Vérifications automatiques de la réponse du LLM contre les chiffres calculés."""

from __future__ import annotations

import pandas as pd

NUMBER_FIELDS = ["v1_p95_ms", "v2_p95_ms", "v1_error_rate_pct", "v2_error_rate_pct"]


def _close(claimed, truth) -> bool:
    if claimed is None or truth is None or pd.isna(truth):
        return False
    return abs(float(claimed) - float(truth)) <= max(0.11, 0.01 * abs(float(truth)))


def check_llm(result: dict | None, cmp: pd.DataFrame) -> dict:
    """Retourne endpoints inventés / oubliés et l'exactitude des nombres recopiés."""
    if not result:
        return {"valid": False, "hallucinated_endpoints": [], "missing_endpoints": list(cmp.index),
                "numbers_checked": 0, "numbers_correct": 0, "wrong_numbers": []}
    seen, hallucinated, wrong = set(), [], []
    checked = correct = 0
    for item in result.get("endpoints", []):
        ep = item.get("endpoint", "").strip()
        if ep not in cmp.index:
            hallucinated.append(ep)
            continue
        seen.add(ep)
        for field in NUMBER_FIELDS:
            checked += 1
            truth = cmp.at[ep, field]
            if _close(item.get(field), truth):
                correct += 1
            else:
                wrong.append({"endpoint": ep, "field": field, "claimed": item.get(field),
                              "actual": None if pd.isna(truth) else float(truth)})
    for b in result.get("bottlenecks", []):
        if b.get("endpoint", "").strip() not in cmp.index:
            hallucinated.append(b.get("endpoint"))
    return {
        "valid": True,
        "hallucinated_endpoints": sorted(set(hallucinated)),
        "missing_endpoints": sorted(set(cmp.index) - seen),
        "numbers_checked": checked,
        "numbers_correct": correct,
        "wrong_numbers": wrong,
    }


def llm_verdicts(result: dict | None, endpoints) -> dict[str, str]:
    """Verdict du LLM par endpoint. Un endpoint oublié compte comme « stable »."""
    out = {ep: "stable" for ep in endpoints}
    for item in (result or {}).get("endpoints", []):
        ep = item.get("endpoint", "").strip()
        if ep in out:
            out[ep] = item.get("status", "stable")
    return out
