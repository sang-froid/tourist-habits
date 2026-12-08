"""Interface web du projet. Lancer avec `python app.py` puis ouvrir http://127.0.0.1:5000"""
import csv
import io
import math
import os
import re
import tempfile
import time

from flask import Flask, Response, redirect, render_template, request, url_for
from markupsafe import Markup, escape

import parcours
import prediction
from miners import ALGOS, read_db
from regles import association_rules, expand_closed, fermes_et_maximaux, read_alphabet

ICI = os.path.dirname(os.path.abspath(__file__))
# Sur Vercel, seul le dossier temporaire est accessible en écriture : une base chargée y reste le temps de l'instance.
UPLOADS = os.path.join(tempfile.gettempdir(), "uploads") if os.environ.get("VERCEL") else os.path.join(ICI, "uploads")
NOMS = {"apriori": "Apriori", "eclat": "Eclat", "declat": "dEclat", "dcharm": "dCharm"}
COULEURS = {"apriori": "#3b82f6", "eclat": "#f97316", "declat": "#14b8a6", "dcharm": "#eab308"}
TYPES = {"frequents": "fréquents", "fermes": "fermés", "maximaux": "maximaux"}
VUES = ("itemsets", "regles", "parcours", "prediction", "items", "comparer")
PAR_PAGE = 20
PAR_PAGE_ITEMS = 100
BUDGET_WEB = 10.0
DEFAUTS_BASE = {
    "indonesie": (1.0, "20 10 5 2 1 0.5 0.2 0.1"),
    "article": (50.0, "70 50 30"),
    "datasets/chess.dat": (80.0, "90 85 80 75 70"),
    "datasets/mushroom.dat": (30.0, "50 40 30 25 20"),
    "datasets/retail.dat": (1.0, "5 2 1 0.5"),
    "datasets/T10I4D100K.dat": (2.0, "5 2 1"),
}
FR = {
    "Beaches": "plage", "Nature & Wildlife Areas": "nature et faune sauvage", "Religious Sites": "site religieux",
    "Points of Interest & Landmarks": "site emblématique", "Waterfalls": "cascade", "Water Parks": "parc aquatique",
    "National Parks": "parc national", "Neighborhoods": "quartier", "Spas": "spa et massage", "Volcanos": "volcan",
    "Speciality Museums": "musée", "Caverns & Caves": "grotte", "Flea & Street Markets": "rue commerçante et marché",
    "Ballets": "spectacle de ballet", "Ancient Ruins": "ruines antiques", "History Museums": "musée d'histoire",
    "Historic Sites": "site historique", "Africa": "Afrique", "America": "Amérique", "Asia": "Asie",
    "Australia & Oceania": "Australie et Océanie", "Europe": "Europe", "Business": "voyage d'affaires",
    "Couples": "en couple", "Family": "en famille", "Friends": "entre amis", "Solo": "seul",
}

app = Flask(__name__, static_folder="public/static", static_url_path="/static")
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024
_cache = {}
_evaluations = {}


