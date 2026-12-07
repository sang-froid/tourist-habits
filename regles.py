"""Règles d'association calculées à partir des itemsets fermés de dCharm."""
import csv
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


def association_rules(freq, n, min_conf=0.0, min_lift=0.0):
    rules = []
    for z, sz in freq.items():
        items = sorted(z)
        for k in range(1, len(items)):
            for x in combinations(items, k):
                x = frozenset(x)
                y = z - x
                conf = sz / freq[x]
                lift = conf / (freq[y] / n)
                if conf >= min_conf and lift >= min_lift:
                    rules.append({"x": tuple(sorted(x)), "y": tuple(sorted(y)), "support": sz,
                                  "support_pct": 100 * sz / n, "confiance": conf, "lift": lift})
    rules.sort(key=lambda r: (-r["lift"], -r["support"], r["x"], r["y"]))
    return rules


def read_alphabet(path):
    """{code: ligne du CSV}. Sans colonne « lieu », le nom est pris dans la 2e colonne."""
    with open(path, encoding="utf-8-sig") as f:
        lecteur = csv.DictReader(f)
        cols = lecteur.fieldnames or []
        out = {}
        for r in lecteur:
            if "lieu" not in r and len(cols) > 1:
                r["lieu"] = r[cols[1]]
            out[int(r["code"])] = r
        return out
