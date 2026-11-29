"""Détecteur de référence SANS IA : des règles statistiques fixes.

Il sert de point de comparaison (baseline) pour juger si le LLM apporte
quelque chose. Règles (choisies avant de voir les résultats) :

Latence — régression si les trois conditions sont vraies :
  * Mann-Whitney p < 0.01 (la différence n'est pas due au hasard) ;
  * |Cliff's delta| >= 0.33 (effet au moins moyen, pas juste « significatif ») ;
  * p95 dégradé d'au moins 15 %.
  Symétrique pour une amélioration.

Erreurs — régression si le taux d'erreurs augmente d'au moins 2 points
et Fisher p < 0.01.
"""

from __future__ import annotations

import pandas as pd

ALPHA = 0.01
MIN_EFFECT = 0.33
MIN_P95_CHANGE = 15.0
MIN_ERROR_PTS = 2.0


def classify(cmp: pd.DataFrame) -> dict[str, dict]:
    verdicts = {}
    for ep, r in cmp.iterrows():
        if pd.notna(r.get("note")):
            verdicts[ep] = {"status": "stable", "reasons": [r["note"]]}
            continue
        reasons, status = [], "stable"
        significant = r["mannwhitney_p"] is not None and r["mannwhitney_p"] < ALPHA
        d, p95 = r["cliffs_delta"], r["p95_delta_pct"] or 0
        if significant and d >= MIN_EFFECT and p95 >= MIN_P95_CHANGE:
            status = "regression"
            reasons.append(f"latence: p95 {p95:+.1f} %, Cliff d={d:.2f}")
        elif significant and d <= -MIN_EFFECT and p95 <= -MIN_P95_CHANGE:
            status = "improvement"
            reasons.append(f"latence: p95 {p95:+.1f} %, Cliff d={d:.2f}")
        if r["error_rate_delta_pts"] >= MIN_ERROR_PTS and r["fisher_errors_p"] < ALPHA:
            status = "regression"
            reasons.append(f"erreurs: {r['error_rate_delta_pts']:+.2f} pts (Fisher p={r['fisher_errors_p']:.1e})")
        verdicts[ep] = {"status": status, "reasons": reasons}
    return verdicts
