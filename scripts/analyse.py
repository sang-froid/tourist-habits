"""Interprétation des itemsets fermés de dCharm : packages, règles, profils, itinéraires et figures."""
import csv
import json
import math
import os
import time
import zipfile
from collections import Counter
from itertools import combinations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm

from scripts.build_base import ZIP, read_sheet
from miners import dcharm, declat, read_db
from familles import expand_closed
from regles import association_rules
from textes import read_alphabet

BASE, ALPHABET, OUT = "data/indonesie_lieux.txt", "data/alphabet_lieux.csv", "results/analyse"
MIN_SUP = 0.01
MIN_SUP_ITINERAIRES = 0.002
LIEUX = range(1, 31)  # 31 à 40 : continent et mode de voyage
REGION = {"Bali": "#257de0", "Malang": "#f47230", "Yogyakarta": "#00b894"}
ENCRE, ENCRE_2, GRILLE, SURFACE = "#191919", "#666666", "#e6e6e6", "#ffffff"
DIVERGENT = LinearSegmentedColormap.from_list("lift", ["#ec4647", "#f6b3b3", "#efefef", "#9dc8f7", "#1757ac"])


def court(nom):
    return nom.replace(" - Bali", "").replace("Sacred Monkey Forest Sanctuary", "Monkey Forest (Ubud)") \
        .replace("Tegalalang Rice Terrace", "Rizières Tegalalang").replace("Tegenungan Waterfall", "Cascade Tegenungan") \
        .replace("Bromo Tengger Semeru National Park", "Parc Bromo-Semeru").replace("Ramayana Ballet at Prambanan", "Ballet Prambanan")


def nom(alpha, items):
    return " + ".join(court(alpha[i]["lieu"]).replace("Continent=", "").replace("Mode=", "") for i in items)


def style(ax, titre):
    ax.set_title(titre, loc="left", color=ENCRE, fontsize=11)
    for cote in ("top", "right"):
        ax.spines[cote].set_visible(False)
    for cote in ("left", "bottom"):
        ax.spines[cote].set_color(GRILLE)
    ax.tick_params(colors=ENCRE_2, labelsize=8)


def stats_brutes():
    """Quelques chiffres sur le dataset d'origine, pour le rapport (§4)."""
    with zipfile.ZipFile(ZIP) as archive:
        visites = read_sheet(archive, "Transaction")
        users = read_sheet(archive, "User")
        items = read_sheet(archive, "Item")
    annees = sorted({int(v["VisitYear"]) for v in visites})
    return {"visites": len(visites), "touristes": len({v["UserId"] for v in visites}),
            "touristes_table_user": len(users), "attractions": len(items),
            "annees": [annees[0], annees[-1]], "lieux_differents_visites": len({v["AttractionId"] for v in visites})}


