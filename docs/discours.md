# Discours de la présentation (binôme)

Durée visée : ~12 min de présentation + 2 à 3 min de démonstration. Personne A : slides 1-5, 10, 11. Personne B : slides 6-9, 12, 13. Slide 14 à deux.

## Slide 1 — Titre

[Personne A — 30 s]
Bonjour à tous. Nous allons vous présenter notre projet de test logiciel assisté par l'IA, le sujet 11 : l'analyse des résultats de performance et la détection de régressions.
L'idée est simple : quand on sort une nouvelle version d'une application, est-ce qu'elle est plus lente que l'ancienne ? Et surtout, est-ce qu'une intelligence artificielle peut répondre à cette question de façon fiable ?
Je vais présenter le problème et notre architecture, puis [Personne B] présentera les mesures, l'analyse et les résultats.

## Slide 2 — Le problème

[Personne A — 1 min]
Voici le cœur du problème. Ce graphique montre le 95ᵉ percentile des temps de réponse, endpoint par endpoint, pour deux versions de notre application.
Sur /orders, la v2 est 5,2 fois plus lente : c'est une vraie régression, que nous avons introduite exprès.
Mais attention : dans un autre scénario, où le code est strictement identique entre v1 et v2, /checkout montre quand même un p95 en hausse de 53 %. Ce n'est pas une régression, c'est du bruit de mesure.
Toute la difficulté est là : distinguer une vraie dégradation d'une variation normale. Notre question était donc : une IA sait-elle faire cette différence, et surtout, peut-on le prouver avec des chiffres ?

## Slide 3 — Notre démarche

[Personne A — 45 s]
Notre démarche suit le cycle demandé par le sujet, en trois temps.
Un : mesurer. On lance un test de charge avec Locust sur la version 1, puis sur la version 2, et on enregistre chaque requête.
Deux : analyser. pandas et scipy calculent les percentiles et les tests statistiques, puis le modèle de langage interprète ces chiffres et rédige le rapport.
Trois : évaluer. Comme nous connaissons la bonne réponse, nous pouvons noter l'IA de façon objective.
Un principe a guidé tout le projet : le LLM ne calcule rien. Les modèles de langage sont mauvais en arithmétique, donc tous les chiffres viennent de pandas, et chaque nombre que l'IA recopie est vérifié.

## Slide 4 — Architecture

[Personne A — 1 min 15]
Voici l'architecture. En haut, la chaîne de mesure : notre API en version 1 et 2, Locust qui la charge, les résultats au format JTL, le format de JMeter, et pandas qui calcule les métriques.
Ensuite, deux détecteurs travaillent sur les mêmes chiffres. À gauche, un détecteur à règles, sans aucune IA, qui nous sert de référence. À droite, le LLM, llama 3.1 8B, qui tourne en local avec Ollama. Sa réponse est forcée dans un schéma JSON.
La réponse de l'IA passe ensuite par une vérification automatique, puis produit un rapport HTML et une feuille de validation que l'humain doit remplir.
Le sujet nous laissait libres sur l'architecture : nous avons choisi un seul agent, sans framework. La tâche tient en un appel, et nous préférons contrôler l'IA avec du code plutôt qu'avec un deuxième LLM qui pourrait lui aussi se tromper.

## Slide 5 — Système sous test

[Personne A — 1 min]
Pour pouvoir évaluer l'IA, il nous fallait un système dont on connaît les défauts. Nous avons donc écrit une petite API e-commerce avec FastAPI et SQLite : cinq endpoints, vingt mille produits. Chaque requête SQL ajoute deux millisecondes, pour simuler une vraie base de données distante.
La version 2 active des défauts selon six scénarios. Baseline : rien ne change, c'est notre contrôle pour compter les fausses alertes. Slow-endpoint : un endpoint devient lent. N-plus-one : le fameux problème des requêtes N+1. Errors : le paiement échoue dans 8 % des cas. Improvement : au contraire, une recherche devient plus rapide. Et mixed : un mélange.
Pour chaque scénario et chaque endpoint, nous connaissons la bonne réponse. C'est notre vérité terrain.
Je laisse maintenant la parole à [Personne B] pour la partie mesure et analyse.

