"""Eclat, dEclat et dEclat avec bascule tidsets/diffsets : écrit results/bench/bascule.csv.

Chaque mesure tourne dans un processus séparé, comme dans scripts/bench.py. Médiane de 3 exécutions.

Usage : python -m scripts.bascule [JEU ...]
"""
import csv
import gc
import math
import multiprocessing
import os
import statistics
import sys
import time

import miners

JEUX = {
    "chess": ("datasets/chess.dat", 0.7),
    "mushroom": ("datasets/mushroom.dat", 0.2),
    "retail": ("datasets/retail.dat", 0.001),
    "T10I4D100K": ("datasets/T10I4D100K.dat", 0.001),
    "indonesie": ("data/indonesie_lieux.txt", 0.001),
}
ALGOS = ("eclat", "declat", "declat_bascule")
REPETITIONS = 3


def _worker(algo, path, min_sup, conn):
    db = miners.read_db(path)
    minsup = max(1, math.ceil(min_sup * len(db) - 1e-9))
    gc.collect()
    t0 = time.perf_counter()
    out = getattr(miners, algo)(db, minsup)
    secs = time.perf_counter() - t0
    conn.send((len(out), hash(frozenset(out.items())), secs))
    conn.close()


def mesurer(algo, path, min_sup):
    ctx = multiprocessing.get_context("spawn")
    resultats = []
    for _ in range(REPETITIONS):
        parent, child = ctx.Pipe(duplex=False)
        proc = ctx.Process(target=_worker, args=(algo, path, min_sup, child))
        proc.start()
        child.close()
        resultats.append(parent.recv())
        proc.join()
    nb, empreinte, _ = resultats[0]
    return nb, empreinte, statistics.median(r[2] for r in resultats)


def main(jeux):
    lignes = []
    for jeu in jeux:
        path, min_sup = JEUX[jeu]
        if not os.path.exists(path):
            print(f"{jeu} : {path} absent, ignoré")
            continue
        ref = None
        for algo in ALGOS:
            nb, empreinte, secs = mesurer(algo, path, min_sup)
            ref = ref or empreinte
            assert empreinte == ref, f"{jeu} : {algo} ne trouve pas les mêmes itemsets qu'Eclat"
            lignes.append({"jeu": jeu, "min_sup": min_sup, "algo": algo, "nb_patterns": nb, "secondes": round(secs, 4)})
            print(f"{jeu:11} {100 * min_sup:g} %  {algo:15} {nb:>7} itemsets  {secs:8.3f} s", flush=True)
    os.makedirs("results/bench", exist_ok=True)
    with open("results/bench/bascule.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["jeu", "min_sup", "algo", "nb_patterns", "secondes"], lineterminator="\n")
        w.writeheader()
        w.writerows(lignes)


if __name__ == "__main__":
    inconnus = set(sys.argv[1:]) - set(JEUX)
    if inconnus:
        sys.exit(f"jeux inconnus : {', '.join(sorted(inconnus))} (choix : {', '.join(JEUX)})")
    main(sys.argv[1:] or list(JEUX))