def fig_lieux(db, alpha, path):
    n = len(db)
    sup = Counter(i for t in db for i in t if i in LIEUX)
    top = sup.most_common(15)[::-1]
    fig, ax = plt.subplots(figsize=(7.2, 4.6), dpi=150)
    y = np.arange(len(top))
    ax.barh(y, [100 * s / n for _, s in top], height=0.62,
            color=[REGION[alpha[i]["region"]] for i, _ in top], edgecolor=SURFACE, linewidth=1)
    ax.set_yticks(y, [court(alpha[i]["lieu"]) for i, _ in top], color=ENCRE, fontsize=8)
    for k, (_, s) in enumerate(top):
        ax.text(100 * s / n + 0.6, k, f"{100 * s / n:.1f} %", va="center", fontsize=7, color=ENCRE_2)
    ax.set_xlabel("support (% des séjours)", color=ENCRE_2, fontsize=8)
    ax.grid(axis="x", color=GRILLE, linewidth=0.8)
    ax.set_axisbelow(True)
    style(ax, "Les 15 lieux les plus visités (support de chaque item)")
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in REGION.values()]
    ax.legend(handles, REGION, frameon=False, fontsize=8, loc="lower right", labelcolor=ENCRE)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def heatmap(mat, lignes, colonnes, titre, path, taille, annot_min=None):
    """Lift en échelle log2 : bleu = associés (lift > 1), rouge = s'évitent (lift < 1), gris = indépendants."""
    fig, ax = plt.subplots(figsize=taille, dpi=150)
    with np.errstate(divide="ignore", invalid="ignore"):
        val = np.log2(mat)
    if annot_min is not None:
        val = np.where(annot_min, val, np.nan)
    masque = np.ma.masked_invalid(val)
    cmap = DIVERGENT.copy()
    cmap.set_bad(SURFACE)
    im = ax.imshow(masque, cmap=cmap, norm=TwoSlopeNorm(vmin=-2, vcenter=0, vmax=2), aspect="auto")
    ax.set_xticks(range(len(colonnes)), colonnes, rotation=40, ha="right", fontsize=7, color=ENCRE)
    ax.set_yticks(range(len(lignes)), lignes, fontsize=7, color=ENCRE)
    for (r, c), v in np.ndenumerate(mat):
        if np.isfinite(v) and v > 0 and (annot_min is None or annot_min[r, c]):
            ax.text(c, r, f"{v:.1f}", ha="center", va="center", fontsize=6,
                    color="#ffffff" if abs(math.log2(v)) > 1.3 else ENCRE)
    ax.set_xticks(np.arange(-0.5, len(colonnes)), minor=True)
    ax.set_yticks(np.arange(-0.5, len(lignes)), minor=True)
    ax.grid(which="minor", color=SURFACE, linewidth=1.5)
    ax.tick_params(which="minor", length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.tick_params(colors=ENCRE_2, length=0)
    ax.set_title(titre, loc="left", color=ENCRE, fontsize=10)
    cb = fig.colorbar(im, ax=ax, fraction=0.035, pad=0.02, ticks=[-2, -1, 0, 1, 2])
    cb.ax.set_yticklabels(["0,25", "0,5", "1", "2", "4"], fontsize=7, color=ENCRE_2)
    cb.set_label("lift (échelle log)", fontsize=7, color=ENCRE_2)
    cb.outline.set_visible(False)
    if annot_min is not None:
        fig.text(0.01, 0.01, "Case blanche : moins de 7 séjours (0,1 %) portent la combinaison, lift non fiable.",
                 fontsize=6.5, color=ENCRE_2)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(path)
    plt.close(fig)


def fig_lift_lieux(db, alpha, path):
    n = len(db)
    sup = Counter(i for t in db for i in t if i in LIEUX)
    top = [i for i, _ in sup.most_common(12)]
    paires = Counter(p for t in db for p in combinations(sorted(i for i in t if i in top), 2))
    mat = np.full((len(top), len(top)), np.nan)
    assez = np.zeros_like(mat, dtype=bool)
    for a in range(len(top)):
        for b in range(a):
            x, y = sorted((top[a], top[b]))
            s = paires[(x, y)]
            mat[a, b] = s * n / (sup[x] * sup[y]) if s else np.nan
            assez[a, b] = s >= 7
    noms = [court(alpha[i]["lieu"]) for i in top]
    heatmap(mat, noms, noms, "Lift entre lieux : quels lieux sont visités ensemble ?", path, (7.4, 5.6), assez)


def segments():
    return [c for c in range(31, 41) if c != 36]  # Business : 46 séjours seulement


def fig_lift_segments(db, alpha, path):
    n = len(db)
    sup = Counter(i for t in db for i in t)
    lieux = [i for i, _ in Counter({i: sup[i] for i in LIEUX}).most_common(14)]
    segs = segments()
    mat = np.full((len(segs), len(lieux)), np.nan)
    assez = np.zeros_like(mat, dtype=bool)
    for r, g in enumerate(segs):
        for c, l in enumerate(lieux):
            s = sum(1 for t in db if g in t and l in t)
            mat[r, c] = s * n / (sup[g] * sup[l]) if s else np.nan
            assez[r, c] = s >= 7
    lignes = [alpha[g]["lieu"].replace("Continent=", "").replace("Mode=", "Mode : ") for g in segs]
    heatmap(mat, lignes, [court(alpha[l]["lieu"]) for l in lieux],
            "Lift segment × lieu : quels touristes vont où ?", path, (8.2, 4.4), assez)


def fig_packages(packages, path):
    top = packages[:12][::-1]
    fig, ax = plt.subplots(figsize=(7.2, 4.6), dpi=150)
    y = np.arange(len(top))
    ax.barh(y, [p["support"] for p in top], height=0.62, color="#257de0", edgecolor=SURFACE, linewidth=1)
    ax.set_yticks(y, [p["package"] for p in top], fontsize=7, color=ENCRE)
    for k, p in enumerate(top):
        ax.text(p["support"] + 8, k, f"{p['support']}", va="center", fontsize=7, color=ENCRE_2)
    ax.set_xlabel("nombre de séjours qui contiennent tout le package", color=ENCRE_2, fontsize=8)
    ax.grid(axis="x", color=GRILLE, linewidth=0.8)
    ax.set_axisbelow(True)
    style(ax, "")
    fig.suptitle("Packages candidats : itemsets fermés de 3 lieux ou plus", x=0.01, ha="left", fontsize=11, color=ENCRE)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def ecrire_csv(path, lignes):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(lignes[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(lignes)


def main():
    os.makedirs(OUT, exist_ok=True)
    db, alpha = read_db(BASE), read_alphabet(ALPHABET)
    n = len(db)
    minsup = math.ceil(MIN_SUP * n - 1e-9)
    t0 = time.perf_counter()
    closed = dcharm(db, minsup)
    t_dcharm = time.perf_counter() - t0
    freq = expand_closed(closed)
    assert freq == declat(db, minsup), "les fermés doivent redonner exactement les fréquents"
    rules = association_rules(freq, n)
    resume = {"n_sejours": n, "min_sup": MIN_SUP, "min_sup_abs": minsup, "fermes": len(closed),
              "frequents": len(freq), "regles": len(rules), "temps_dcharm_s": round(t_dcharm, 4)}

    packages = []
    for x, s in sorted(closed.items(), key=lambda p: (-p[1], sorted(p[0]))):
        if len(x) >= 2 and all(i in LIEUX for i in x):
            regions = sorted({alpha[i]["region"] for i in x})
            packages.append({"package": nom(alpha, sorted(x)), "nb_lieux": len(x), "support": s,
                             "support_pct": round(100 * s / n, 2), "regions": "/".join(regions),
                             "types": " + ".join(alpha[i]["type"] for i in sorted(x))})
    ecrire_csv(f"{OUT}/packages.csv", packages)

    def lisible(r):
        return {"si": nom(alpha, r["x"]), "alors": nom(alpha, r["y"]), "support": r["support"],
                "support_pct": round(r["support_pct"], 2), "confiance": round(r["confiance"], 3),
                "lift": round(r["lift"], 2)}

    lieu_lieu = [r for r in rules if all(i in LIEUX for i in r["x"] + r["y"])]
    lieu_lieu.sort(key=lambda r: (-r["confiance"], -r["lift"]))
    ecrire_csv(f"{OUT}/regles_lieux.csv", [lisible(r) for r in lieu_lieu])

    ciblage = [r for r in rules if all(i > 30 for i in r["x"]) and all(i in LIEUX for i in r["y"]) and r["lift"] >= 1.2]
    ecrire_csv(f"{OUT}/regles_segments.csv", [lisible(r) for r in ciblage])

    # Pour chaque profil : son package le plus fréquent (socle) et celui qui lui est le plus propre (signature).
    par_segment = []
    for g in segments():
        sous = [frozenset(i for i in t if i in LIEUX) for t in db if g in t]
        ms = max(2, math.ceil(0.03 * len(sous)))
        cand = []
        for x, s in dcharm(sous, ms).items():
            if len(x) >= 2:
                glob = sum(1 for t in db if x <= t)
                cand.append({"segment": alpha[g]["lieu"], "sejours_segment": len(sous), "package": nom(alpha, sorted(x)),
                             "support_dans_segment_pct": round(100 * s / len(sous), 1),
                             "support_global_pct": round(100 * glob / n, 1),
                             "lift": round((s / len(sous)) / (glob / n), 2)})
        if not cand:
            continue
        socle = max(cand, key=lambda c: (c["support_dans_segment_pct"], c["lift"]))
        signature = max(cand, key=lambda c: (c["lift"], c["support_dans_segment_pct"]))
        par_segment.append({"role": "socle", **socle})
        if signature is not socle:
            par_segment.append({"role": "signature", **signature})
    ecrire_csv(f"{OUT}/packages_par_segment.csv", par_segment)

    ms_fin = math.ceil(MIN_SUP_ITINERAIRES * n - 1e-9)
    multi = []
    for x, s in sorted(dcharm(db, ms_fin).items(), key=lambda p: -p[1]):
        lieux = [i for i in x if i in LIEUX]
        regions = {alpha[i]["region"] for i in lieux}
        if len(regions) >= 2:
            multi.append({"itineraire": nom(alpha, sorted(lieux)), "contexte": nom(alpha, sorted(set(x) - set(lieux))),
                          "regions": " / ".join(sorted(regions)), "support": s, "support_pct": round(100 * s / n, 2)})
    ecrire_csv(f"{OUT}/itineraires_multivilles.csv", multi)
    regions_sejour = Counter(" + ".join(sorted({alpha[i]["region"] for i in t if i in LIEUX})) for t in db)
    resume["regions_par_sejour"] = dict(regions_sejour.most_common())
    resume["lieux_par_sejour"] = dict(sorted(Counter(sum(1 for i in t if i in LIEUX) for t in db).items()))
    resume["dataset"] = stats_brutes()

    fig_lieux(db, alpha, f"{OUT}/fig_lieux.png")
    fig_lift_lieux(db, alpha, f"{OUT}/fig_lift_lieux.png")
    fig_lift_segments(db, alpha, f"{OUT}/fig_lift_segments.png")
    fig_packages([p for p in packages if p["nb_lieux"] >= 3], f"{OUT}/fig_packages.png")
    with open(f"{OUT}/resume.json", "w", encoding="utf-8") as f:
        json.dump(resume, f, ensure_ascii=False, indent=2)

    print(f"{len(closed)} fermés à {MIN_SUP:.0%}, {len(rules)} règles, {len(packages)} packages : voir {OUT}/")

if __name__ == "__main__":
    main()