## Slide 6 — Mesure (Locust)

[Personne B — 1 min]
Merci. Pour la mesure, nous utilisons Locust : vingt utilisateurs simultanés pendant trente secondes, ce qui donne environ mille quatre cents requêtes par exécution.
Nous avons ajouté un hook dans Locust pour enregistrer chaque requête au format JTL, le format CSV de JMeter. Avantage : notre analyseur fonctionne aussi avec de vrais fichiers JMeter.
À droite, vous voyez ce que cela donne pour /orders dans le scénario N+1 : en gris la version 1, centrée autour de 9,3 millisecondes ; en rouge la version 2, autour de 86,9 millisecondes. Ici, la régression saute aux yeux. Mais ce n'est pas toujours le cas.

## Slide 7 — Analyse statistique

[Personne B — 1 min 15]
Comment décider s'il y a régression ? pandas calcule les percentiles, puis nous appliquons trois tests. Mann-Whitney nous dit si la différence peut être due au hasard. Cliff's delta mesure la taille de la différence. Et le test exact de Fisher vérifie si le taux d'erreurs a vraiment augmenté.
Pourquoi la taille d'effet ? Regardez à droite : avec un code identique, le p95 de POST /checkout augmente de 53 %, et la p-value vaut 0.0001. Statistiquement, c'est « significatif ». Mais l'effet est petit, d égal 0,19 : ce n'est que du bruit. Avec mille requêtes, presque tout devient significatif.
Notre détecteur à règles exige donc trois conditions à la fois. Important : ces seuils ont été fixés avant l'expérience, et nous ne les avons jamais ajustés pour obtenir de meilleurs résultats.

## Slide 8 — Analyse par l'IA

[Personne B — 1 min 15]
Passons à l'IA. Nous utilisons llama 3.1 8B en local avec Ollama. Nous avons comparé deux prompts.
Le prompt naïf donne seulement les percentiles, les erreurs et le débit, avec une consigne minimale.
Le prompt guidé ajoute les tests statistiques avec leur interprétation, l'ordre de grandeur du bruit, l'obligation d'avoir à la fois une petite p-value et un effet moyen, l'interdiction d'inventer des nombres, et demande de présenter les causes comme des hypothèses. Par contre, nous ne lui donnons pas nos seuils exacts : sinon on testerait seulement sa capacité à appliquer une règle.
À droite, une vraie réponse du modèle. Grâce au paramètre format d'Ollama, la sortie respecte toujours notre schéma JSON, ce qui permet de la comparer automatiquement à la vérité terrain. Et regardez les chiffres : pour /orders, le modèle a recopié 25,2 et 89 millisecondes, qui sont les p95 globaux de toute l'application, et non ceux de /orders, qui sont 19 et 98,2. Le verdict est juste, mais les chiffres sont faux : c'est exactement ce que notre vérification automatique détecte.

## Slide 9 — Résultats

[Personne B — 1 min 30]
Voici les résultats, sur trente décisions : six scénarios fois cinq endpoints.
Le détecteur à règles, sans IA, obtient 100 % d'exactitude. Le LLM obtient 80 % avec le prompt naïf et 73 % avec le prompt guidé.
À gauche, la précision et le rappel sur les régressions. Le rappel du LLM est de 100 % et 100 % : il ne rate presque aucune vraie régression. Mais sa précision n'est que de 50 % et 42 % : il voit des régressions partout. Le LLM fait 5 et 8 fausses alertes sur des endpoints stables, contre 0 pour les règles.
Surprise : le prompt guidé, plus long et plus détaillé, fait moins bien que le prompt naïf. Avec plus de chiffres et de consignes, ce petit modèle de 8 milliards de paramètres se perd davantage : plus de fausses alertes et plus de nombres mal recopiés. Plus de prompt engineering n'est donc pas toujours mieux.
Côté qualité : le JSON est toujours valide grâce au schéma, mais seulement 115/120 et 104/120 nombres sont recopiés correctement. Et chaque analyse prend environ 223 secondes sur notre carte graphique de 4 Go.

## Slide 10 — Erreurs de l'IA

