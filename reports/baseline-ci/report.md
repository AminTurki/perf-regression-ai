# Rapport de performance : baseline

## Vue globale

| | v1 | v2 |
|---|---|---|
| Requêtes | 1391 | 1394 |
| Débit (req/s) | 47.4 | 46.96 |
| p50 (ms) | 10.2 | 10.4 |
| p95 (ms) | 24.2 | 26.9 |
| p99 (ms) | 35.5 | 164.9 |
| Erreurs (%) | 0.22 | 0.07 |

## Comparaison par endpoint (calculée par pandas/scipy)

| Endpoint | p95 v1 | p95 v2 | Δ p95 | Cliff d | MW p | Erreurs v1 | Erreurs v2 | Fisher p | Règles |
|---|---|---|---|---|---|---|---|---|---|
| `GET /orders` | 18.8 | 17.9 | -4.8 % | 0.143 | 0.0185123 | 0 % | 0 % | 1 | ⚪ stable |
| `GET /products` | 18.9 | 23.3 | 23.3 % | 0.088 | 0.0372671 | 0 % | 0 % | 1 | ⚪ stable |
| `GET /products/{id}` | 20.2 | 18.3 | -9.4 % | 0.122 | 0.00391413 | 0 % | 0 % | 1 | ⚪ stable |
| `GET /search` | 26.5 | 24.6 | -7.2 % | 0.068 | 0.26263 | 0 % | 0 % | 1 | ⚪ stable |
| `POST /checkout` | 28.7 | 43.9 | 53 % | 0.19 | 1.0e-04 | 1.03 % | 0.37 % | 0.624616 | ⚪ stable |

_Analyse IA désactivée (--no-llm)._
