"""Choix du prétraitement et solidité des règles : écrit results/analyse/robustesse.json.

1. Écart maximal entre deux visites d'un même séjour (MAX_GAP = 0 à 3 mois) : nombre de séjours,
   motif de 3 lieux le plus fréquent, lift des couples de lieux cités dans le rapport.
2. Mode de voyage : part des séjours qui n'en ont qu'un.
3. Règles des recommandations : test exact de Fisher unilatéral (le conséquent est-il plus fréquent
   avec l'antécédent que sans ?).

Usage : python -m scripts.robustesse
"""
import json
import math
import zipfile
from collections import Counter

import scripts.build_base as bb
from miners import read_db

BASE, OUT = "data/indonesie_lieux.txt", "results/analyse/robustesse.json"
COUPLES = {"Uluwatu, Tanah Lot": (9, 6), "Kuta Beach, Waterbom": (1, 10), "Waterbom, Tegalalang": (10, 7)}
REGLES = {
    "Australie & Océanie + Famille → Waterbom": ((34, 38), (10,)),
    "Asie + Couples → Tanah Lot + Uluwatu": ((33, 37), (6, 9)),
    "Famille → Waterbom": ((38,), (10,)),
    "Uluwatu → Tanah Lot": ((9,), (6,)),
    "Europe → Yogyakarta Palace": ((35,), (30,)),
    "Friends → Bromo": ((39,), (12,)),
    "Solo → Malioboro": ((40,), (23,)),
    "Solo → Merapi": ((40,), (24,)),
    "Monkey Forest → Merapi": ((3,), (24,)),
}


def fisher_unilateral(a, b, c, d):
    """P(X >= a) pour la table [[a, b], [c, d]] (loi hypergéométrique)."""
    n1, k, n = a + b, a + c, a + b + c + d
    total = math.comb(n, k)
    return sum(math.comb(n1, x) * math.comb(n - n1, k - x) for x in range(a, min(n1, k) + 1)) / total


def lift(db, x, y):
    n = len(db)
    sx = sum(1 for t in db if x <= t)
    sy = sum(1 for t in db if y <= t)
    sxy = sum(1 for t in db if x | y <= t)
    return sxy, (sxy * n / (sx * sy) if sx and sy else 0.0)


def base_pour(visites, code, gap):
    bb.MAX_GAP = gap
    db, modes_uniques = [], 0
    for s in bb.sejours(visites, key=lambda v: v["UserId"]):
        lieux = {code[v["AttractionId"]] for v in s}
        if len(lieux) >= 2:
            db.append(frozenset(lieux))
            modes_uniques += len({v["VisitMode"] for v in s}) == 1
    return db, modes_uniques


def main():
    with zipfile.ZipFile(bb.ZIP) as archive:
        items = bb.read_sheet(archive, "Item")
        visites = bb.read_sheet(archive, "Transaction")
    items.sort(key=lambda i: int(i["AttractionId"]))
    code = {i["AttractionId"]: k for k, i in enumerate(items, 1)}
    for v in visites:
        v["mois"] = int(v["VisitYear"]) * 12 + int(v["VisitMonth"])

    resultat = {"ecart": [], "regles": []}
    for gap in (0, 1, 2, 3):
        db, modes_uniques = base_pour(visites, code, gap)
        triplets = Counter(c for t in db for c in map(frozenset, _triplets(t)))
        (top, sup), = triplets.most_common(1)
        ligne = {"max_gap": gap, "sejours": len(db), "lieux_par_sejour": round(sum(map(len, db)) / len(db), 2),
                 "mode_unique_pct": round(100 * modes_uniques / len(db), 1),
                 "triplet": sorted(top), "triplet_support": sup,
                 "lifts": {nom: round(lift(db, {a}, {b})[1], 2) for nom, (a, b) in COUPLES.items()}}
        resultat["ecart"].append(ligne)
        print(ligne)

    db = read_db(BASE)
    n = len(db)
    for nom, (x, y) in REGLES.items():
        x, y = frozenset(x), frozenset(y)
        a = sum(1 for t in db if x | y <= t)
        sx = sum(1 for t in db if x <= t)
        sy = sum(1 for t in db if y <= t)
        p = fisher_unilateral(a, sx - a, sy - a, n - sx - sy + a)
        ligne = {"regle": nom, "sejours": a, "confiance_pct": round(100 * a / sx, 1),
                 "lift": round(a * n / (sx * sy), 2), "p_valeur": float(f"{p:.2g}")}
        resultat["regles"].append(ligne)
        print(ligne)

    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(resultat, f, ensure_ascii=False, indent=2)
    print(f"Voir {OUT}")


def _triplets(t):
    s = sorted(t)
    return [(s[i], s[j], s[k]) for i in range(len(s)) for j in range(i + 1, len(s)) for k in range(j + 1, len(s))]


if __name__ == "__main__":
    main()
