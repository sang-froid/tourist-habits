"""Familles d'itemsets : passer des fermés aux fréquents, et des fréquents aux fermés et aux maximaux."""
from itertools import combinations


def expand_closed(closed):
    """Retrouve tous les fréquents : le support d'un itemset est le plus grand support de ses sur-ensembles fermés."""
    freq = {}
    for c, s in closed.items():
        items = sorted(c)
        for k in range(1, len(items) + 1):
            for sub in combinations(items, k):
                sub = frozenset(sub)
                if freq.get(sub, 0) < s:
                    freq[sub] = s
    return freq


def fermes_et_maximaux(freq):
    """Un fréquent est fermé si aucun sur-ensemble direct n'a le même support, maximal s'il n'en a aucun de fréquent."""
    pas_ferme, pas_maximal = set(), set()
    for z, s in freq.items():
        if len(z) < 2:
            continue
        for i in z:
            x = z - {i}
            pas_maximal.add(x)
            if freq[x] == s:
                pas_ferme.add(x)
    return ({x: s for x, s in freq.items() if x not in pas_ferme},
            {x: s for x, s in freq.items() if x not in pas_maximal})


def familles(found, algo):
    if algo == "dcharm":
        if sum(2 ** len(x) for x in found) > 500_000:
            return {"fermes": found}
        freq = expand_closed(found)
    else:
        freq = found
    fermes, maximaux = fermes_et_maximaux(freq)
    return {"frequents": freq, "fermes": fermes, "maximaux": maximaux}
