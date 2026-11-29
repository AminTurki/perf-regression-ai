# Rapport de performance : mixed

## Vue globale

| | v1 | v2 |
|---|---|---|
| Requêtes | 1388 | 1369 |
| Débit (req/s) | 46.99 | 46.13 |
| p50 (ms) | 10.6 | 10.2 |
| p95 (ms) | 25.2 | 89 |
| p99 (ms) | 43 | 139.4 |
| Erreurs (%) | 0.07 | 1.75 |

## Comparaison par endpoint (calculée par pandas/scipy)

| Endpoint | p95 v1 | p95 v2 | Δ p95 | Cliff d | MW p | Erreurs v1 | Erreurs v2 | Fisher p | Règles |
|---|---|---|---|---|---|---|---|---|---|
| `GET /orders` | 19 | 98.2 | 416.8 % | 0.976 | 8.4e-58 | 0 % | 0 % | 1 | 🔴 régression |
| `GET /products` | 19 | 19.8 | 4.2 % | -0.12 | 0.00501171 | 0 % | 0 % | 1 | ⚪ stable |
| `GET /products/{id}` | 18.6 | 19 | 2.2 % | -0.052 | 0.222658 | 0 % | 0 % | 1 | ⚪ stable |
| `GET /search` | 27.2 | 17.7 | -34.9 % | -0.869 | 6.6e-50 | 0 % | 0 % | 1 | 🟢 amélioration |
| `POST /checkout` | 36.9 | 34.2 | -7.3 % | -0.13 | 0.0113746 | 0.37 % | 9.09 % | 4.0e-07 | 🔴 régression |

## Analyse de l'IA (llama3.1:8b, prompt `naive`, 159.2 s)

**Verdict global :** regression

La nouvelle version de l'API présente des problèmes de latence pour les endpoints GET /orders et GET /products/{id}. Il est recommandé de réviser l'optimisation de la base de données.

| Endpoint | Verdict IA | Verdict règles | Sévérité | Justification |
|---|---|---|---|---|
| `GET /orders` | 🔴 régression | 🔴 régression | high | La latence de la v2 est 3 fois supérieure à celle de la v1 |
| `GET /products` | ⚪ stable | ⚪ stable | low | La latence de la v2 est similaire à celle de la v1 |
| `GET /products/{id}` | 🔴 régression ⚠️ | ⚪ stable | high | La latence de la v2 est 1.5 fois supérieure à celle de la v1 |
| `GET /search` | ⚪ stable ⚠️ | 🟢 amélioration | low | La latence de la v2 est inférieure à celle de la v1 |
| `POST /checkout` | 🔴 régression | 🔴 régression | high | La latence de la v2 est inférieure à celle de la v1, mais le taux d'erreur est élevé |

### Goulots d'étranglement (hypothèses de l'IA)

- **`GET /orders`** : La latence de la v2 est 3 fois supérieure à celle de la v1 Cause probable : Optimisation de la base de données

### Vérification automatique de la réponse de l'IA

- Nombres recopiés corrects : 18/20
- Endpoints inventés : aucun
- Endpoints oubliés : aucun
  - `GET /orders` v1_p95_ms : l'IA dit 25.2, la vraie valeur est 19.0
  - `GET /orders` v2_p95_ms : l'IA dit 89.0, la vraie valeur est 98.2

> Les conclusions de l'IA sont des propositions : elles doivent être validées par un humain (fichier `validation.csv`).
