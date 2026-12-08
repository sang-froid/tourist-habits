"""Règles d'association X → Y tirées des itemsets fréquents."""
from itertools import combinations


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
