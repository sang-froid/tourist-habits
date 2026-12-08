"""Courbe temps / support de la vue « Comparer » : mesures et coordonnées SVG."""
import math

from miners import ALGOS, extraire
from textes import NOMS

COULEURS = {"apriori": "#3b82f6", "eclat": "#f97316", "declat": "#14b8a6", "dcharm": "#eab308"}


def courbe(db, supports):
    lignes = []
    for s in sorted(supports, reverse=True):
        ligne = {"support": s}
        for algo in ALGOS:
            found, _, secs = extraire(db, algo, s / 100)
            ligne[algo] = (secs, len(found))
        ligne["meilleur"] = min(ALGOS, key=lambda a: ligne[a][0])
        lignes.append(ligne)
    return lignes, graphique(lignes)


def graphique(lignes, largeur=820, hauteur=300, marges=(58, 20, 40, 46)):
    """Coordonnées SVG de la courbe temps / support : temps en échelle log, supports décroissants de gauche à droite."""
    gauche, droite, haut, bas = marges
    xs = [l["support"] for l in lignes]
    log_x = len(xs) > 1 and max(xs) / min(xs) > 10
    fx = math.log10 if log_x else (lambda v: v)
    x0, x1 = fx(max(xs)), fx(min(xs))
    ms = [max(l[a][0], 1e-5) * 1000 for l in lignes for a in ALGOS]
    graduations = [m * 10 ** k for k in range(math.floor(math.log10(min(ms))), math.ceil(math.log10(max(ms))) + 1)
                   for m in (1, 2, 5)]
    graduations = [g for g in graduations if min(ms) / 2 <= g <= max(ms) * 2]
    y0, y1 = math.log10(min(graduations + ms)), math.log10(max(graduations + ms))

    def px(v):
        if x0 == x1:
            return (gauche + largeur - droite) / 2
        return gauche + (fx(v) - x0) / (x1 - x0) * (largeur - gauche - droite)

    def py(t):
        return hauteur - bas - (math.log10(t) - y0) / (y1 - y0 or 1) * (hauteur - haut - bas)

    series = []
    for algo in ALGOS:
        points = [{"x": px(l["support"]), "y": py(max(l[algo][0], 1e-5) * 1000), "support": l["support"],
                   "ms": l[algo][0] * 1000} for l in lignes]
        series.append({"id": algo, "nom": NOMS[algo], "couleur": COULEURS[algo], "points": points,
                       "trace": " ".join(f"{p['x']:.1f},{p['y']:.1f}" for p in points)})
    return {"largeur": largeur, "hauteur": hauteur, "gauche": gauche, "droite": largeur - droite,
            "haut": haut, "bas": hauteur - bas, "series": series,
            "x": [(px(v), v) for v in xs], "y": [(py(g), g) for g in graduations]}
