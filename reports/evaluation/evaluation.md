# Évaluation de l'IA : llama3.1:8b

Scénarios : baseline, slow-endpoint, n-plus-one, errors, improvement, mixed (30 décisions endpoint).

## Détection des régressions

| Détecteur | Exactitude | Précision régr. | Rappel régr. | F1 régr. | Fausses alertes (stable) | Scénarios 100 % justes |
|---|---|---|---|---|---|---|
| rules | 100% | 100% | 100% | 1.00 | 0 | 6/6 |
| llm_naive | 80% | 50% | 100% | 0.67 | 5 | 2/6 |
| llm_guided | 73% | 42% | 100% | 0.59 | 8 | 1/6 |

## Qualité des réponses du LLM

| Prompt | JSON valide | Nombres recopiés justes | Endpoints inventés | Endpoints oubliés | Durée médiane | Tokens moyens |
|---|---|---|---|---|---|---|
| naive | 100% | 115/120 | 0 | 0 | 169.4 s | 1952 |
| guided | 100% | 104/120 | 0 | 0 | 222.6 s | 2942 |

## Verdicts par scénario

| Scénario | Endpoint | Vérité | rules | llm_naive | llm_guided |
|---|---|---|---|---|---|
| baseline | `GET /products` | stable | stable | **regression** ✗ | **regression** ✗ |
| baseline | `GET /products/{id}` | stable | stable | stable | stable |
| baseline | `GET /search` | stable | stable | stable | stable |
| baseline | `GET /orders` | stable | stable | stable | stable |
| baseline | `POST /checkout` | stable | stable | **regression** ✗ | **regression** ✗ |
| slow-endpoint | `GET /products` | stable | stable | stable | stable |
| slow-endpoint | `GET /products/{id}` | regression | regression | regression | regression |
| slow-endpoint | `GET /search` | stable | stable | stable | **improvement** ✗ |
| slow-endpoint | `GET /orders` | stable | stable | stable | **regression** ✗ |
| slow-endpoint | `POST /checkout` | stable | stable | stable | **regression** ✗ |
| n-plus-one | `GET /products` | stable | stable | stable | stable |
| n-plus-one | `GET /products/{id}` | stable | stable | stable | stable |
| n-plus-one | `GET /search` | stable | stable | stable | stable |
| n-plus-one | `GET /orders` | regression | regression | regression | regression |
| n-plus-one | `POST /checkout` | stable | stable | **regression** ✗ | **regression** ✗ |
| errors | `GET /products` | stable | stable | stable | stable |
| errors | `GET /products/{id}` | stable | stable | stable | stable |
| errors | `GET /search` | stable | stable | stable | **regression** ✗ |
| errors | `GET /orders` | stable | stable | stable | stable |
| errors | `POST /checkout` | regression | regression | regression | regression |
| improvement | `GET /products` | stable | stable | stable | **regression** ✗ |
| improvement | `GET /products/{id}` | stable | stable | stable | stable |
| improvement | `GET /search` | improvement | improvement | improvement | improvement |
| improvement | `GET /orders` | stable | stable | stable | stable |
| improvement | `POST /checkout` | stable | stable | **regression** ✗ | stable |
| mixed | `GET /products` | stable | stable | stable | stable |
| mixed | `GET /products/{id}` | stable | stable | **regression** ✗ | stable |
| mixed | `GET /search` | improvement | improvement | **stable** ✗ | improvement |
| mixed | `GET /orders` | regression | regression | regression | regression |
| mixed | `POST /checkout` | regression | regression | regression | regression |

## Stabilité (prompt guided, température 0.7)

| Scénario | Exécutions | Endpoints unanimes | Exactitude par exécution |
|---|---|---|---|
| mixed | 3 | 4/5 | 100%, 100%, 80% |
