"""Interface web du projet. Lancer avec `python app.py` puis ouvrir http://127.0.0.1:5000"""
import base64
import csv
import io
import math
import os
import re
import time

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from flask import Flask, Response, redirect, render_template, request, url_for
from matplotlib.ticker import FuncFormatter, LogLocator, NullFormatter, NullLocator

from miners import ALGOS, read_db
from regles import association_rules, expand_closed, read_alphabet

ICI = os.path.dirname(os.path.abspath(__file__))
NOMS = {"apriori": "Apriori", "eclat": "Eclat", "declat": "dEclat", "dcharm": "dCharm"}
COULEURS = {"apriori": "#3b82f6", "eclat": "#f97316", "declat": "#14b8a6", "dcharm": "#eab308"}
MARQUEURS = {"apriori": "o", "eclat": "s", "declat": "^", "dcharm": "D"}
LIMITE_LIGNES = 300

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024
_cache = {}


def bases():
    out = {
        "indonesie": ("Séjours en Indonésie", "indonesie_lieux.txt", "alphabet_lieux.csv"),
        "article": ("Exemple de l'article", "exemple_article.txt", "alphabet_article.csv"),
    }
    for dossier in ("datasets", "uploads"):
        chemin = os.path.join(ICI, dossier)
        if not os.path.isdir(chemin):
            continue
        for f in sorted(os.listdir(chemin)):
            if f.endswith((".txt", ".dat")):
                alpha = f"{dossier}/{f.rsplit('.', 1)[0]}.alphabet.csv"
                out[f"{dossier}/{f}"] = (f, f"{dossier}/{f}", alpha if os.path.exists(os.path.join(ICI, alpha)) else None)
    return out


def charger(base_id):
    _, path, alpha_path = bases()[base_id]
    path = os.path.join(ICI, path)
    cle = (path, os.path.getmtime(path))
    if cle not in _cache:
        alpha = read_alphabet(os.path.join(ICI, alpha_path)) if alpha_path else {}
        _cache[cle] = (read_db(path), alpha)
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


def extraire(db, algo, pct):
    minsup = max(1, math.ceil(pct / 100 * len(db) - 1e-9))
    t0 = time.perf_counter()
    found = ALGOS[algo](db, minsup)
    return found, minsup, time.perf_counter() - t0


def lire_nombre(valeur, defaut, bas, haut):
    try:
        v = float(str(valeur).replace(",", "."))
    except ValueError:
        return defaut, False
    return (v, True) if bas <= v <= haut else (defaut, False)


def lire_params():
    a = request.args
    p = {"base": a.get("base", "indonesie"), "algo": a.get("algo", "dcharm"), "vue": a.get("vue", ""),
         "cherche": a.get("cherche", "").strip(), "supports": a.get("supports", "20 10 5 2 1 0.5 0.2 0.1")}
    erreurs = []
    if p["base"] not in bases():
        erreurs.append(f"Base inconnue : {p['base']}")
        p["base"] = "indonesie"
    if p["algo"] not in ALGOS:
        erreurs.append(f"Algorithme inconnu : {p['algo']}")
        p["algo"] = "dcharm"
    for champ, defaut, bas, haut in (("minsup", 1.0, 0.001, 100), ("conf", 30.0, 0, 100), ("lift", 1.2, 0, 1000),
                                     ("taille", 1, 1, 50)):
        p[champ], ok = lire_nombre(a.get(champ, defaut), defaut, bas, haut)
        if not ok:
            erreurs.append(f"Valeur invalide pour {champ} : {a.get(champ)!r}")
    p["taille"] = int(p["taille"])
    return p, erreurs


def lien(p, **changes):
    q = {k: p[k] for k in ("base", "algo", "minsup", "taille", "cherche", "conf", "lift", "vue")}
    q.update(changes)
    return url_for("index", **{k: (f"{v:g}" if isinstance(v, float) else v) for k, v in q.items() if v != ""})


