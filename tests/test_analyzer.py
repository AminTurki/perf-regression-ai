"""Tests unitaires de la partie déterministe (pas d'appel au LLM)."""

import numpy as np
import pandas as pd
import pytest

from analyzer import checks, rules
from analyzer.stats import cliffs_delta, compare, environment_warnings, load_jtl, summarize


def make_run(spec: dict[str, tuple[float, float, float]], n=400, seed=0) -> pd.DataFrame:
    """spec : endpoint -> (médiane ms, dispersion, taux d'erreurs)."""
    rng = np.random.default_rng(seed)
    rows, t = [], 1_700_000_000_000
    for label, (median, sigma, err) in spec.items():
        lat = rng.lognormal(np.log(median), sigma, n)
        fail = rng.random(n) < err
        for i in range(n):
            rows.append({"timeStamp": t + i * 50, "elapsed": lat[i], "label": label, "success": not fail[i]})
    return pd.DataFrame(rows)


BASE = {"GET /a": (10, 0.3, 0.0), "GET /b": (20, 0.3, 0.0), "POST /c": (30, 0.3, 0.005)}


def test_load_jtl_accepts_jmeter_format(tmp_path):
    f = tmp_path / "r.jtl"
    f.write_text("timeStamp,elapsed,label,responseCode,success\n1,12,GET /a,200,true\n2,40,GET /a,500,false\n")
    df = load_jtl(f)
    assert df["success"].tolist() == [True, False]


def test_load_jtl_rejects_missing_columns(tmp_path):
    f = tmp_path / "bad.csv"
    f.write_text("time,latency\n1,2\n")
    with pytest.raises(ValueError):
        load_jtl(f)


def test_summarize_percentiles_ignore_failed_requests():
    df = pd.DataFrame({"timeStamp": [0, 1, 2, 3], "elapsed": [10, 20, 30, 9999],
                       "label": ["GET /a"] * 4, "success": [True, True, True, False]})
    s = summarize(df).loc["GET /a"]
    assert s["p50_ms"] == 20
    assert s["error_rate_pct"] == 25.0


def test_cliffs_delta_extremes():
    a, b = np.array([1, 2, 3]), np.array([10, 11, 12])
    assert cliffs_delta(a, b) == 1.0
    assert cliffs_delta(b, a) == -1.0
    assert cliffs_delta(a, a) == 0.0


def test_rules_stable_when_same_distribution():
    cmp = compare(make_run(BASE, seed=1), make_run(BASE, seed=2))
    assert {v["status"] for v in rules.classify(cmp).values()} == {"stable"}


def test_rules_detect_latency_regression_and_improvement():
    v2 = dict(BASE, **{"GET /a": (40, 0.3, 0.0), "GET /b": (8, 0.3, 0.0)})
    verdicts = rules.classify(compare(make_run(BASE, seed=1), make_run(v2, seed=2)))
    assert verdicts["GET /a"]["status"] == "regression"
    assert verdicts["GET /b"]["status"] == "improvement"
    assert verdicts["POST /c"]["status"] == "stable"


def test_rules_detect_error_regression():
    v2 = dict(BASE, **{"POST /c": (30, 0.3, 0.10)})
    verdicts = rules.classify(compare(make_run(BASE, seed=1), make_run(v2, seed=2)))
    assert verdicts["POST /c"]["status"] == "regression"


def test_environment_freeze_detected():
    df = make_run({"GET /a": (10, 0.2, 0.0)}, n=600)
    frozen = (df["timeStamp"] - df["timeStamp"].min()).between(20_000, 23_000)
    df.loc[frozen, "elapsed"] = 15_000
    assert environment_warnings(df, "v2")
    assert not environment_warnings(make_run({"GET /a": (10, 0.2, 0.0)}), "v1")


def test_check_llm_flags_wrong_numbers_and_invented_endpoints():
    cmp = compare(make_run(BASE, seed=1), make_run(BASE, seed=2))
    good = {ep: {"endpoint": ep, "status": "stable", "v1_p95_ms": cmp.at[ep, "v1_p95_ms"],
                 "v2_p95_ms": cmp.at[ep, "v2_p95_ms"], "v1_error_rate_pct": cmp.at[ep, "v1_error_rate_pct"],
                 "v2_error_rate_pct": cmp.at[ep, "v2_error_rate_pct"]} for ep in cmp.index}
    items = list(good.values())
    items[0] = dict(items[0], v2_p95_ms=items[0]["v2_p95_ms"] * 2)       # nombre faux
    items.append({"endpoint": "GET /ghost", "status": "regression"})      # endpoint inventé
    result = {"endpoints": items, "bottlenecks": []}
    c = checks.check_llm(result, cmp)
    assert c["numbers_correct"] == c["numbers_checked"] - 1
    assert c["hallucinated_endpoints"] == ["GET /ghost"]
    assert checks.llm_verdicts(result, cmp.index)["GET /a"] == "stable"
