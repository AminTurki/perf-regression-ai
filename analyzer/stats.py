"""Lecture des résultats (format JTL CSV) et calcul des métriques avec pandas.

Tout ce qui est chiffré est calculé ici, de manière déterministe. Le LLM ne
calcule rien : il reçoit ces chiffres et les interprète. Cela permet ensuite
de vérifier chaque nombre cité par l'IA.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

PERCENTILES = (50, 90, 95, 99)


def load_jtl(path: str | Path) -> pd.DataFrame:
    """Charge un fichier JTL CSV (Locust instrumenté ou JMeter)."""
    df = pd.read_csv(path)
    missing = {"timeStamp", "elapsed", "label", "success"} - set(df.columns)
    if missing:
        raise ValueError(f"{path}: colonnes manquantes {sorted(missing)}")
    df["success"] = df["success"].astype(str).str.lower().eq("true")
    df["elapsed"] = pd.to_numeric(df["elapsed"], errors="coerce")
    return df.dropna(subset=["elapsed"])


def _duration_s(df: pd.DataFrame) -> float:
    end = (df["timeStamp"] + df["elapsed"]).max()
    return max((end - df["timeStamp"].min()) / 1000, 1e-9)


def summarize(df: pd.DataFrame) -> pd.DataFrame:
    """Une ligne par endpoint : volume, erreurs, temps de réponse, débit."""
    duration = _duration_s(df)
    rows = []
    for label, g in df.groupby("label"):
        ok = g.loc[g["success"], "elapsed"]
        row = {
            "endpoint": label,
            "requests": len(g),
            "errors": int((~g["success"]).sum()),
            "error_rate_pct": round(100 * (~g["success"]).mean(), 2),
            "throughput_rps": round(len(g) / duration, 2),
            "mean_ms": round(ok.mean(), 1) if len(ok) else None,
            "max_ms": round(ok.max(), 1) if len(ok) else None,
        }
        for p in PERCENTILES:
            row[f"p{p}_ms"] = round(float(np.percentile(ok, p)), 1) if len(ok) else None
        row["time_share_pct"] = round(100 * ok.sum() / df.loc[df["success"], "elapsed"].sum(), 1)
        rows.append(row)
    return pd.DataFrame(rows).set_index("endpoint").sort_index()


def global_summary(df: pd.DataFrame) -> dict:
    ok = df.loc[df["success"], "elapsed"]
    return {
        "requests": int(len(df)),
        "duration_s": round(_duration_s(df), 1),
        "throughput_rps": round(len(df) / _duration_s(df), 2),
        "error_rate_pct": round(100 * (~df["success"]).mean(), 2),
        "p50_ms": round(float(np.percentile(ok, 50)), 1),
        "p95_ms": round(float(np.percentile(ok, 95)), 1),
        "p99_ms": round(float(np.percentile(ok, 99)), 1),
    }


def environment_warnings(df: pd.DataFrame, version: str) -> list[str]:
    """Détecte les gels de toute la machine (toutes les requêtes lentes en même temps).

    Un tel gel vient de l'environnement de mesure (autre processus, antivirus,
    synchronisation de fichiers…) et non du code : la mesure doit être refaite.
    """
    warnings = []
    seconds = ((df["timeStamp"] - df["timeStamp"].min()) // 1000).astype(int)
    per_second = df.groupby(seconds)["elapsed"].median()
    overall = df["elapsed"].median()
    frozen = per_second[(per_second > 10 * overall) & (per_second > 500)]
    if len(frozen):
        warnings.append(f"{version} : gel de l'environnement détecté (médiane > {frozen.min():.0f} ms "
                        f"pendant {len(frozen)} s à partir de t={frozen.index.min()} s). Refaire la mesure.")
    return warnings


def cliffs_delta(a: np.ndarray, b: np.ndarray) -> float:
    """Taille d'effet de Cliff : P(b > a) - P(b < a), dans [-1, 1].

    > 0 : v2 plus lente. |d| < 0.147 négligeable, < 0.33 petit, < 0.474 moyen, sinon grand.
    """
    if len(a) == 0 or len(b) == 0:
        return 0.0
    a_sorted = np.sort(a)
    lower = np.searchsorted(a_sorted, b, side="left")    # nb de a < b
    upper = np.searchsorted(a_sorted, b, side="right")   # nb de a <= b
    greater = lower.sum()
    less = (len(a) - upper).sum()
    return float((greater - less) / (len(a) * len(b)))


def _pct(new, old):
    if old in (None, 0) or new is None:
        return None
    return round(100 * (new - old) / old, 1)


def compare(v1: pd.DataFrame, v2: pd.DataFrame) -> pd.DataFrame:
    """Compare v1 et v2 endpoint par endpoint, avec tests statistiques."""
    s1, s2 = summarize(v1), summarize(v2)
    rows = []
    for ep in sorted(set(s1.index) | set(s2.index)):
        if ep not in s1.index or ep not in s2.index:
            rows.append({"endpoint": ep, "note": "présent dans une seule version"})
            continue
        a = v1.loc[(v1["label"] == ep) & v1["success"], "elapsed"].to_numpy()
        b = v2.loc[(v2["label"] == ep) & v2["success"], "elapsed"].to_numpy()
        mw_p = float(stats.mannwhitneyu(a, b, alternative="two-sided").pvalue) if len(a) and len(b) else None
        e1, n1 = int(s1.at[ep, "errors"]), int(s1.at[ep, "requests"])
        e2, n2 = int(s2.at[ep, "errors"]), int(s2.at[ep, "requests"])
        fisher_p = float(stats.fisher_exact([[e1, n1 - e1], [e2, n2 - e2]]).pvalue)
        row = {"endpoint": ep}
        for col in ("p50_ms", "p95_ms", "p99_ms", "error_rate_pct", "throughput_rps"):
            row[f"v1_{col}"] = s1.at[ep, col]
            row[f"v2_{col}"] = s2.at[ep, col]
        row.update({
            "p50_delta_pct": _pct(s2.at[ep, "p50_ms"], s1.at[ep, "p50_ms"]),
            "p95_delta_pct": _pct(s2.at[ep, "p95_ms"], s1.at[ep, "p95_ms"]),
            "error_rate_delta_pts": round(s2.at[ep, "error_rate_pct"] - s1.at[ep, "error_rate_pct"], 2),
            "mannwhitney_p": mw_p,
            "cliffs_delta": round(cliffs_delta(a, b), 3),
            "fisher_errors_p": fisher_p,
            "v1_requests": n1,
            "v2_requests": n2,
        })
        rows.append(row)
    return pd.DataFrame(rows).set_index("endpoint")
