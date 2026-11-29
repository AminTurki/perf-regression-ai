# Évaluation de l'IA : llama3.1:8b

Scénarios : baseline, slow-endpoint, n-plus-one, errors, improvement, mixed (30 décisions endpoint).

## Détection des régressions

| Détecteur | Exactitude | Précision régr. | Rappel régr. | F1 régr. | Fausses alertes (stable) | Scénarios 100 % justes |
|---|---|---|---|---|---|---|
| rules | 50% | 43% | 60% | 0.50 | 12 | 1/6 |
| llm_naive | 70% | 38% | 100% | 0.56 | 7 | 0/6 |
| llm_guided | 60% | 36% | 100% | 0.53 | 11 | 0/6 |

## Qualité des réponses du LLM

| Prompt | JSON valide | Nombres recopiés justes | Endpoints inventés | Endpoints oubliés | Durée moyenne | Tokens moyens |
|---|---|---|---|---|---|---|
| naive | 100% | 46/120 | 0 | 0 | 194.2 s | 2008 |
| guided | 100% | 44/120 | 0 | 0 | 227.3 s | 2868 |

## Verdicts par scénario

| Scénario | Endpoint | Vérité | rules | llm_naive | llm_guided |
|---|---|---|---|---|---|
| baseline | `GET /products` | stable | stable | stable | **regression** ✗ |
| baseline | `GET /products/{id}` | stable | stable | stable | **improvement** ✗ |
| baseline | `GET /search` | stable | stable | stable | stable |
| baseline | `GET /orders` | stable | stable | stable | stable |
| baseline | `POST /checkout` | stable | stable | **regression** ✗ | **regression** ✗ |
| slow-endpoint | `GET /products` | stable | **improvement** ✗ | stable | **regression** ✗ |
| slow-endpoint | `GET /products/{id}` | regression | regression | regression | regression |
| slow-endpoint | `GET /search` | stable | **improvement** ✗ | **regression** ✗ | **regression** ✗ |
| slow-endpoint | `GET /orders` | stable | stable | stable | stable |
| slow-endpoint | `POST /checkout` | stable | stable | stable | stable |
| n-plus-one | `GET /products` | stable | **improvement** ✗ | stable | stable |
| n-plus-one | `GET /products/{id}` | stable | **improvement** ✗ | stable | **improvement** ✗ |
| n-plus-one | `GET /search` | stable | **improvement** ✗ | **regression** ✗ | **regression** ✗ |
| n-plus-one | `GET /orders` | regression | **stable** ✗ | regression | regression |
| n-plus-one | `POST /checkout` | stable | **improvement** ✗ | stable | stable |
| errors | `GET /products` | stable | **regression** ✗ | stable | **regression** ✗ |
| errors | `GET /products/{id}` | stable | **regression** ✗ | stable | **regression** ✗ |
| errors | `GET /search` | stable | **regression** ✗ | **regression** ✗ | stable |
| errors | `GET /orders` | stable | **regression** ✗ | **regression** ✗ | stable |
| errors | `POST /checkout` | regression | regression | regression | regression |
| improvement | `GET /products` | stable | stable | stable | stable |
| improvement | `GET /products/{id}` | stable | stable | stable | stable |
| improvement | `GET /search` | improvement | **stable** ✗ | **regression** ✗ | improvement |
| improvement | `GET /orders` | stable | stable | **regression** ✗ | **regression** ✗ |
| improvement | `POST /checkout` | stable | stable | **regression** ✗ | **regression** ✗ |
| mixed | `GET /products` | stable | **improvement** ✗ | stable | stable |
| mixed | `GET /products/{id}` | stable | **improvement** ✗ | stable | stable |
| mixed | `GET /search` | improvement | improvement | **stable** ✗ | **stable** ✗ |
| mixed | `GET /orders` | regression | **stable** ✗ | regression | regression |
| mixed | `POST /checkout` | regression | regression | regression | regression |
