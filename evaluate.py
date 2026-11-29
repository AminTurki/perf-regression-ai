"""Évaluation de l'IA contre la vérité terrain des scénarios.

Pour chaque scénario de results/ :
  * détecteur à règles (sans IA) ;
  * LLM avec le prompt « naive » et le prompt « guided » (température 0) ;
  * stabilité : prompt « guided » répété avec température 0.7 et graines différentes.

Les appels LLM sont mis en cache dans reports/evaluation/runs.jsonl : relancer
le script reprend là où il s'était arrêté. Supprimer ce fichier pour tout refaire.

Usage :
    python evaluate.py
    python evaluate.py --prompts guided --stability-runs 0     # plus rapide
"""

from __future__ import annotations

import argparse
import json
import statistics
from collections import Counter
from pathlib import Path

from analyzer import checks, llm, rules
from analyzer.stats import compare, global_summary, load_jtl
from sut.scenarios import SCENARIOS

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "reports" / "evaluation"
CACHE = OUT / "runs.jsonl"
CLASSES = ["regression", "improvement", "stable"]


def load_cache() -> dict:
    if not CACHE.exists():
        return {}
    runs = {}
    for line in CACHE.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        runs[r["key"]] = r
    return runs


def save_run(run: dict) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with CACHE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(run, ensure_ascii=False) + "\n")


def prf(pairs, positive="regression"):
    tp = sum(1 for gt, pr in pairs if gt == positive and pr == positive)
    fp = sum(1 for gt, pr in pairs if gt != positive and pr == positive)
    fn = sum(1 for gt, pr in pairs if gt == positive and pr != positive)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "precision": round(precision, 3), "recall": round(recall, 3),
            "f1": round(f1, 3)}


def detector_metrics(decisions: list[dict]) -> dict:
    """decisions : [{scenario, endpoint, gt, pred}]"""
    pairs = [(d["gt"], d["pred"]) for d in decisions]
    by_scenario: dict[str, list] = {}
    for d in decisions:
        by_scenario.setdefault(d["scenario"], []).append(d["gt"] == d["pred"])
    confusion = {gt: {pr: sum(1 for g, p in pairs if g == gt and p == pr) for pr in CLASSES} for gt in CLASSES}
    return {
        "decisions": len(pairs),
        "accuracy": round(sum(g == p for g, p in pairs) / len(pairs), 3),
        "regression": prf(pairs, "regression"),
        "improvement": prf(pairs, "improvement"),
        "false_alarms_on_stable": sum(1 for g, p in pairs if g == "stable" and p != "stable"),
        "scenarios_fully_correct": f"{sum(all(v) for v in by_scenario.values())}/{len(by_scenario)}",
        "confusion": confusion,
    }


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--results", default=str(ROOT / "results"))
    p.add_argument("--model", default=llm.DEFAULT_MODEL)
    p.add_argument("--prompts", nargs="*", default=["naive", "guided"])
    p.add_argument("--stability-runs", type=int, default=3)
    p.add_argument("--stability-scenarios", nargs="*", default=["baseline", "slow-endpoint", "mixed"])
    args = p.parse_args()

    cache = load_cache()
    data = {}
    for scenario, spec in SCENARIOS.items():
        folder = Path(args.results) / scenario
        if not (folder / "v2.jtl.csv").exists():
            print(f"[skip] {scenario}: pas de résultats")
            continue
        d1, d2 = load_jtl(folder / "v1.jtl.csv"), load_jtl(folder / "v2.jtl.csv")
        cmp = compare(d1, d2)
        data[scenario] = {"cmp": cmp, "g1": global_summary(d1), "g2": global_summary(d2),
                          "gt": spec["ground_truth"], "rules": rules.classify(cmp)}

    jobs = [(s, pv, 0.0, 42) for s in data for pv in args.prompts]
    jobs += [(s, "guided", 0.7, seed) for s in args.stability_scenarios if s in data
             for seed in range(1, args.stability_runs + 1)]
    for i, (scenario, pv, temp, seed) in enumerate(jobs, 1):
        key = f"{args.model}|{scenario}|{pv}|{temp}|{seed}"
        if key in cache:
            continue
        print(f"[{i}/{len(jobs)}] {scenario} prompt={pv} T={temp} seed={seed}…", flush=True)
        d = data[scenario]
        try:
            out = llm.analyze(d["cmp"], d["g1"], d["g2"], prompt_version=pv, model=args.model,
                              temperature=temp, seed=seed, scenario=scenario, tag="evaluate")
        except Exception as exc:  # un appel en échec est compté comme réponse invalide
            out = {"result": None, "parse_error": f"{type(exc).__name__}: {exc}", "duration_s": 0,
                   "prompt_tokens": None, "output_tokens": None}
        run = {"key": key, "model": args.model, "scenario": scenario, "prompt": pv, "temperature": temp,
               "seed": seed, "result": out["result"], "parse_error": out["parse_error"],
               "duration_s": round(out["duration_s"], 1), "prompt_tokens": out["prompt_tokens"],
               "output_tokens": out["output_tokens"]}
        save_run(run)
        cache[key] = run
        print(f"    {run['duration_s']} s", flush=True)

    # ---------- métriques ----------
    report = {"model": args.model, "scenarios": list(data), "detectors": {}, "llm_quality": {}, "stability": {},
              "per_scenario": {}}
    rule_decisions = [{"scenario": s, "endpoint": ep, "gt": d["gt"][ep], "pred": d["rules"][ep]["status"]}
                      for s, d in data.items() for ep in d["gt"]]
    report["detectors"]["rules"] = detector_metrics(rule_decisions)
    for s, d in data.items():
        report["per_scenario"].setdefault(s, {})["rules"] = {ep: d["rules"][ep]["status"] for ep in d["gt"]}

    for pv in args.prompts:
        decisions, numbers_ok, numbers_all, halluc, missing, durations, valid, tokens = [], 0, 0, 0, 0, [], 0, []
        runs = [cache.get(f"{args.model}|{s}|{pv}|0.0|42") for s in data]
        for s, run in zip(data, runs):
            if run is None:
                continue
            d = data[s]
            verdicts = checks.llm_verdicts(run["result"], d["gt"])
            decisions += [{"scenario": s, "endpoint": ep, "gt": d["gt"][ep], "pred": verdicts[ep]} for ep in d["gt"]]
            report["per_scenario"][s][f"llm_{pv}"] = verdicts
            c = checks.check_llm(run["result"], d["cmp"])
            valid += c["valid"]
            numbers_ok += c["numbers_correct"]
            numbers_all += c["numbers_checked"]
            halluc += len(c["hallucinated_endpoints"])
            missing += len(c["missing_endpoints"])
            durations.append(run["duration_s"])
            tokens.append((run["prompt_tokens"] or 0) + (run["output_tokens"] or 0))
        if not decisions:
            continue
        report["detectors"][f"llm_{pv}"] = detector_metrics(decisions)
        report["llm_quality"][pv] = {
            "valid_json_rate": round(valid / len(data), 3),
            "numbers_correct": f"{numbers_ok}/{numbers_all}",
            "numbers_accuracy": round(numbers_ok / numbers_all, 3) if numbers_all else None,
            "hallucinated_endpoints": halluc,
            "missing_endpoints": missing,
            "mean_duration_s": round(statistics.median(durations), 1),  # médiane : robuste à une mise en veille du PC
            "mean_tokens": round(statistics.mean(tokens)),
        }

    for s in args.stability_scenarios:
        if s not in data:
            continue
        runs = [cache.get(f"{args.model}|{s}|guided|0.7|{seed}") for seed in range(1, args.stability_runs + 1)]
        runs = [r for r in runs if r]
        if not runs:
            continue
        gt = data[s]["gt"]
        per_ep = {ep: [checks.llm_verdicts(r["result"], gt)[ep] for r in runs] for ep in gt}
        unanimous = sum(len(set(v)) == 1 for v in per_ep.values())
        report["stability"][s] = {
            "runs": len(runs),
            "endpoints_unanimous": f"{unanimous}/{len(gt)}",
            "accuracy_per_run": [round(sum(checks.llm_verdicts(r["result"], gt)[ep] == gt[ep] for ep in gt) / len(gt), 2)
                                 for r in runs],
            "votes": {ep: dict(Counter(v)) for ep, v in per_ep.items()},
        }

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "evaluation.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    (OUT / "evaluation.md").write_text(render(report, data), encoding="utf-8")
    print(f"Évaluation écrite dans {OUT / 'evaluation.md'}")


