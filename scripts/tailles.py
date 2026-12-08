"""Taille moyenne des tidsets t(XY) d'Eclat et des diffsets d(XY) de dEclat, sur toutes les paires candidates."""
import math
import os

from scripts.bench import JEUX
from miners import declat, read_db, vertical

SUPPORTS = {"indonesie": 0.01, "chess": 0.7, "mushroom": 0.2, "retail": 0.005, "T10I4D100K": 0.005}


def tailles(db, minsup):
    acc = {"paires": 0, "t": 0, "d": 0, "gardes_t": 0, "gardes_d": 0}

    def eclat(classe):
        for i, (X, tX) in enumerate(classe):
            nouvelle = []
            for Y, tY in classe[i + 1:]:
                t = tX & tY
                acc["paires"] += 1
                acc["t"] += len(t)
                if len(t) >= minsup:
                    nouvelle.append((X | Y, t))
            acc["gardes_t"] += len(nouvelle)
            if nouvelle:
                eclat(nouvelle)

    def declat_(classe, tidsets):
        for i, (X, eX, sX) in enumerate(classe):
            nouvelle = []
            for Y, eY, sY in classe[i + 1:]:
                d = eX - eY if tidsets else eY - eX
                acc["d"] += len(d)
                if sX - len(d) >= minsup:
                    nouvelle.append((X | Y, d, sX - len(d)))
            acc["gardes_d"] += len(nouvelle)
            if nouvelle:
                declat_(nouvelle, False)

    items = {i: t for i, t in vertical(db).items() if len(t) >= minsup}
    eclat(sorted(((frozenset([i]), t) for i, t in items.items()), key=lambda m: len(m[1])))
    declat_(sorted(((frozenset([i]), t, len(t)) for i, t in items.items()), key=lambda m: m[2]), True)
    assert acc["gardes_t"] == acc["gardes_d"]
    return acc["paires"], acc["t"] / acc["paires"], acc["d"] / acc["paires"], len(items) + acc["gardes_t"]


if __name__ == "__main__":
    print("| Jeu (support) | Paires calculées | t(XY) moyen (Eclat) | d(XY) moyen (dEclat) | d / t |")
    print("|---|---:|---:|---:|---:|")
    for jeu, s in SUPPORTS.items():
        path = JEUX[jeu][0]
        if not os.path.exists(path):
            print(f"{jeu} : {path} absent, ignoré (voir l'en-tête de scripts/bench.py)")
            continue
        db = read_db(path)
        minsup = max(1, math.ceil(s * len(db) - 1e-9))
        paires, t, d, n = tailles(db, minsup)
        assert n == len(declat(db, minsup)), jeu
        print(f"| {jeu} ({100 * s:g} %) | {paires} | {t:.0f} | {d:.0f} | {d / t:.2f} |")