def courbe(db, supports):
    lignes = []
    for s in sorted(supports, reverse=True):
        ligne = {"support": s}
        for algo in ALGOS:
            found, _, secs = extraire(db, algo, s)
            ligne[algo] = (secs, len(found))
        ligne["meilleur"] = min(ALGOS, key=lambda a: ligne[a][0])
        lignes.append(ligne)

    fig, ax = plt.subplots(figsize=(9, 3.4), dpi=130)
    xs = [l["support"] for l in lignes]
    for algo in ALGOS:
        ax.plot(xs, [max(l[algo][0], 1e-5) * 1000 for l in lignes], color=COULEURS[algo], marker=MARQUEURS[algo],
                linewidth=2, markersize=5.5, label=NOMS[algo])
    ax.set_yscale("log")
    if len(xs) > 1 and max(xs) / min(xs) > 10:
        ax.set_xscale("log")
    ax.set_xticks(xs)
    ax.xaxis.set_minor_locator(NullLocator())
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g} %"))
    ax.yaxis.set_major_locator(LogLocator(subs=(1, 2, 5)))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    ax.yaxis.set_minor_formatter(NullFormatter())
    ax.invert_xaxis()
    ax.set_xlabel("support minimal", color="#64748b", fontsize=9)
    ax.set_ylabel("temps (ms)", color="#64748b", fontsize=9)
    ax.tick_params(colors="#64748b", labelsize=8)
    ax.grid(True, color="#e2e8f0")
    for cote in ("top", "right"):
        ax.spines[cote].set_visible(False)
    for cote in ("left", "bottom"):
        ax.spines[cote].set_color("#cbd5e1")
    ax.legend(frameon=False, fontsize=8, ncols=4, loc="upper left", bbox_to_anchor=(0, 1.12))
    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    plt.close(fig)
    return lignes, base64.b64encode(buf.getvalue()).decode()


@app.route("/")
def index():
    p, erreurs = lire_params()
    db, alpha = charger(p["base"])
    n = len(db)
    infos = {"n": n, "nb_items": len({i for t in db for i in t}), "longueur": sum(map(len, db)) / n if n else 0,
             "nom": bases()[p["base"]][0]}
    vue = {"nom": p["vue"]}

    if p["vue"] in ("itemsets", "regles") and not erreurs:
        found, minsup, secs = extraire(db, p["algo"], p["minsup"])
        vue.update(minsup=minsup, secs=secs, total=len(found))
        if p["vue"] == "itemsets":
            motif = p["cherche"].lower()
            lignes = []
            for x, s in sorted(found.items(), key=lambda kv: (-kv[1], sorted(kv[0]))):
                if len(x) < p["taille"]:
                    continue
                items = [etiquette(i, alpha) for i in sorted(x)]
                if motif and not any(motif in nom.lower() for nom, _, _ in items):
                    continue
                lignes.append({"pastilles": items, "support": s, "pct": 100 * s / n})
            vue.update(lignes=lignes[:LIMITE_LIGNES], nb=len(lignes),
                       max=lignes[0]["support"] if lignes else 1)
        else:
            freq = expand_closed(found) if p["algo"] == "dcharm" else found
            if len(freq) > 20000:
                erreurs.append(f"{len(freq)} itemsets : trop pour calculer les règles ici, augmentez le support.")
            else:
                regles = association_rules(freq, n, p["conf"] / 100, p["lift"])
                vue["nb"] = len(regles)
                vue["regles"] = [{"x": [etiquette(i, alpha) for i in r["x"]], "y": [etiquette(i, alpha) for i in r["y"]],
                                  "support": r["support"], "pct": r["support_pct"], "conf": 100 * r["confiance"],
                                  "lift": r["lift"]} for r in regles[:LIMITE_LIGNES]]

    if p["vue"] == "comparer" and not erreurs:
        try:
            sup = [float(s.replace(",", ".")) for s in re.split(r"[;\s]+", p["supports"]) if s]
            if not sup or any(not 0 < s <= 100 for s in sup):
                raise ValueError
            vue["lignes"], vue["png"] = courbe(db, sup[:10])
        except ValueError:
            erreurs.append("Supports invalides : des pourcentages séparés par des espaces, par exemple 10 5 1.")

    return render_template("index.html", p=p, bases=bases(), algos=NOMS, infos=infos, vue=vue, erreurs=erreurs,
                           lien=lambda **kw: lien(p, **kw), limite=LIMITE_LIGNES)


@app.route("/export.csv")
def export():
    p, erreurs = lire_params()
    if erreurs:
        return Response("\n".join(erreurs), status=400, mimetype="text/plain")
    db, alpha = charger(p["base"])
    found, _, _ = extraire(db, p["algo"], p["minsup"])
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["itemset", "codes", "taille", "support", "support_pct"])
    for x, s in sorted(found.items(), key=lambda kv: (-kv[1], sorted(kv[0]))):
        noms = [etiquette(i, alpha)[0] for i in sorted(x)]
        w.writerow([" + ".join(noms), " ".join(map(str, sorted(x))), len(x), s, f"{100 * s / len(db):.2f}"])
    nom = f"{p['algo']}_{p['minsup']:g}pct.csv"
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
    dossier = os.path.join(ICI, "uploads")
    os.makedirs(dossier, exist_ok=True)
    with open(os.path.join(dossier, nom), "w", encoding="utf-8") as out:
        out.write(contenu)
    a = request.files.get("alphabet")
    if a and a.filename:
        a.save(os.path.join(dossier, nom.rsplit(".", 1)[0] + ".alphabet.csv"))
    _cache.clear()
    return redirect(url_for("index", base=f"uploads/{nom}"))


if __name__ == "__main__":
    app.run(debug=False)