def render(r: dict, data: dict) -> str:
    L = [f"# Évaluation de l'IA : {r['model']}", "",
         f"Scénarios : {', '.join(r['scenarios'])} ({sum(len(d['gt']) for d in data.values())} décisions endpoint).", "",
         "## Détection des régressions", "",
         "| Détecteur | Exactitude | Précision régr. | Rappel régr. | F1 régr. | Fausses alertes (stable) | Scénarios 100 % justes |",
         "|---|---|---|---|---|---|---|"]
    for name, m in r["detectors"].items():
        L.append(f"| {name} | {m['accuracy']:.0%} | {m['regression']['precision']:.0%} | {m['regression']['recall']:.0%} | "
                 f"{m['regression']['f1']:.2f} | {m['false_alarms_on_stable']} | {m['scenarios_fully_correct']} |")
    L += ["", "## Qualité des réponses du LLM", "",
          "| Prompt | JSON valide | Nombres recopiés justes | Endpoints inventés | Endpoints oubliés | Durée médiane | Tokens moyens |",
          "|---|---|---|---|---|---|---|"]
    for pv, q in r["llm_quality"].items():
        L.append(f"| {pv} | {q['valid_json_rate']:.0%} | {q['numbers_correct']} | {q['hallucinated_endpoints']} | "
                 f"{q['missing_endpoints']} | {q['mean_duration_s']} s | {q['mean_tokens']} |")
    L += ["", "## Verdicts par scénario", ""]
    detectors = ["rules"] + [k for k in ("llm_naive", "llm_guided") if k in r["detectors"]]
    L += ["| Scénario | Endpoint | Vérité | " + " | ".join(detectors) + " |",
          "|---|---|---|" + "---|" * len(detectors)]
    for s, d in data.items():
        for ep, gt in d["gt"].items():
            cells = []
            for det in detectors:
                pred = r["per_scenario"].get(s, {}).get(det, {}).get(ep, "–")
                cells.append(pred if pred == gt else f"**{pred}** ✗")
            L.append(f"| {s} | `{ep}` | {gt} | " + " | ".join(cells) + " |")
    if r["stability"]:
        L += ["", "## Stabilité (prompt guided, température 0.7)", "",
              "| Scénario | Exécutions | Endpoints unanimes | Exactitude par exécution |", "|---|---|---|---|"]
        for s, st in r["stability"].items():
            L.append(f"| {s} | {st['runs']} | {st['endpoints_unanimous']} | {', '.join(f'{a:.0%}' for a in st['accuracy_per_run'])} |")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    main()
