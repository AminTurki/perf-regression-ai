"""Extrait de results/ et reports/ les chiffres réels utilisés dans la présentation.

    python presentation/prepare_data.py   ->  presentation/deck_data.json
"""

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from analyzer import checks, rules  # noqa: E402
from analyzer.stats import compare, global_summary, load_jtl  # noqa: E402
from sut.scenarios import SCENARIOS  # noqa: E402

SHORT = {"GET /products": "/products", "GET /products/{id}": "/products/{id}", "GET /search": "/search",
         "GET /orders": "/orders", "POST /checkout": "/checkout"}


def pair(folder: Path, scenario: str):
    return load_jtl(folder / scenario / "v1.jtl.csv"), load_jtl(folder / scenario / "v2.jtl.csv")


def rules_accuracy(folder: Path) -> dict:
    ok = total = fp = 0
    for s, spec in SCENARIOS.items():
        if not (folder / s / "v2.jtl.csv").exists():
            continue
        v = rules.classify(compare(*pair(folder, s)))
        for ep, gt in spec["ground_truth"].items():
            total += 1
            ok += v[ep]["status"] == gt
            fp += gt == "stable" and v[ep]["status"] != "stable"
    return {"accuracy": round(100 * ok / total), "false_alarms": fp, "decisions": total}


def main() -> None:
    res = ROOT / "results"
    data = {}

    a, b = pair(res, "mixed")
    cmp = compare(a, b)
    data["mixed_p95"] = [{"endpoint": SHORT[ep], "v1": float(cmp.at[ep, "v1_p95_ms"]), "v2": float(cmp.at[ep, "v2_p95_ms"]),
                          "v1_err": float(cmp.at[ep, "v1_error_rate_pct"]), "v2_err": float(cmp.at[ep, "v2_error_rate_pct"])}
                         for ep in SCENARIOS["mixed"]["ground_truth"]]
    data["mixed_global"] = {"v1": global_summary(a), "v2": global_summary(b)}

    # Distribution de /orders, scénario n-plus-one (histogramme)
    a, b = pair(res, "n-plus-one")
    la = a.loc[(a.label == "GET /orders") & a.success, "elapsed"].to_numpy()
    lb = b.loc[(b.label == "GET /orders") & b.success, "elapsed"].to_numpy()
    bins = np.arange(0, 141, 10)
    data["orders_hist"] = {"bins": [f"{int(x)}" for x in bins[:-1]],
                           "v1": np.histogram(np.clip(la, 0, 139), bins)[0].tolist(),
                           "v2": np.histogram(np.clip(lb, 0, 139), bins)[0].tolist(),
                           "v1_p50": round(float(np.median(la)), 1), "v2_p50": round(float(np.median(lb)), 1)}

    # Piège : variation de p95 importante mais effet faible, sur un endpoint stable
    traps = []
    for s, spec in SCENARIOS.items():
        c = compare(*pair(res, s))
        for ep, gt in spec["ground_truth"].items():
            if gt == "stable":
                r = c.loc[ep]
                traps.append({"scenario": s, "endpoint": ep, "p95_delta": float(r["p95_delta_pct"]),
                              "cliff": float(r["cliffs_delta"]), "mw_p": float(r["mannwhitney_p"]),
                              "v1_p95": float(r["v1_p95_ms"]), "v2_p95": float(r["v2_p95_ms"])})
    data["trap"] = max(traps, key=lambda t: abs(t["p95_delta"]))
    data["baseline_global"] = {k: global_summary(d) for k, d in zip(("v1", "v2"), pair(res, "baseline"))}

    # Contamination : mêmes règles, mesures faites pendant que le LLM tournait
    data["contamination"] = {"clean": rules_accuracy(res), "dirty": rules_accuracy(ROOT / "results-contamines")}
    a, _ = pair(ROOT / "results-contamines", "n-plus-one")
    a2, _ = pair(res, "n-plus-one")
    data["contamination"]["p50_dirty"] = global_summary(a)["p50_ms"]
    data["contamination"]["p50_clean"] = global_summary(a2)["p50_ms"]

    # Évaluation de l'IA
    ev = ROOT / "reports" / "evaluation" / "evaluation.json"
    if ev.exists():
        data["evaluation"] = json.loads(ev.read_text(encoding="utf-8"))
        # exemples d'erreurs concrètes tirés des réponses
        examples = []
        cache = ROOT / "reports" / "evaluation" / "runs.jsonl"
        for line in cache.read_text(encoding="utf-8").splitlines():
            run = json.loads(line)
            if run["temperature"] != 0.0 or not run["result"]:
                continue
            s = run["scenario"]
            gt = SCENARIOS[s]["ground_truth"]
            c = compare(*pair(res, s))
            chk = checks.check_llm(run["result"], c)
            for item in run["result"]["endpoints"]:
                ep = item["endpoint"].strip()
                if ep in gt and item["status"] != gt[ep]:
                    examples.append({"kind": "verdict", "prompt": run["prompt"], "scenario": s, "endpoint": ep,
                                     "said": item["status"], "truth": gt[ep], "why": item["justification"]})
            for w in chk["wrong_numbers"]:
                examples.append({"kind": "number", "prompt": run["prompt"], "scenario": s, **w})
            for bneck in run["result"]["bottlenecks"]:
                examples.append({"kind": "cause", "prompt": run["prompt"], "scenario": s,
                                 "endpoint": bneck["endpoint"], "cause": bneck["probable_cause"]})
        data["llm_examples"] = examples

    out = Path(__file__).with_name("deck_data.json")
    out.write_text(json.dumps(data, indent=1, ensure_ascii=False, default=float), encoding="utf-8")
    print(f"écrit : {out}")
    print(json.dumps({k: data[k] for k in ("trap", "contamination", "orders_hist")}, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
