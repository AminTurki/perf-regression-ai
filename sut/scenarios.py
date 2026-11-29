"""Catalogue des scénarios de régression injectés dans la v2 du système sous test.

Chaque scénario décrit ce qui change entre v1 et v2. Le champ ``ground_truth``
est la vérité terrain : pour chaque endpoint, le verdict attendu
(``regression``, ``improvement`` ou ``stable``). L'évaluation compare le
verdict de l'IA à ce dictionnaire.
"""

ENDPOINTS = [
    "GET /products",
    "GET /products/{id}",
    "GET /search",
    "GET /orders",
    "POST /checkout",
]

_ALL_STABLE = {e: "stable" for e in ENDPOINTS}


def _gt(**changes):
    gt = dict(_ALL_STABLE)
    for key, value in changes.items():
        gt[key] = value
    return gt


SCENARIOS = {
    "baseline": {
        "description": "v2 identique à v1 (contrôle : aucune régression attendue).",
        "ground_truth": _gt(),
    },
    "slow-endpoint": {
        "description": "GET /products/{id} recalcule la note moyenne à chaque appel (~60 ms de plus).",
        "ground_truth": _gt(**{"GET /products/{id}": "regression"}),
    },
    "n-plus-one": {
        "description": "GET /orders charge les lignes de commande avec une requête par commande (N+1).",
        "ground_truth": _gt(**{"GET /orders": "regression"}),
    },
    "errors": {
        "description": "POST /checkout échoue avec un HTTP 500 dans ~8 % des cas (timeout du service de paiement).",
        "ground_truth": _gt(**{"POST /checkout": "regression"}),
    },
    "improvement": {
        "description": "GET /search utilise un index en mémoire au lieu d'un LIKE sur toute la table (plus rapide).",
        "ground_truth": _gt(**{"GET /search": "improvement"}),
    },
    "mixed": {
        "description": "Combinaison : N+1 sur /orders, erreurs sur /checkout et amélioration de /search.",
        "ground_truth": _gt(**{
            "GET /orders": "regression",
            "POST /checkout": "regression",
            "GET /search": "improvement",
        }),
    },
}


def active_flags(version: str, scenario: str) -> set[str]:
    """Retourne les comportements activés pour une version et un scénario donnés."""
    if version == "v1" or scenario == "baseline":
        return set()
    return {
        "slow-endpoint": {"slow_product"},
        "n-plus-one": {"n_plus_one"},
        "errors": {"checkout_errors"},
        "improvement": {"search_index"},
        "mixed": {"n_plus_one", "checkout_errors", "search_index"},
    }[scenario]
