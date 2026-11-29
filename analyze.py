"""Analyse une paire de résultats (v1 / v2) et produit un rapport.

Exemples :
    python analyze.py results/mixed/v1.jtl.csv results/mixed/v2.jtl.csv
    python analyze.py results/mixed/v1.jtl.csv results/mixed/v2.jtl.csv --no-llm --fail-on-regression

Sorties dans --out (par défaut reports/<nom du dossier>) :
    comparison.csv   chiffres calculés par pandas
    analysis.json    verdicts (règles + LLM) et vérifications
    report.md        rapport lisible
    report.html      même rapport en HTML
"""

from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path

import pandas as pd

from analyzer import checks, llm, rules
from analyzer.stats import compare, environment_warnings, global_summary, load_jtl

ROOT = Path(__file__).resolve().parent
ICON = {"regression": "🔴 régression", "improvement": "🟢 amélioration", "stable": "⚪ stable"}


def fmt(v, suffix=""):
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return "–"
    if isinstance(v, float) and abs(v) < 1e-3 and v != 0:
        return f"{v:.1e}"
    return f"{v:g}{suffix}" if isinstance(v, (int, float)) else str(v)


def render_markdown(name, g1, g2, cmp, rule_v, llm_out, check, env_warnings=()) -> str:
    lines = [f"# Rapport de performance : {name}", ""]
    for w in env_warnings:
        lines += [f"> ⚠️ **Mesure non fiable** : {w}", ""]
    lines += ["## Vue globale", "",
             "| | v1 | v2 |", "|---|---|---|"]
    for k, label in [("requests", "Requêtes"), ("throughput_rps", "Débit (req/s)"), ("p50_ms", "p50 (ms)"),
                     ("p95_ms", "p95 (ms)"), ("p99_ms", "p99 (ms)"), ("error_rate_pct", "Erreurs (%)")]:
        lines.append(f"| {label} | {fmt(g1[k])} | {fmt(g2[k])} |")
    lines += ["", "## Comparaison par endpoint (calculée par pandas/scipy)", "",
              "| Endpoint | p95 v1 | p95 v2 | Δ p95 | Cliff d | MW p | Erreurs v1 | Erreurs v2 | Fisher p | Règles |",
              "|---|---|---|---|---|---|---|---|---|---|"]
    for ep, r in cmp.iterrows():
        lines.append(f"| `{ep}` | {fmt(r['v1_p95_ms'])} | {fmt(r['v2_p95_ms'])} | {fmt(r['p95_delta_pct'], ' %')} | "
                     f"{fmt(r['cliffs_delta'])} | {fmt(r['mannwhitney_p'])} | {fmt(r['v1_error_rate_pct'], ' %')} | "
                     f"{fmt(r['v2_error_rate_pct'], ' %')} | {fmt(r['fisher_errors_p'])} | {ICON[rule_v[ep]['status']]} |")
    if llm_out is None:
        lines += ["", "_Analyse IA désactivée (--no-llm)._"]
        return "\n".join(lines) + "\n"
    res = llm_out["result"]
    lines += ["", f"## Analyse de l'IA ({llm_out['model']}, prompt `{llm_out['prompt_version']}`, "
                  f"{llm_out['duration_s']:.1f} s)", ""]
    if res is None:
        lines.append(f"⚠️ Réponse non exploitable : {llm_out['parse_error']}")
        return "\n".join(lines) + "\n"
    lines += [f"**Verdict global :** {res['overall_verdict']}", "", res["summary"], "",
              "| Endpoint | Verdict IA | Verdict règles | Sévérité | Justification |", "|---|---|---|---|---|"]
    for item in res["endpoints"]:
        ep = item["endpoint"]
        rule = ICON[rule_v[ep]["status"]] if ep in rule_v else "endpoint inconnu"
        agree = "" if ep in rule_v and rule_v[ep]["status"] == item["status"] else " ⚠️"
        lines.append(f"| `{ep}` | {ICON.get(item['status'], item['status'])}{agree} | {rule} | {item['severity']} | "
                     f"{item['justification']} |")
    lines += ["", "### Goulots d'étranglement (hypothèses de l'IA)", ""]
    for b in res["bottlenecks"] or [{"endpoint": "aucun", "evidence": "", "probable_cause": ""}]:
        lines.append(f"- **`{b['endpoint']}`** : {b['evidence']} Cause probable : {b['probable_cause']}")
    lines += ["", "### Vérification automatique de la réponse de l'IA", "",
              f"- Nombres recopiés corrects : {check['numbers_correct']}/{check['numbers_checked']}",
              f"- Endpoints inventés : {', '.join(check['hallucinated_endpoints']) or 'aucun'}",
              f"- Endpoints oubliés : {', '.join(check['missing_endpoints']) or 'aucun'}"]
    for w in check["wrong_numbers"]:
        lines.append(f"  - `{w['endpoint']}` {w['field']} : l'IA dit {w['claimed']}, la vraie valeur est {w['actual']}")
    lines += ["", "> Les conclusions de l'IA sont des propositions : elles doivent être validées par un humain "
                  "(fichier `validation.csv`)."]
    return "\n".join(lines) + "\n"


