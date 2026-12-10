"""Temps d'extraction selon le support minimal : écrit results/bench/<jeu>.csv et results/bench/<jeu>.png.

Usage : python -m scripts.bench [JEU ...]
Les jeux FIMI se téléchargent dans datasets/ :
  for f in chess mushroom retail T10I4D100K; do curl -sSfLo datasets/$f.dat https://fimi.uantwerpen.be/data/$f.dat; done
"""
import csv
import gc
import multiprocessing
import os
import signal
import statistics
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, LogLocator, NullFormatter, NullLocator

from miners import ALGOS, run

JEUX = {
    "indonesie": ("data/indonesie_lieux.txt", [0.2, 0.1, 0.05, 0.02, 0.01, 0.005, 0.002, 0.001]),
    "chess": ("datasets/chess.dat", [0.9, 0.85, 0.8, 0.75, 0.7, 0.65, 0.6]),
    "mushroom": ("datasets/mushroom.dat", [0.5, 0.4, 0.3, 0.25, 0.2, 0.15, 0.1]),
    "retail": ("datasets/retail.dat", [0.05, 0.02, 0.01, 0.005, 0.0025, 0.001]),
    "T10I4D100K": ("datasets/T10I4D100K.dat", [0.05, 0.02, 0.01, 0.005, 0.0025, 0.001]),
}
BUDGET = 60
REPETITIONS = 3
ALARME = hasattr(signal, "SIGALRM")  # absent sous Windows : le budget passe alors par un processus séparé
STYLE = {"apriori": ("#257de0", "o"), "eclat": ("#f47230", "s"), "declat": ("#00b894", "^"), "dcharm": ("#f2a600", "D")}
ENCRE, ENCRE_2, GRILLE = "#191919", "#666666", "#e6e6e6"


def _trop_long(signum, frame):
    raise TimeoutError


def _alarme(secondes):
    if ALARME:
        signal.alarm(secondes)


def _worker(algo, path, min_sup, conn):
    gc.collect()
    patterns, secs = run(algo, path, min_sup)
    conn.send((len(patterns), secs))
    conn.close()


def _executer(algo, path, min_sup):
    if ALARME:
        gc.collect()
        _alarme(BUDGET)
        try:
            patterns, secs = run(algo, path, min_sup)
            return len(patterns), secs
        finally:
            _alarme(0)
    ctx = multiprocessing.get_context("spawn")
    parent, child = ctx.Pipe(duplex=False)
    proc = ctx.Process(target=_worker, args=(algo, path, min_sup, child))
    proc.start()
    child.close()
    try:
        if not parent.poll(BUDGET):
            proc.terminate()
            proc.join()
            raise TimeoutError
        return parent.recv()
    finally:
        parent.close()
        if proc.is_alive():
            proc.terminate()
        proc.join()


def mesurer(jeu, path, supports):
    lignes, exclus = [], set()
    for min_sup in supports:
        nb = {}
        for algo in ALGOS:
            if algo in exclus:
                continue
            temps = []
            n_pat = 0
            try:
                for _ in range(REPETITIONS):
                    n_pat, secs = _executer(algo, path, min_sup)
                    temps.append(secs)
            except TimeoutError:
                print(f"  {algo:8} min_sup={min_sup:<7} > {BUDGET} s, arrêté pour la suite")
                exclus.add(algo)
                continue
            secs = statistics.median(temps)
            nb[algo] = n_pat
            lignes.append({"jeu": jeu, "algo": algo, "min_sup": min_sup, "nb_patterns": n_pat,
                           "secondes": round(secs, 4), "secondes_min": round(min(temps), 4),
                           "secondes_max": round(max(temps), 4)})
            print(f"  {algo:8} min_sup={min_sup:<7} {n_pat:>9} patterns {secs:9.3f} s"
                  f" (min {min(temps):.3f}, max {max(temps):.3f})")
        frequents = {a: n for a, n in nb.items() if a != "dcharm"}
        assert len(set(frequents.values())) <= 1, f"{jeu} à {min_sup} : résultats différents {frequents}"
    return lignes


def tracer(jeu, lignes, png):
    fig, ax = plt.subplots(figsize=(7, 4.2), dpi=150)
    fins = []
    for algo, (couleur, marqueur) in STYLE.items():
        pts = [(l["min_sup"], l["secondes"]) for l in lignes if l["algo"] == algo]
        if pts:
            x, y = zip(*pts)
            ax.plot(x, y, color=couleur, marker=marqueur, markersize=6, linewidth=2,
                    solid_joinstyle="round", solid_capstyle="round", label=algo)
            fins.append((algo, x[-1], y[-1]))
    supports = [l["min_sup"] for l in lignes]
    if max(supports) / min(supports) > 10:
        ax.set_xscale("log")
    ax.set_yscale("log")
    ax.invert_xaxis()
    ax.set_xticks(sorted(set(supports)))
    ax.xaxis.set_minor_locator(NullLocator())
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{100 * v:g} %"))
    ax.yaxis.set_major_locator(LogLocator(subs=(1, 2, 5)))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    ax.yaxis.set_minor_formatter(NullFormatter())
    ax.set_xlabel("support minimal (% des transactions)", color=ENCRE_2)
    ax.set_ylabel("temps d'extraction (s, échelle log)", color=ENCRE_2)
    ax.set_title(f"{jeu} : temps d'extraction selon le support minimal", loc="left", color=ENCRE)
    ax.grid(True, color=GRILLE, linewidth=0.8)
    ax.set_axisbelow(True)
    for cote in ("top", "right"):
        ax.spines[cote].set_visible(False)
    for cote in ("left", "bottom"):
        ax.spines[cote].set_color(GRILLE)
    ax.tick_params(colors=ENCRE_2, labelsize=8)
    ax.legend(frameon=False, fontsize=8, labelcolor=ENCRE)
    # Nom de l'algorithme en bout de courbe, décalé en cas de chevauchement.
    fig.canvas.draw()
    pos = sorted(((ax.transData.transform((x, y)), algo) for algo, x, y in fins), key=lambda p: p[0][1])
    ecart = 10 * fig.dpi / 72
    for k in range(1, len(pos)):
        (x0, y0), _ = pos[k - 1]
        (x1, y1), algo = pos[k]
        if abs(x1 - x0) < 40 and y1 - y0 < ecart:
            pos[k] = ((x1, y0 + ecart), algo)
    for (xd, yd), algo in pos:
        ax.annotate(algo, ax.transData.inverted().transform((xd, yd)), xytext=(7, 0),
                    textcoords="offset points", va="center", fontsize=8, color=ENCRE, annotation_clip=False)
    fig.tight_layout()
    fig.savefig(png)
    plt.close(fig)


def main(jeux):
    if ALARME:
        signal.signal(signal.SIGALRM, _trop_long)
    os.makedirs("results/bench", exist_ok=True)
    for jeu in jeux:
        path, supports = JEUX[jeu]
        if not os.path.exists(path):
            print(f"{jeu} : {path} absent, ignoré (voir l'en-tête de scripts/bench.py)")
            continue
        print(f"== {jeu}")
        lignes = mesurer(jeu, path, supports)
        if not lignes:
            continue
        with open(f"results/bench/{jeu}.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(lignes[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(lignes)
        tracer(jeu, lignes, f"results/bench/{jeu}.png")


if __name__ == "__main__":
    inconnus = set(sys.argv[1:]) - set(JEUX)
    if inconnus:
        sys.exit(f"jeux inconnus : {', '.join(sorted(inconnus))} (choix : {', '.join(JEUX)})")
    main(sys.argv[1:] or list(JEUX))