@app.template_filter("gras")
def gras(texte):
    return Markup(re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", str(escape(texte))))


@app.template_filter("nb")
def nb(x, d=0):
    """Nombre au format français : 3 815 ; 4,3 ; 0,5."""
    texte = f"{x:,g}" if d is None else f"{x:,.{d}f}"
    return texte.replace(",", " ").replace(".", ",")


def bases():
    out = {
        "indonesie": ("Séjours en Indonésie", "indonesie_lieux.txt", "alphabet_lieux.csv", "indonesie_mois.txt"),
        "article": ("Exemple de l'article", "exemple_article.txt", "alphabet_article.csv", None),
    }
    for dossier, chemin in (("datasets", os.path.join(ICI, "datasets")), ("uploads", UPLOADS)):
        if not os.path.isdir(chemin):
            continue
        for f in sorted(os.listdir(chemin)):
            if f.endswith((".txt", ".dat")):
                alpha = os.path.join(chemin, f.rsplit(".", 1)[0] + ".alphabet.csv")
                out[f"{dossier}/{f}"] = (f, os.path.join(chemin, f), alpha if os.path.exists(alpha) else None, None)
    return out


def lire_photos():
    """Photos des lieux de la base Indonésie (Wikimedia Commons), par code d'item."""
    chemin = os.path.join(ICI, "photos_lieux.csv")
    if not os.path.exists(chemin):
        return {}
    with open(chemin, encoding="utf-8") as f:
        return {int(r["code"]): r for r in csv.DictReader(f)}


def charger(base_id):
    _, path, alpha_path, mois_path = bases()[base_id]
    path = os.path.join(ICI, path)
    cle = (path, os.path.getmtime(path))
    if cle not in _cache:
        alpha = read_alphabet(os.path.join(ICI, alpha_path)) if alpha_path else {}
        mois = parcours.lire_mois(os.path.join(ICI, mois_path)) if mois_path else None
        _cache[cle] = (read_db(path), alpha, mois)
    return _cache[cle]


def etiquette(i, alpha):
    """(texte, catégorie, info-bulle) d'un item, pour l'affichage en pastille."""
    if i not in alpha:
        return str(i), "item", f"item {i}"
    ligne = alpha[i]
    nom = ligne["lieu"]
    if nom.startswith("Continent="):
        return nom.split("=", 1)[1], "continent", "continent d'origine"
    if nom.startswith("Mode="):
        return nom.split("=", 1)[1], "mode", "mode de voyage"
    info = " · ".join(v for v in (ligne.get("region"), ligne.get("type")) if v)
    return nom.replace(" - Bali", ""), "lieu", info or f"item {i}"


def description(i, alpha):
    texte, cat, _ = etiquette(i, alpha)
    if cat == "continent":
        return f"le touriste vient de {FR.get(texte, texte)}"
    if cat == "mode":
        return f"il voyage {FR.get(texte, texte)}"
    ligne = alpha.get(i, {})
    if ligne.get("region"):
        return f"{FR.get(ligne.get('type'), ligne.get('type', '')).capitalize()} à {ligne['region']}"
    return ""


def extraire(db, algo, pct):
    minsup = max(1, math.ceil(pct / 100 * len(db) - 1e-9))
    t0 = time.perf_counter()
    found = ALGOS[algo](db, minsup)
    return found, minsup, time.perf_counter() - t0


def familles(found, algo):
    if algo == "dcharm":
        if sum(2 ** len(x) for x in found) > 500_000:
            return {"fermes": found}
        freq = expand_closed(found)
    else:
        freq = found
    if len(freq) > 50_000:
        return {"frequents": freq}
    fermes, maximaux = fermes_et_maximaux(freq)
    return {"frequents": freq, "fermes": fermes, "maximaux": maximaux}


def lire_nombre(valeur, defaut, bas, haut):
    try:
        v = float(str(valeur).replace(",", "."))
    except ValueError:
        return defaut, False
    return (v, True) if bas <= v <= haut else (defaut, False)


def lire_params():
    a = request.args
    p = {"base": a.get("base", "indonesie"), "algo": a.get("algo", "dcharm"), "vue": a.get("vue", ""),
         "cherche": a.get("cherche", "").strip(), "type": a.get("type", ""),
         "arbre": a.get("arbre", "combinaisons"), "depart": a.get("depart", ""), "page": a.get("page", "1")}
    erreurs = []
    if p["base"] not in bases():
        erreurs.append(f"Base inconnue : {p['base']}")
        p["base"] = "indonesie"
    defaut_minsup, defaut_supports = DEFAUTS_BASE.get(p["base"], (1.0, "20 10 5 2 1 0.5 0.2 0.1"))
    p["supports"] = a.get("supports") or defaut_supports
    if p["algo"] not in ALGOS:
        erreurs.append(f"Algorithme inconnu : {p['algo']}")
        p["algo"] = "dcharm"
    if p["type"] not in TYPES:
        p["type"] = "fermes" if p["algo"] == "dcharm" else "frequents"
    if p["arbre"] not in ("combinaisons", "chronologie"):
        p["arbre"] = "combinaisons"
    p["depart"] = int(p["depart"]) if p["depart"].isdigit() else ""
    p["page"] = max(1, int(p["page"])) if p["page"].isdigit() else 1
    for champ, defaut, bas, haut in (("minsup", defaut_minsup, 0.001, 100), ("conf", 30.0, 0, 100),
                                     ("lift", 1.2, 0, 1000), ("taille", 1, 1, 50)):
        val = a.get(champ)
        p[champ], ok = lire_nombre(defaut if val in (None, "") else val, defaut, bas, haut)
        if not ok:
            erreurs.append(f"Valeur invalide pour {champ} : {val!r}")
    p["taille"] = int(p["taille"])
    return p, erreurs


def lien(p, **changes):
    q = {k: p[k] for k in ("base", "algo", "minsup", "taille", "cherche", "conf", "lift", "type", "arbre", "depart", "vue")}
    q.update(changes)
    return url_for("index", **{k: (f"{v:g}" if isinstance(v, float) else v) for k, v in q.items() if v != ""})


def paginer(lignes, page, par_page=PAR_PAGE):
    """La page demandée de la liste, et de quoi afficher la navigation entre pages."""
    pages = max(1, math.ceil(len(lignes) / par_page))
    page = min(page, pages)
    debut = (page - 1) * par_page
    voisines = sorted({1, pages} | set(range(max(1, page - 2), min(pages, page + 2) + 1)))
    return {"lignes": lignes[debut:debut + par_page], "nb": len(lignes), "page": page, "pages": pages,
            "voisines": voisines, "debut": debut}


def courbe(db, supports):
    lignes, exclus = [], set()
    for s in sorted(supports, reverse=True):
        ligne = {"support": s}
        for algo in ALGOS:
            if algo in exclus:
                ligne[algo] = None
                continue
            found, _, secs = extraire(db, algo, s)
            ligne[algo] = (secs, len(found))
            if secs > BUDGET_WEB:
                exclus.add(algo)
        faits = [a for a in ALGOS if ligne[a] is not None]
        ligne["meilleur"] = min(faits, key=lambda a: ligne[a][0]) if faits else None
        lignes.append(ligne)
    return lignes, graphique(lignes)


def graphique(lignes, largeur=820, hauteur=300, marges=(58, 20, 40, 46)):
    """Coordonnées SVG de la courbe temps / support : temps en échelle log, supports décroissants de gauche à droite."""
    gauche, droite, haut, bas = marges
    xs = [l["support"] for l in lignes]
    log_x = len(xs) > 1 and max(xs) / min(xs) > 10
    fx = math.log10 if log_x else (lambda v: v)
    x0, x1 = fx(max(xs)), fx(min(xs))
    ms = [max(l[a][0], 1e-5) * 1000 for l in lignes for a in ALGOS if l.get(a) is not None] or [1.0]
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
                   "ms": l[algo][0] * 1000} for l in lignes if l.get(algo) is not None]
        series.append({"id": algo, "nom": NOMS[algo], "couleur": COULEURS[algo], "points": points,
                       "trace": " ".join(f"{p['x']:.1f},{p['y']:.1f}" for p in points)})
    return {"largeur": largeur, "hauteur": hauteur, "gauche": gauche, "droite": largeur - droite,
            "haut": haut, "bas": hauteur - bas, "series": series,
            "x": [(px(v), v) for v in xs], "y": [(py(g), g) for g in graduations]}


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
    a_lieux = any(etiquette(i, alpha)[1] == "lieu" for i in alpha)
    items = sorted({i for t in db for i in t}, key=lambda i: -freq.get(frozenset([i]), 0))
    candidats = [i for i in items if etiquette(i, alpha)[1] == "lieu"] if a_lieux else [i for i in items if frozenset([i]) in freq]
    vue["choix"] = [(i, etiquette(i, alpha), freq[frozenset([i])]) for i in items if frozenset([i]) in freq]
    vue["chrono_possible"] = mois is not None

    if p["arbre"] == "chronologie" and mois is not None:
        depart = p["depart"] if p["depart"] in candidats else None
        seqs = [s for s in mois if len(s) >= 2 and (depart is None or any(depart in g for g in s))]
        region = lambda i: alpha.get(i, {}).get("region") or str(i)
        paires = parcours.ordre(seqs)
        if depart is not None:
            paires = [q for q in paires if depart in (q["a"], q["b"])]
        villes = parcours.ordre(seqs, regroupe=region, minimum=5) if a_lieux else []
        vue["arbre"] = habiller(parcours.arbre_chronologique(seqs), alpha, n, depart)
        vue["depart"] = depart
        vue["paires"] = [dict(q, pa=etiquette(q["a"], alpha), pb=etiquette(q["b"], alpha)) for q in paires[:12]]
        vue["villes"] = villes
        vue["lecture"] = parcours.lire_chronologie(seqs, n, paires, villes, nom, depart)
        return

    choix = [i for i, _, _ in vue["choix"]]
    if not choix:
        vue["erreur"] = "Aucun item fréquent à ce support."
        return
    depart = p["depart"] if p["depart"] in choix else next((i for i in choix if i in candidats), choix[0])
    vue["depart"] = depart
    vue["arbre"] = habiller(parcours.arbre_combinaisons(freq, n, depart, candidats), alpha, n)
    vue["lecture"] = parcours.lire_combinaisons(freq, n, depart, candidats, nom)