def markdown_to_html(md: str, title: str) -> str:
    """Conversion minimale (titres, tableaux, listes, paragraphes) sans dépendance externe."""
    out, in_table, in_list = [], False, False
    for line in md.splitlines():
        esc = html.escape(line)
        esc = esc.replace("**", "\x00")
        parts = esc.split("\x00")
        esc = "".join(f"<b>{p}</b>" if i % 2 else p for i, p in enumerate(parts))
        parts = esc.split("`")
        esc = "".join(f"<code>{p}</code>" if i % 2 else p for i, p in enumerate(parts))
        if line.startswith("|"):
            cells = [c.strip() for c in esc.strip("|").split("|")]
            if set(line.replace("|", "").strip()) <= {"-"}:
                continue
            if not in_table:
                out.append("<table><tr>" + "".join(f"<th>{c}</th>" for c in cells) + "</tr>")
                in_table = True
            else:
                out.append("<tr>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>")
            continue
        if in_table:
            out.append("</table>")
            in_table = False
        if line.lstrip().startswith("- "):
            if not in_list:
                out.append("<ul>")
                in_list = True
            out.append(f"<li>{esc.lstrip()[2:]}</li>")
            continue
        if in_list:
            out.append("</ul>")
            in_list = False
        if line.startswith("#"):
            level = len(line) - len(line.lstrip("#"))
            out.append(f"<h{level}>{esc[level:].strip()}</h{level}>")
        elif line.startswith("&gt; "):
            out.append(f"<blockquote>{esc[5:]}</blockquote>")
        elif line.strip():
            out.append(f"<p>{esc}</p>")
    if in_table:
        out.append("</table>")
    if in_list:
        out.append("</ul>")
    style = ("body{font-family:system-ui,sans-serif;max-width:1100px;margin:2rem auto;padding:0 1rem;color:#1b2330}"
             "table{border-collapse:collapse;width:100%;font-size:.9rem;margin:.5rem 0}"
             "th,td{border:1px solid #dfe3ea;padding:.35rem .5rem;text-align:left;vertical-align:top}"
             "th{background:#f1f3f7}code{background:#eef1f8;padding:0 .25rem;border-radius:3px}"
             "blockquote{border-left:4px solid #2747c7;margin:1rem 0;padding:.3rem 1rem;background:#f4f6fc}")
    return (f"<!doctype html><meta charset='utf-8'><title>{html.escape(title)}</title>"
            f"<style>{style}</style>" + "\n".join(out))


def write_validation_sheet(path: Path, rule_v, llm_res) -> None:
    rows = []
    for ep in rule_v:
        ai = checks.llm_verdicts(llm_res, rule_v)[ep] if llm_res else ""
        rows.append({"endpoint": ep, "verdict_regles": rule_v[ep]["status"], "verdict_ia": ai,
                     "verdict_humain": "", "goulot_ia_correct (oui/partiel/non)": "", "commentaire": ""})
    pd.DataFrame(rows).to_csv(path, index=False, encoding="utf-8-sig")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("v1")
    p.add_argument("v2")
    p.add_argument("--out")
    p.add_argument("--no-llm", action="store_true", help="n'utiliser que le détecteur à règles")
    p.add_argument("--model", default=llm.DEFAULT_MODEL)
    p.add_argument("--prompt", default="guided", choices=["naive", "guided"])
    p.add_argument("--fail-on-regression", action="store_true",
                   help="code de sortie 1 si une régression est détectée (pour la CI)")
    args = p.parse_args(argv)

    name = Path(args.v2).resolve().parent.name
    out = Path(args.out) if args.out else ROOT / "reports" / name
    out.mkdir(parents=True, exist_ok=True)

    d1, d2 = load_jtl(args.v1), load_jtl(args.v2)
    g1, g2 = global_summary(d1), global_summary(d2)
    cmp = compare(d1, d2)
    cmp.to_csv(out / "comparison.csv")
    env_warnings = environment_warnings(d1, "v1") + environment_warnings(d2, "v2")
    rule_v = rules.classify(cmp)

    llm_out, check = None, None
    if not args.no_llm:
        llm_out = llm.analyze(cmp, g1, g2, prompt_version=args.prompt, model=args.model, scenario=name, tag="analyze")
        llm_out.update(model=args.model, prompt_version=args.prompt)
        check = checks.check_llm(llm_out["result"], cmp)

    analysis = {"name": name, "global_v1": g1, "global_v2": g2, "environment_warnings": env_warnings,
                "rules": rule_v,
                "llm": None if llm_out is None else {k: llm_out[k] for k in
                                                    ("result", "duration_s", "parse_error", "model", "prompt_version")},
                "checks": check}
    (out / "analysis.json").write_text(json.dumps(analysis, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    md = render_markdown(name, g1, g2, cmp, rule_v, llm_out, check, env_warnings)
    (out / "report.md").write_text(md, encoding="utf-8")
    (out / "report.html").write_text(markdown_to_html(md, f"Rapport {name}"), encoding="utf-8")
    write_validation_sheet(out / "validation.csv", rule_v, llm_out["result"] if llm_out else None)

    regressions = [ep for ep, v in rule_v.items() if v["status"] == "regression"]
    if llm_out and llm_out["result"]:
        regressions += [ep for ep, s in checks.llm_verdicts(llm_out["result"], rule_v).items() if s == "regression"]
    regressions = sorted(set(regressions))
    print(f"Rapport : {out / 'report.md'}")
    print(f"Régressions détectées : {', '.join(regressions) or 'aucune'}")
    for w in env_warnings:
        print(f"ATTENTION : {w}")
    if env_warnings:
        return 2  # mesure non fiable : ni succès ni échec, il faut relancer
    return 1 if args.fail_on_regression and regressions else 0


if __name__ == "__main__":
    sys.exit(main())