[Personne A — 1 min 15]
Le sujet insiste sur l'esprit critique, alors regardons les erreurs concrètes de l'IA.
Premier type : les fausses alertes. Par exemple, sur GET /products dans le scénario baseline, l'IA annonce une régression alors que l'endpoint est stable. Sa justification cite des pourcentages, mais ignore la taille d'effet.
Deuxième type : les nombres mal recopiés. On lui demande de recopier des valeurs qu'elle a sous les yeux, et elle se trompe quand même 5 fois avec le prompt naïf et 16 fois avec le prompt guidé. Sans notre vérification automatique, ces erreurs passeraient dans le rapport.
Troisième type : les causes inventées. L'IA propose des explications plausibles, comme des requêtes N+1, sur des endpoints où il n'y en a pas.
Conclusion : l'IA rédige de bons rapports lisibles, mais elle ne doit pas décider seule.

## Slide 11 — Incident de mesure

[Personne A — 1 min]
Nous voulons aussi vous montrer une erreur qui ne vient pas de l'IA, mais de nous. Pendant le projet, des tests de charge ont tourné en même temps que le LLM, qui occupe le processeur et la carte graphique.
Résultat : avec exactement les mêmes règles, l'exactitude est tombée à 50 %, avec 12 fausses alertes. La médiane de la version 1 était de 132,2 millisecondes au lieu de 10,7. Après avoir refait les mesures sur une machine au repos, nous sommes revenus à 100 %.
La leçon : un test de charge mesure aussi la machine. Nous avons ajouté une détection des gels qui déclare la mesure non fiable, avec un code de sortie 2. Mais cette détection ne repère pas encore un ralentissement continu : c'est une limite que nous assumons.

## Slide 12 — Intégration continue

[Personne B — 45 s]
Pour la reproductibilité, tout est dans un dépôt Git avec un README. Neuf tests unitaires vérifient la partie déterministe : lecture des fichiers, statistiques, règles et vérification de l'IA.
Nous avons aussi une porte de performance en intégration continue avec GitHub Actions. Sur la capture, vous voyez les vraies sorties : la baseline passe avec le code 0, le scénario avec régressions est bloqué avec le code 1. Le code 2 signifie que la mesure n'est pas fiable et qu'il faut relancer.
Le LLM n'est pas utilisé en CI : les runners n'ont ni GPU ni Ollama. Dans notre conception, l'IA sert au rapport, et les règles servent à la décision automatique.

## Slide 13 — Bilan

[Personne B — 1 min]
Pour conclure, notre bilan. Le coût : environ 223 secondes par analyse avec l'IA, contre moins d'une seconde pour les règles ; en échange, c'est gratuit et local.
Les limites : un modèle de 8 milliards de paramètres fait des fausses alertes et recopie mal certains nombres, et un prompt plus riche ne l'aide pas. Notre évaluation ne porte que sur six scénarios, et les runners de CI sont bruités.
L'éthique : nos données de performance ne quittent pas la machine, et selon nous une IA ne doit jamais bloquer une mise en production sans validation humaine.
Comme pistes, on pourrait tester un modèle plus grand, comparer plusieurs exécutions dans le temps, ou brancher Grafana.
Notre conclusion tient en une phrase : les statistiques décident, l'IA explique, l'humain valide.

## Slide 14 — Démonstration et questions

[Personne A puis Personne B — démonstration 2 à 3 min]
Personne A : Nous allons maintenant vous faire une courte démonstration. D'abord les tests unitaires, qui passent tous. Ensuite, un test de charge sur le scénario mixed : Locust charge la version 1, puis la version 2. Pendant ce temps, rien d'autre ne tourne sur la machine.
Personne B : Puis l'analyse. Le détecteur à règles et le LLM travaillent sur les mêmes chiffres. On ouvre le rapport HTML : le tableau calculé par pandas, le verdict de l'IA, ses hypothèses de goulots d'étranglement, et surtout la vérification automatique qui signale les nombres faux.
(Si le temps manque, ouvrir directement le rapport déjà généré dans reports/mixed/report.html.)
Personne A : Merci pour votre attention. Nous sommes prêts à répondre à vos questions.
