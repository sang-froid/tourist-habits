"""Interface web du projet. Lancer avec `python app.py` puis ouvrir http://127.0.0.1:5000"""
import csv
import io
import math
import os
import re
import time

from flask import Flask, Response, render_template, request, url_for
from markupsafe import Markup, escape

import parcours
import prediction
import sequences
from familles import familles
from graphique import courbe
from miners import extraire, read_db
from regles import association_rules
from textes import (NOMS, description, etiquette, fmt, lire_chemin, lire_chronologie, lire_combinaisons, lire_itemsets,
                    lire_regles, read_alphabet)

ICI = os.path.dirname(os.path.abspath(__file__))
# Sur cette base, les 4 algorithmes donnent les mêmes itemsets ; seule la vue Comparer les met en concurrence.
ALGO = "dcharm"
TYPES = {"frequents": "fréquents", "fermes": "fermés", "maximaux": "maximaux"}
VUES = ("itemsets", "regles", "parcours", "prediction", "items", "comparer")
PAR_PAGE = 20

app = Flask(__name__, static_folder="public/static", static_url_path="/static")
_cache = {}
_evaluations = {}
app.template_filter("nb")(fmt)


@app.template_filter("gras")
def gras(texte):
    return Markup(re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", str(escape(texte))))


def lire_photos():
    """Photos des lieux de la base Indonésie (Wikimedia Commons), par code d'item."""
    chemin = os.path.join(ICI, "data/photos_lieux.csv")
    if not os.path.exists(chemin):
        return {}
    with open(chemin, encoding="utf-8") as f:
        return {int(r["code"]): r for r in csv.DictReader(f)}


def charger():
    if not _cache:
        _cache["base"] = (read_db(os.path.join(ICI, "data/indonesie_lieux.txt")),
                          read_alphabet(os.path.join(ICI, "data/alphabet_lieux.csv")),
                          parcours.lire_mois(os.path.join(ICI, "data/indonesie_mois.txt")))
    return _cache["base"]


def lire_nombre(valeur, defaut, bas, haut):
    try:
        v = float(str(valeur).replace(",", "."))
    except ValueError:
        return defaut, False
    return (v, True) if bas <= v <= haut else (defaut, False)


def lire_params():
    a = request.args
    p = {"vue": a.get("vue", ""),
         "cherche": a.get("cherche", "").strip(), "supports": a.get("supports", "20 10 5 2 1 0.5 0.2 0.1"),
         "type": a.get("type", ""), "arbre": a.get("arbre", "combinaisons"), "depart": a.get("depart", ""),
         "page": a.get("page", "1")}
    erreurs = []
    if p["type"] not in TYPES:
        p["type"] = "fermes"
    if p["arbre"] not in ("combinaisons", "chronologie"):
        p["arbre"] = "combinaisons"
    p["depart"] = int(p["depart"]) if p["depart"].isdigit() else ""
    p["page"] = max(1, int(p["page"])) if p["page"].isdigit() else 1
    for champ, defaut, bas, haut in (("minsup", 1.0, 0.001, 100), ("conf", 30.0, 0, 100), ("lift", 1.2, 0, 1000),
                                     ("taille", 1, 1, 50), ("seqsup", 0.2, 0.01, 100)):
        p[champ], ok = lire_nombre(a.get(champ, defaut), defaut, bas, haut)
        if not ok:
            erreurs.append(f"Valeur invalide pour {champ} : {a.get(champ)!r}")
    p["taille"] = int(p["taille"])
    return p, erreurs


def lien(p, **changes):
    q = {k: p[k] for k in ("minsup", "taille", "cherche", "conf", "lift", "type", "arbre", "depart", "vue", "seqsup")}
    q.update(changes)
    return url_for("index", **{k: (f"{v:g}" if isinstance(v, float) else v) for k, v in q.items() if v != ""})


def paginer(lignes, page):
    """La page demandée de la liste, et de quoi afficher la navigation entre pages."""
    pages = max(1, math.ceil(len(lignes) / PAR_PAGE))
    page = min(page, pages)
    debut = (page - 1) * PAR_PAGE
    voisines = sorted({1, pages} | set(range(max(1, page - 2), min(pages, page + 2) + 1)))
    return {"lignes": lignes[debut:debut + PAR_PAGE], "nb": len(lignes), "page": page, "pages": pages,
            "voisines": voisines, "debut": debut}


def habiller(noeud, alpha, n, depart=None):
    """Ajoute à chaque nœud de l'arbre ses pastilles ; le lieu de départ est mis en évidence."""
    codes = [noeud["item"]] if "item" in noeud else sorted(noeud.get("etape", ()))
    noeud["pastilles"] = [etiquette(i, alpha) + (i == depart,) for i in codes]
    noeud["pct"] = 100 * noeud["support"] / n
    for e in noeud["enfants"]:
        habiller(e, alpha, n, depart)
    return noeud


def vue_parcours(p, db, alpha, mois, freq, vue):
    n = len(db)
    nom = lambda i: etiquette(i, alpha)[0]
    items = sorted({i for t in db for i in t}, key=lambda i: -freq.get(frozenset([i]), 0))
    candidats = [i for i in items if etiquette(i, alpha)[1] == "lieu"]
    vue["choix"] = [(i, etiquette(i, alpha), freq[frozenset([i])]) for i in items if frozenset([i]) in freq]
    vue["chrono_possible"] = mois is not None

    if p["arbre"] == "chronologie" and mois is not None:
        depart = p["depart"] if p["depart"] in candidats else None
        seqs = [s for s in mois if len(s) >= 2 and (depart is None or any(depart in g for g in s))]
        region = lambda i: alpha.get(i, {}).get("region") or str(i)
        paires = parcours.ordre(seqs)
        if depart is not None:
            paires = [q for q in paires if depart in (q["a"], q["b"])]
        villes = parcours.ordre(seqs, regroupe=region, minimum=5)
        vue["arbre"] = habiller(parcours.arbre_chronologique(seqs), alpha, n, depart)
        vue["depart"] = depart
        vue["paires"] = [dict(q, pa=etiquette(q["a"], alpha), pb=etiquette(q["b"], alpha)) for q in paires[:12]]
        vue["villes"] = villes
        vue["lecture"] = lire_chronologie(seqs, n, paires, villes, nom, depart)
        vue_motifs_sequentiels(p, mois, alpha, depart, vue)
        return

    choix = [i for i, _, _ in vue["choix"]]
    if not choix:
        vue["erreur"] = "Aucun item fréquent à ce support."
        return
    depart = p["depart"] if p["depart"] in choix else next((i for i in choix if i in candidats), choix[0])
    vue["depart"] = depart
    vue["arbre"] = habiller(parcours.arbre_combinaisons(freq, n, depart, candidats), alpha, n)
    vue["lecture"] = lire_combinaisons(freq, n, depart, candidats, nom)


def vue_motifs_sequentiels(p, mois, alpha, depart, vue):
    minsup = max(1, math.ceil(p["seqsup"] / 100 * len(mois) - 1e-9))
    cle = ("prefixspan", minsup)
    if cle not in _cache:
        debut = time.perf_counter()
        motifs = sequences.prefixspan(mois, minsup)
        _cache[cle] = (motifs, time.perf_counter() - debut)
    motifs, secs = _cache[cle]
    multi = sequences.motifs_multi_mois(motifs, depart)
    vue["sequences"] = {
        "minsup": minsup, "secs": secs, "total": len(motifs), "nb": len(multi),
        "lignes": [{"elements": [[etiquette(i, alpha) for i in e] for e in m], "support": s,
                    "pct": 100 * s / len(mois)} for m, s in multi[:15]],
        "max": multi[0][1] if multi else 1}


def vue_prediction(p, db, alpha, freq, vue):
    """Profil et lieux déjà visités lus dans l'URL ; sans rien, un exemple pour que la page parle d'elle-même."""
    n = len(db)
    items = sorted({i for t in db for i in t})
    cat = {i: etiquette(i, alpha)[1] for i in items}
    lieux = [i for i in items if cat[i] == "lieu"]
    a = request.args
    lire = lambda cle, genre: int(a[cle]) if a.get(cle, "").isdigit() and cat.get(int(a[cle])) == genre else None
    if any(k in a for k in ("vus", "continent", "mode", "etapes")):
        continent, mode = lire("continent", "continent"), lire("mode", "mode")
        vus = [int(v) for v in a.getlist("vus") if v.isdigit() and int(v) in lieux]
    else:
        continent = 34 if cat.get(34) == "continent" else None
        mode = 38 if cat.get(38) == "mode" else None
        vus = [1] if 1 in lieux else []
    etapes = int(a["etapes"]) if a.get("etapes", "").isdigit() else 3
    etapes = min(max(etapes, 1), 5)
    connu = set(vus) | {i for i in (continent, mode) if i is not None}

    pas = prediction.chemin(freq, n, connu, lieux, etapes)
    habille = lambda c: {"code": c["item"], "nom": etiquette(c["item"], alpha)[0], "info": description(c["item"], alpha),
                         "pct": 100 * c["confiance"], "lift": c["lift"], "support": c["support"],
                         "si": [etiquette(i, alpha) for i in sorted(c["si"])]}
    vue["pas"] = [dict(habille(e["choix"]), autres=[habille(x) for x in e["autres"]]) for e in pas]
    vue["depart"] = [etiquette(i, alpha) for i in sorted(connu, key=lambda i: (cat[i] != "lieu", i))]
    vue["selection"] = {"continent": continent, "mode": mode, "vus": vus, "etapes": etapes}
    vue["options"] = {genre: [(i, etiquette(i, alpha)[0]) for i in items if cat[i] == genre] for genre in ("continent", "mode")}
    regions = {}
    for i in lieux:
        regions.setdefault(alpha.get(i, {}).get("region") or "Items", []).append((i, etiquette(i, alpha)[0]))
    vue["regions"] = sorted(regions.items(), key=lambda kv: -len(kv[1]))
    vue["lecture"] = lire_chemin(pas, connu, cat, lambda i: etiquette(i, alpha)[0])

    cle = p["minsup"]
    if cle not in _evaluations:
        train = [t for k, t in enumerate(db) if k % 5]
        found, _, _ = extraire(train, ALGO, p["minsup"] / 100)
        freq_train = familles(found, ALGO).get("frequents")
        _evaluations[cle] = prediction.evaluer(freq_train, len(train), db[::5], lieux) if freq_train else None
    vue["evaluation"] = _evaluations[cle]


def vue_items(db, alpha, vue):
    n = len(db)
    support = {}
    for t in db:
        for i in t:
            support[i] = support.get(i, 0) + 1
    groupes = {"lieu": [], "continent": [], "mode": [], "item": []}
    for i in sorted(set(support) | set(alpha)):
        texte, cat, _ = etiquette(i, alpha)
        groupes[cat].append({"code": i, "pastille": etiquette(i, alpha), "description": description(i, alpha),
                             "support": support.get(i, 0), "pct": 100 * support.get(i, 0) / n})
    titres = (("lieu", "Lieux visités"), ("continent", "Continent d'origine"), ("mode", "Mode de voyage"), ("item", "Items"))
    vue["groupes"] = [(titre, groupes[cat]) for cat, titre in titres if groupes[cat]]
    vue["max"] = max(support.values())
    vue["exemple"] = [etiquette(i, alpha) for i in sorted(db[0])]
    vue["exemple_codes"] = " ".join(map(str, sorted(db[0])))


@app.route("/")
def index():
    p, erreurs = lire_params()
    db, alpha, mois = charger()
    n = len(db)
    nom = lambda i: etiquette(i, alpha)[0]
    infos = {"n": n, "nb_items": len({i for t in db for i in t}), "longueur": sum(map(len, db)) / n}
    vue = {"nom": p["vue"] if p["vue"] in VUES else ""}

    if vue["nom"] in ("itemsets", "regles", "parcours", "prediction") and not erreurs:
        found, minsup, secs = extraire(db, ALGO, p["minsup"] / 100)
        fam = familles(found, ALGO)
        vue.update(minsup=minsup, secs=secs, total=len(found), familles={k: len(v) for k, v in fam.items()})
        freq = fam.get("frequents")
        if vue["nom"] == "itemsets":
            choisis = fam.get(p["type"], found)
            motif = p["cherche"].lower()
            lignes = []
            for x, s in sorted(choisis.items(), key=lambda kv: (-kv[1], sorted(kv[0]))):
                if len(x) < p["taille"]:
                    continue
                items = [etiquette(i, alpha) for i in sorted(x)]
                if motif and not any(motif in texte.lower() for texte, _, _ in items):
                    continue
                lignes.append({"pastilles": items, "support": s, "pct": 100 * s / n})
            vue.update(paginer(lignes, p["page"]), max=lignes[0]["support"] if lignes else 1,
                       lecture=lire_itemsets(fam, n, nom))
        elif freq is None or len(freq) > 20000:
            erreurs.append("Trop d'itemsets fréquents pour cette vue : augmentez le support minimal.")
        elif vue["nom"] == "regles":
            regles = association_rules(freq, n, p["conf"] / 100, p["lift"])
            motif = p["cherche"].lower()
            if motif:
                regles = [r for r in regles if any(motif in nom(i).lower() for i in r["x"] + r["y"])]
            vue["lecture"] = lire_regles(regles, nom)
            vue.update(paginer(regles, p["page"]))
            vue["lignes"] = [{"x": [etiquette(i, alpha) for i in r["x"]], "y": [etiquette(i, alpha) for i in r["y"]],
                              "support": r["support"], "conf": 100 * r["confiance"], "lift": r["lift"]}
                             for r in vue["lignes"]]
        elif vue["nom"] == "prediction":
            vue_prediction(p, db, alpha, freq, vue)
        else:
            vue_parcours(p, db, alpha, mois, freq, vue)

    if vue["nom"] == "items":
        vue_items(db, alpha, vue)

    photos = lire_photos()
    if not vue["nom"] and photos:
        support = {i: sum(1 for t in db if i in t) for i in photos}
        vue["vitrine"] = [{"code": i, "nom": nom(i), "description": description(i, alpha), "pct": 100 * support[i] / n}
                          for i in sorted(photos, key=lambda i: -support[i])[:8]]

    if vue["nom"] == "comparer" and not erreurs:
        try:
            sup = [float(s.replace(",", ".")) for s in re.split(r"[;\s]+", p["supports"]) if s]
            if not sup or any(not 0 < s <= 100 for s in sup):
                raise ValueError
            vue["lignes"], vue["graphique"] = courbe(db, sup[:10])
        except ValueError:
            erreurs.append("Supports invalides : des pourcentages séparés par des espaces, par exemple 10 5 1.")

    return render_template("index.html", p=p, algo=ALGO, algos=NOMS, types=TYPES, infos=infos, vue=vue,
                           erreurs=erreurs, lien=lambda **kw: lien(p, **kw), photos=photos)


@app.route("/credits")
def credits():
    return render_template("credits.html", photos=lire_photos())


@app.route("/export.csv")
def export():
    p, erreurs = lire_params()
    if erreurs:
        return Response("\n".join(erreurs), status=400, mimetype="text/plain")
    db, alpha, _ = charger()
    found, _, _ = extraire(db, ALGO, p["minsup"] / 100)
    choisis = familles(found, ALGO).get(p["type"], found)
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["itemset", "codes", "taille", "support", "support_pct"])
    for x, s in sorted(choisis.items(), key=lambda kv: (-kv[1], sorted(kv[0]))):
        noms = [etiquette(i, alpha)[0] for i in sorted(x)]
        w.writerow([" + ".join(noms), " ".join(map(str, sorted(x))), len(x), s, f"{100 * s / len(db):.2f}"])
    nom = f"{ALGO}_{p['type']}_{p['minsup']:g}pct.csv"
    return Response("﻿" + buf.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename={nom}"})


if __name__ == "__main__":
    app.run(debug=False)
