# Rapport de performance : slow-endpoint

## Vue globale

| | v1 | v2 |
|---|---|---|
| Requêtes | 1392 | 1331 |
| Débit (req/s) | 47.21 | 44.93 |
| p50 (ms) | 10.9 | 17.1 |
| p95 (ms) | 26.7 | 78.2 |
| p99 (ms) | 45.9 | 113.9 |
| Erreurs (%) | 0.14 | 0.08 |

## Comparaison par endpoint (calculée par pandas/scipy)

| Endpoint | p95 v1 | p95 v2 | Δ p95 | Cliff d | MW p | Erreurs v1 | Erreurs v2 | Fisher p | Règles |
|---|---|---|---|---|---|---|---|---|---|
| `GET /orders` | 26.1 | 20.7 | -20.7 % | -0.326 | 1.3e-07 | 0 % | 0 % | 1 | ⚪ stable |
| `GET /products` | 21 | 28.2 | 34.3 % | -0.298 | 6.1e-12 | 0 % | 0 % | 1 | ⚪ stable |
| `GET /products/{id}` | 18.6 | 88.7 | 376.9 % | 0.994 | 2.9e-119 | 0 % | 0 % | 1 | 🔴 régression |
| `GET /search` | 27 | 56.4 | 108.9 % | -0.124 | 0.0412215 | 0 % | 0 % | 1 | ⚪ stable |
| `POST /checkout` | 35.4 | 52.6 | 48.6 % | -0.05 | 0.307294 | 0.69 % | 0.36 % | 1 | ⚪ stable |

## Analyse de l'IA (llama3.1:8b, prompt `guided`, 203.3 s)

**Verdict global :** regression

La nouvelle version de l'API web a entraîné une augmentation de la latence pour plusieurs endpoints. Les endpoints GET /products/{id} et GET /search sont les plus impactés. Il est probable que les requêtes N+1 et les appels externes synchrones soient la cause de cette latence. Il est recommandé de réviser les performances de ces endpoints et de prendre des mesures pour les améliorer.

| Endpoint | Verdict IA | Verdict règles | Sévérité | Justification |
|---|---|---|---|---|
| `GET /orders` | ⚪ stable | ⚪ stable | low | La latence a baissé de 20,7% mais c'est dans la plage du bruit. |
| `GET /products` | 🔴 régression ⚠️ | ⚪ stable | medium | La latence a augmenté de 34,3% et le test de Mann-Whitney est significatif. |
| `GET /products/{id}` | 🔴 régression | 🔴 régression | high | La latence a augmenté de 376,9% et le test de Mann-Whitney est très significatif. |
| `GET /search` | 🔴 régression ⚠️ | ⚪ stable | high | La latence a augmenté de 108,9% et le test de Mann-Whitney est significatif. |
| `POST /checkout` | ⚪ stable | ⚪ stable | low | La latence a augmenté de 48,6% mais c'est dans la plage du bruit. |

### Goulots d'étranglement (hypothèses de l'IA)

- **`GET /products/{id}`** : La latence a augmenté de 376,9% et le test de Mann-Whitney est très significatif. Il est probable que les requêtes N+1 soient la cause de cette latence. Cause probable : Requêtes N+1
- **`GET /search`** : La latence a augmenté de 108,9% et le test de Mann-Whitney est significatif. Il est probable que les appels externes synchrones soient la cause de cette latence. Cause probable : Appels externes synchrones

### Vérification automatique de la réponse de l'IA

- Nombres recopiés corrects : 18/20
- Endpoints inventés : aucun
- Endpoints oubliés : aucun
  - `GET /orders` v1_p95_ms : l'IA dit 26.7, la vraie valeur est 26.1
  - `GET /orders` v1_error_rate_pct : l'IA dit 0.14, la vraie valeur est 0.0

> Les conclusions de l'IA sont des propositions : elles doivent être validées par un humain (fichier `validation.csv`).
