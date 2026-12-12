# Analyse des résultats de performance et détection de régressions assistée par IA

Projet de test logiciel assisté par IA, **sujet 11**, 3ᵉ année Génie Informatique.

Un système lit les résultats d'un test de charge (temps de réponse, percentiles, débit, taux d'erreurs),
compare deux versions d'une application, détecte les régressions, identifie les goulots d'étranglement et
rédige un rapport. L'IA (LLM local via Ollama) interprète des chiffres calculés de façon déterministe ;
ses conclusions sont vérifiées automatiquement puis validées par un humain.

## Livrables

| | |
|---|---|
| Vidéo de démonstration (2 min) | [`docs/demo-2min.mp4`](docs/demo-2min.mp4) |
| Présentation | [`presentation/Sujet11_Presentation.pptx`](presentation/Sujet11_Presentation.pptx) |
| Explication des étapes | [`docs/etapes.pdf`](docs/etapes.pdf) |
| Journal de prompts | [`PROMPT_LOG.md`](PROMPT_LOG.md) · `logs/prompt_journal.jsonl` |
| Résultats de l'évaluation | [`reports/evaluation/evaluation.md`](reports/evaluation/evaluation.md) |

## Architecture

```
 sut/ (FastAPI v1 | v2 + scénarios)          load/locustfile.py
        │                                         │
        └──────── scripts/run_load.py ────────────┘
                         │   results/<scénario>/{v1,v2}.jtl.csv   (format JTL de JMeter)
                         ▼
             analyzer/stats.py   pandas + scipy : p50/p95/p99, débit, erreurs,
                         │       Mann-Whitney, Cliff's delta, Fisher, gels d'environnement
          ┌──────────────┴──────────────┐
          ▼                             ▼
  analyzer/rules.py              analyzer/llm.py  ── prompts/{naive,guided}.md
  (détecteur SANS IA,            (Ollama llama3.1:8b, sortie JSON forcée
   référence)                     par schéma, journal logs/prompt_journal.jsonl)
          │                             │
          │                     analyzer/checks.py (nombres faux, endpoints inventés)
          └──────────────┬──────────────┘
                         ▼
   analyze.py → reports/<scénario>/report.{md,html}, analysis.json, validation.csv
   evaluate.py → reports/evaluation/evaluation.{md,json} (vs vérité terrain)
   .github/workflows/perf-gate.yml → porte de régression en CI
```

**Choix d'architecture : un agent unique, sans framework.** La tâche est une transformation
« tableau de chiffres → verdict structuré » en un seul appel. Un système multi-agents ajouterait du coût et
de la latence (déjà ~2-3 min par appel sur la machine de test) sans bénéfice mesurable. Le contrôle qualité
est fait par du code déterministe (`checks.py`, `rules.py`) plutôt que par un second agent : un vérificateur
LLM pourrait lui-même halluciner.

**Le LLM ne calcule rien.** Percentiles et tests statistiques sont calculés par pandas/scipy. Le LLM
interprète, explique et propose des causes. Chaque nombre qu'il recopie est vérifié.

## Système sous test

API e-commerce FastAPI + SQLite (`sut/app.py`), 5 endpoints. Chaque requête SQL ajoute 2 ms de latence
simulée (aller-retour vers une base distante). La v2 active des défauts connus (`sut/scenarios.py`) :

| Scénario | Changement en v2 | Vérité terrain |
|---|---|---|
| `baseline` | aucun (contrôle des fausses alertes) | tout stable |
| `slow-endpoint` | `GET /products/{id}` recalcule la note + appel synchrone (~+55 ms) | régression |
| `n-plus-one` | `GET /orders` fait une requête par commande | régression |
| `errors` | `POST /checkout` échoue ~8 % du temps (HTTP 500) | régression |
| `improvement` | `GET /search` utilise un index en mémoire | amélioration |
| `mixed` | N+1 + erreurs + index | 2 régressions + 1 amélioration |

## Installation

