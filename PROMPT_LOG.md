# Journal de prompts

Le journal **brut** de chaque appel est écrit automatiquement dans `logs/prompt_journal.jsonl`
(horodatage, modèle, version du prompt, température, graine, prompt système, données envoyées, réponse brute,
durée, tokens, erreur de parsing éventuelle). Ce fichier résume les versions et les décisions.

Modèle : `llama3.1:8b` via Ollama (local), sortie contrainte par le schéma JSON `RESPONSE_SCHEMA`
(`analyzer/llm.py`).

## Structure commune à toutes les versions

- **Message système** : le fichier `prompts/<version>.md`.
- **Message utilisateur** : « Voici les résultats du test de charge (v1 = référence, v2 = nouvelle
  version). Temps en millisecondes. » suivi d'un bloc JSON : `global_v1`, `global_v2`, puis une entrée par
  endpoint.
- **Schéma de sortie** imposé par Ollama (`format`) : `overall_verdict`, `endpoints[]` (statut, métrique,
  sévérité, p95 et taux d'erreurs recopiés, justification), `bottlenecks[]` (endpoint, preuve, cause
  probable), `summary`.

Pourquoi recopier les p95 et taux d'erreurs dans la réponse ? Pour **mesurer les hallucinations
numériques** : chaque nombre est comparé à la valeur calculée par pandas (`analyzer/checks.py`).

## v0 : exploration (`guided`, num_ctx 8192)

- Premier appel réel sur `slow-endpoint`.
- Observé : bonne détection de la vraie régression (`GET /products/{id}`, +377 %), mais **2 fausses
  alertes** :
  - `GET /products` : p95 +34 % avec p < 0.01, alors que Cliff's delta = −0.30 (la médiane est en réalité
    plus rapide). L'IA a retenu la p-value et ignoré la taille d'effet.
  - `GET /search` : p95 +109 % mais Cliff's delta = −0.12 et p = 0.04 ; c'est la queue de distribution
    qui bouge, pas la distribution.
- Nombres : 18/20 justes ; un taux d'erreurs inventé (0.14 % au lieu de 0 %, c'était le taux global).
- Cause inventée : « requêtes N+1 » pour `/products/{id}` (la vraie cause est un recalcul + appel
  synchrone). Le prompt demande depuis de présenter la cause comme une hypothèse.
- Coût : 203 s, 2 010 tokens en entrée, 879 en sortie. 64 % du modèle tournait sur CPU (4 Go de VRAM).
- Décision : `num_ctx` réduit à 4096 (le prompt fait ~2 000 tokens) → 160 s.

## `naive` : consigne minimale

Fichier : `prompts/naive.md`. Données : percentiles, taux d'erreurs, débit et volumes, **sans** tests
statistiques. Sert de référence pour mesurer l'apport du prompt engineering.

Observé dès le premier essai (`baseline`, aucun changement de code) : `POST /checkout` déclaré en
régression alors que son taux d'erreurs **baisse** (1.06 % → 0.36 %).

## `guided` : critères de décision explicites

Fichier : `prompts/guided.md`. Ajouts par rapport à `naive` :

1. Les tests statistiques sont fournis (Mann-Whitney, Cliff's delta, Fisher) avec leur interprétation.
2. Ordre de grandeur du bruit : « deux exécutions d'un même code varient de 10 à 20 % sur le p95 ».
3. Avertissement explicite : avec beaucoup de requêtes, une p-value minuscule ne suffit pas ; exiger
   p-value + effet moyen + changement de p95 notable.
4. Une baisse de latence est une amélioration, pas une régression.
5. « Ne recalcule rien et n'invente aucun nombre », cause présentée comme hypothèse.

Volontairement, les **seuils numériques exacts** du détecteur à règles ne sont pas donnés au LLM :
sinon on mesurerait seulement sa capacité à appliquer une règle, pas son jugement.

## Résultats par version

Voir `reports/evaluation/evaluation.md` (généré par `evaluate.py`).

| Prompt | Exactitude | Précision régr. | Fausses alertes | Nombres justes | Tokens moyens | Durée médiane |
|---|---|---|---|---|---|---|
| naive | 80 % | 50 % | 5 | 115/120 | 1 952 | 169 s |
| guided | 73 % | 42 % | 8 | 104/120 | 2 942 | 223 s |

**Constat :** le prompt `guided` fait moins bien que `naive`. Hypothèse : avec ~50 % de tokens en plus
(tests statistiques, consignes), le modèle 8B mélange les colonnes (nombres mal recopiés) et réagit aux
p-values minuscules malgré la consigne. Pistes non testées faute de temps : un prompt guidé plus court qui
ne donne que Cliff's delta, ou un modèle plus grand.

Exemples d'erreurs : voir `reports/evaluation/evaluation.md` (verdicts par scénario) et
`presentation/deck_data.json` (`llm_examples`).
