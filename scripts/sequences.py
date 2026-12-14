"""PrefixSpan sur data/indonesie_mois.txt : motifs séquentiels et figure.

Usage : python -m scripts.sequences [MIN_SUP]   (défaut 0.002)
Écrit results/analyse/motifs_sequentiels.csv et results/analyse/fig_motifs_sequentiels.png.
"""
import csv
import math
import os
import sys
import time

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from parcours import lire_mois
from scripts.analyse import ENCRE, ENCRE_2, GRILLE, court, style
from sequences import motifs_multi_mois, prefixspan
from textes import read_alphabet

MOIS, ALPHABET, OUT = "data/indonesie_mois.txt", "data/alphabet_lieux.csv", "results/analyse"
SUPPORTS = (0.01, 0.005, 0.002, 0.001)


def texte(motif, alpha):
    return " → ".join("{" + ", ".join(court(alpha[i]["lieu"]) for i in e) + "}" if len(e) > 1
                      else court(alpha[e[0]]["lieu"]) for e in motif)


def fig_motifs(lignes, n, path):
    top = lignes[:12][::-1]
    fig, ax = plt.subplots(figsize=(7.2, 4.4), dpi=150)
    ax.barh(range(len(top)), [l["support"] for l in top], color="#257de0", height=0.65)
    ax.set_yticks(range(len(top)), [l["motif"] for l in top], fontsize=7, color=ENCRE)
    for k, l in enumerate(top):
        ax.text(l["support"] + 0.6, k, f"{l['support']}", va="center", fontsize=7, color=ENCRE_2)
    ax.set_xlabel(f"nombre de séjours (sur {n})", color=ENCRE_2, fontsize=8)
    ax.grid(axis="x", color=GRILLE, linewidth=0.8)
    ax.set_axisbelow(True)
    style(ax, "")
    fig.suptitle("Motifs séquentiels les plus fréquents (PrefixSpan, support 0,2 %)", x=0.01, ha="left",
                 fontsize=11, color=ENCRE)
    fig.text(0.01, 0.01, "A → B : B est visité un mois suivant du même séjour.", fontsize=7, color=ENCRE_2)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(path)
    plt.close(fig)


def main():
    min_sup = float(sys.argv[1]) if len(sys.argv) > 1 else 0.002
    seqs = lire_mois(MOIS)
    alpha = read_alphabet(ALPHABET)
    n = len(seqs)
    print(f"{n} séjours, {sum(len(s) >= 2 for s in seqs)} sur au moins 2 mois, "
          f"{sum(len(s) >= 3 for s in seqs)} sur au moins 3 mois")
    for sup in SUPPORTS:
        minsup = math.ceil(sup * n - 1e-9)
        t0 = time.perf_counter()
        motifs = prefixspan(seqs, minsup)
        duree = time.perf_counter() - t0
        multi = motifs_multi_mois(motifs)
        print(f"  {100 * sup:g} % ({minsup} séjours) : {len(motifs)} motifs, {len(multi)} sur 2 mois ou plus, "
              f"{1000 * duree:.0f} ms")

    minsup = math.ceil(min_sup * n - 1e-9)
    multi = motifs_multi_mois(prefixspan(seqs, minsup))
    lignes = [{"motif": texte(m, alpha), "nb_mois": len(m), "support": s, "support_pct": round(100 * s / n, 2)}
              for m, s in multi]
    os.makedirs(OUT, exist_ok=True)
    with open(f"{OUT}/motifs_sequentiels.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["motif", "nb_mois", "support", "support_pct"], lineterminator="\n")
        w.writeheader()
        w.writerows(lignes)
    for l in lignes[:15]:
        print(f"  {l['support']:>4}  {l['motif']}")
    fig_motifs(lignes, n, f"{OUT}/fig_motifs_sequentiels.png")
    print(f"Voir {OUT}/motifs_sequentiels.csv et {OUT}/fig_motifs_sequentiels.png")


if __name__ == "__main__":
    main()