Prérequis : Python 3.11+ (3.13 utilisé ; voir « Limites » pour la raison), [Ollama](https://ollama.com)
avec le modèle `llama3.1:8b`.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
ollama pull llama3.1:8b
```

## Reproduire la démonstration

```powershell
# 1. Tests unitaires de l'analyseur (sans LLM)
.\.venv\Scripts\python -m pytest -q

# 2. Campagne de charge : 6 scénarios × (v1, v2) × 30 s  (~7 min)
#    Ne rien lancer d'autre pendant ce temps (voir « Leçon : environnement de mesure »).
.\.venv\Scripts\python scripts\run_load.py

# 3. Analyse d'un scénario avec l'IA → reports\mixed\report.html
.\.venv\Scripts\python analyze.py results\mixed\v1.jtl.csv results\mixed\v2.jtl.csv

# 4. Même analyse sans IA, en mode CI (code 1 si régression, 2 si mesure non fiable)
.\.venv\Scripts\python analyze.py results\mixed\v1.jtl.csv results\mixed\v2.jtl.csv --no-llm --fail-on-regression

# 5. Évaluation complète contre la vérité terrain (~50 min sur RTX 2050 ; reprise automatique)
.\.venv\Scripts\python evaluate.py
```

L'analyseur accepte aussi de vrais fichiers JTL CSV produits par JMeter (colonnes `timeStamp`, `elapsed`,
`label`, `success`).

## Évaluation

Métriques calculées par `evaluate.py` sur 30 décisions (6 scénarios × 5 endpoints) :

- **précision / rappel / F1** sur la classe « régression », exactitude 3 classes, fausses alertes ;
- **exactitude des nombres** recopiés par le LLM (p95 et taux d'erreurs, tolérance 1 %) ;
- **endpoints inventés / oubliés** ;
- **stabilité** : même entrée, température 0.7, 3 graines ;
- **coût** : durée et tokens par appel.

Trois détecteurs sont comparés : `rules` (sans IA), `llm_naive` (chiffres bruts, consigne minimale) et
`llm_guided` (tests statistiques fournis + critères de décision).

Résultats : voir [`reports/evaluation/evaluation.md`](reports/evaluation/evaluation.md) et la synthèse
ci-dessous.

| Détecteur | Exactitude | Précision régr. | Rappel régr. | Fausses alertes | Nombres justes | Durée médiane |
|---|---|---|---|---|---|---|
| Règles (sans IA) | **100 %** | 100 % | 100 % | 0 | – | < 1 s |
| LLM, prompt naive | 80 % | 50 % | 100 % | 5 | 115/120 | 169 s |
| LLM, prompt guided | 73 % | 42 % | 100 % | 8 | 104/120 | 223 s |

- Le LLM ne rate aucune régression réelle mais produit beaucoup de fausses alertes.
- Le prompt guidé (plus long, avec tests statistiques) fait **moins bien** que le prompt naïf avec ce modèle 8B.
- Stabilité (guided, T=0.7, 3 exécutions sur `mixed`) : 4/5 endpoints unanimes.
- Mesures prises pendant que le LLM tournait (archivées dans `results-contamines/`) : exactitude des règles 50 %.

**Conclusion : les statistiques décident, l'IA explique, l'humain valide.**

## Validation humaine

Chaque `reports/<scénario>/validation.csv` liste, par endpoint, le verdict des règles et de l'IA, avec des
colonnes vides `verdict_humain` et `goulot_ia_correct` à remplir par les étudiants.

## Journal de prompts

- [`PROMPT_LOG.md`](PROMPT_LOG.md) : versions des prompts, raisons des changements, erreurs observées.
- `logs/prompt_journal.jsonl` : chaque appel réel (prompt système, données envoyées, réponse brute, durée,
  tokens), écrit automatiquement.

## Limites connues

- **Python 3.10 sous Windows** : `time.sleep(0.002)` dure ~15 ms (résolution du timer), ce qui fausse la
  latence simulée. Python 3.11+ utilise un timer haute résolution.
- **Environnement de mesure** : un test de charge lancé pendant que le LLM tourne a produit des gels de
  15 s et 6 fausses régressions avec le détecteur à règles (exactitude 73 % au lieu de 97 %). `environment_warnings` détecte maintenant ces gels (code de sortie 2).
- **Règles** : seuils fixés avant l'expérience et non ajustés ensuite. Le critère « p95 ≥ 15 % » rate une
  amélioration réelle de la médiane (-30 %) quand la queue de distribution est bruitée.
- **Matériel** : RTX 2050 (4 Go) ; le modèle 8B tourne à ~60 % sur CPU, soit 2 à 3 minutes par analyse.
- **CI** : les runners partagés sont bruités ; seules des régressions marquées (> +50 %) sont fiables en CI.
