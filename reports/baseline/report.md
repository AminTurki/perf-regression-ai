# Rapport de performance : baseline

## Vue globale

| | v1 | v2 |
|---|---|---|
| Requêtes | 1401 | 1399 |
| Débit (req/s) | 47.5 | 47.22 |
| p50 (ms) | 11 | 10.7 |
| p95 (ms) | 28.8 | 26.1 |
| p99 (ms) | 61.5 | 144.9 |
| Erreurs (%) | 0.21 | 0.07 |

## Comparaison par endpoint (calculée par pandas/scipy)

| Endpoint | p95 v1 | p95 v2 | Δ p95 | Cliff d | MW p | Erreurs v1 | Erreurs v2 | Fisher p | Règles |
|---|---|---|---|---|---|---|---|---|---|
| `GET /orders` | 21.8 | 18.7 | -14.2 % | -0.041 | 0.49745 | 0 % | 0 % | 1 | ⚪ stable |
| `GET /products` | 23.2 | 24.6 | 6 % | -0.014 | 0.733561 | 0 % | 0 % | 1 | ⚪ stable |
| `GET /products/{id}` | 22.1 | 19.3 | -12.7 % | -0.101 | 0.0218654 | 0 % | 0 % | 1 | ⚪ stable |
| `GET /search` | 29.6 | 30.1 | 1.7 % | -0.091 | 0.123402 | 0 % | 0 % | 1 | ⚪ stable |
| `POST /checkout` | 36.2 | 36.7 | 1.4 % | -0.049 | 0.317969 | 1.06 % | 0.36 % | 0.623845 | ⚪ stable |

_Analyse IA désactivée (--no-llm)._