def vue_prediction(p, db, alpha, freq, vue):
    """Profil et lieux déjà visités lus dans l'URL ; sans rien, un exemple pour que la page parle d'elle-même."""
    n = len(db)
    items = sorted({i for t in db for i in t})
    cat = {i: etiquette(i, alpha)[1] for i in items}
    a_lieux = any(cat[i] == "lieu" for i in items)
    lieux = [i for i in items if cat[i] == "lieu"] if a_lieux else [i for i in items if frozenset([i]) in freq]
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
    affiches = lieux if a_lieux or len(lieux) <= 60 else sorted(lieux, key=lambda i: -freq[frozenset([i])])[:60]
    regions = {}
    for i in sorted(set(affiches) | set(vus)):
        regions.setdefault(alpha.get(i, {}).get("region") or "Items", []).append((i, etiquette(i, alpha)[0]))
    vue["regions"] = sorted(regions.items(), key=lambda kv: -len(kv[1]))
    vue["lecture"] = prediction.lire_chemin(pas, connu, cat, lambda i: etiquette(i, alpha)[0])

    cle = (p["base"], p["algo"], p["minsup"])
    if cle not in _evaluations:
        train = [t for k, t in enumerate(db) if k % 5]
        test = db[::5]
        if len(test) > 1500:
            test = test[::max(1, len(test) // 500)]
        found, _, _ = extraire(train, p["algo"], p["minsup"])
        freq_train = familles(found, p["algo"]).get("frequents")
        _evaluations[cle] = prediction.evaluer(freq_train, len(train), test, lieux) if freq_train else None
    vue["evaluation"] = _evaluations[cle]


def vue_items(db, alpha, vue, page=1):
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
    presents = [(titre, groupes[cat]) for cat, titre in titres if groupes[cat]]
    if len(presents) == 1 and len(presents[0][1]) > PAR_PAGE_ITEMS:
        titre, lignes = presents[0]
        lignes.sort(key=lambda l: (-l["support"], l["code"]))
        pag = paginer(lignes, page, PAR_PAGE_ITEMS)
        vue.update(pag)
        vue["items_total"] = pag["nb"]
        presents = [(titre, pag["lignes"])]
    vue["groupes"] = presents
    vue["max"] = max(support.values())
    vue["exemple"] = [etiquette(i, alpha) for i in sorted(db[0])]
    vue["exemple_codes"] = " ".join(map(str, sorted(db[0])))


@app.route("/")
def index():
    p, erreurs = lire_params()
    db, alpha, mois = charger(p["base"])
    n = len(db)
    nom = lambda i: etiquette(i, alpha)[0]
    infos = {"n": n, "nb_items": len({i for t in db for i in t}), "longueur": sum(map(len, db)) / n if n else 0,
             "nom": bases()[p["base"]][0]}
    vue = {"nom": p["vue"] if p["vue"] in VUES else ""}

    if vue["nom"] in ("itemsets", "regles", "parcours", "prediction") and not erreurs:
        found, minsup, secs = extraire(db, p["algo"], p["minsup"])
        fam = familles(found, p["algo"])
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
                       lecture=parcours.lire_itemsets(fam, n, nom))
        elif freq is None or len(freq) > 20000:
            erreurs.append("Trop d'itemsets fréquents pour cette vue : augmentez le support minimal.")
        elif vue["nom"] == "regles":
            regles = association_rules(freq, n, p["conf"] / 100, p["lift"])
            motif = p["cherche"].lower()
            if motif:
                regles = [r for r in regles if any(motif in nom(i).lower() for i in r["x"] + r["y"])]
            vue["lecture"] = parcours.lire_regles(regles, nom)
            vue.update(paginer(regles, p["page"]))
            vue["lignes"] = [{"x": [etiquette(i, alpha) for i in r["x"]], "y": [etiquette(i, alpha) for i in r["y"]],
                              "support": r["support"], "conf": 100 * r["confiance"], "lift": r["lift"]}
                             for r in vue["lignes"]]
        elif vue["nom"] == "prediction":
            vue_prediction(p, db, alpha, freq, vue)
        else:
            vue_parcours(p, db, alpha, mois, freq, vue)

    if vue["nom"] == "items":
        vue_items(db, alpha, vue, p["page"])

    photos = lire_photos() if p["base"] == "indonesie" else {}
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

    return render_template("index.html", p=p, bases=bases(), algos=NOMS, types=TYPES, infos=infos, vue=vue,
                           erreurs=erreurs, lien=lambda **kw: lien(p, **kw), photos=photos, defauts=DEFAUTS_BASE)


@app.route("/credits")
def credits():
    return render_template("credits.html", photos=lire_photos())


@app.route("/export.csv")
def export():
    p, erreurs = lire_params()
    if erreurs:
        return Response("\n".join(erreurs), status=400, mimetype="text/plain")
    db, alpha, _ = charger(p["base"])
    found, _, _ = extraire(db, p["algo"], p["minsup"])
    choisis = familles(found, p["algo"]).get(p["type"], found)
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["itemset", "codes", "taille", "support", "support_pct"])
    for x, s in sorted(choisis.items(), key=lambda kv: (-kv[1], sorted(kv[0]))):
        noms = [etiquette(i, alpha)[0] for i in sorted(x)]
        w.writerow([" + ".join(noms), " ".join(map(str, sorted(x))), len(x), s, f"{100 * s / len(db):.2f}"])
    nom = f"{p['algo']}_{p['type']}_{p['minsup']:g}pct.csv"
    return Response("﻿" + buf.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename={nom}"})


@app.route("/upload", methods=["POST"])
def upload():
    f = request.files.get("base")
    if not f or not f.filename:
        return redirect(url_for("index"))
    nom = re.sub(r"[^A-Za-z0-9_.-]", "_", os.path.basename(f.filename))
    if not nom.endswith((".txt", ".dat")):
        nom += ".txt"
    contenu = f.read().decode("utf-8", errors="replace")
    for k, ligne in enumerate(contenu.splitlines(), 1):
        if ligne.strip() and ligne[0] not in "#%@" and not all(x.isdigit() for x in ligne.split()):
            return Response(f"Ligne {k} invalide (attendu : des entiers séparés par des espaces)\n{ligne}",
                            status=400, mimetype="text/plain; charset=utf-8")
    os.makedirs(UPLOADS, exist_ok=True)
    with open(os.path.join(UPLOADS, nom), "w", encoding="utf-8") as out:
        out.write(contenu)
    a = request.files.get("alphabet")
    if a and a.filename:
        a.save(os.path.join(UPLOADS, nom.rsplit(".", 1)[0] + ".alphabet.csv"))
    _cache.clear()
    return redirect(url_for("index", base=f"uploads/{nom}"))


if __name__ == "__main__":
    app.run(debug=False)
