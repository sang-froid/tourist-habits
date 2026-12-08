"""Prédire les prochains lieux d'un touriste avec les règles X → lieu tirées des itemsets fréquents."""
from itertools import combinations

from parcours import fmt


def sous_ensembles(freq, connu):
    """Les sous-ensembles fréquents de ce que l'on sait du touriste, l'ensemble vide compris."""
    items = [i for i in sorted(connu) if frozenset([i]) in freq]
    out = [frozenset()]
    if not items:
        return out
    if len(items) <= 12 and (1 << len(items)) <= len(freq):
        for k in range(1, len(items) + 1):
            out += [x for x in map(frozenset, combinations(items, k)) if x in freq]
        return out
    connu_fs = frozenset(items)
    trouves = [x for x in freq if x and x <= connu_fs]
    trouves.sort(key=lambda x: (len(x), sorted(x)))
    return out + trouves


def suggestions(freq, n, connu, candidats, nb=3):
    """Pour chaque lieu pas encore visité, la règle X → lieu la plus spécifique, X pris dans ce que l'on sait.

    La plus spécifique (le plus grand X encore fréquent avec le lieu) tient compte de tout ce que l'on sait,
    y compris ce qui écarte le lieu ; à taille égale, la plus confiante. Avec X vide, la confiance est la
    simple popularité du lieu : il y a toujours une proposition."""
    subs = sous_ensembles(freq, connu)
    out = []
    for c in candidats:
        if c in connu or frozenset([c]) not in freq:
            continue
        meilleure = None
        for x in subs:
            s = freq.get(x | {c})
            if s is None:
                continue
            conf = s / (freq[x] if x else n)
            if meilleure is None or (len(x), conf) > (len(meilleure[1]), meilleure[0]):
                meilleure = (conf, x, s)
        conf, x, s = meilleure
        out.append({"item": c, "confiance": conf, "si": x, "support": s,
                    "lift": conf / (freq[frozenset([c])] / n)})
    out.sort(key=lambda d: (-d["confiance"], -d["support"]))
    return out[:nb]


def chemin(freq, n, connu, candidats, etapes=3, nb=3):
    """À chaque étape on retient le lieu le plus probable, puis on le considère comme visité."""
    connu = set(connu)
    pas = []
    for _ in range(etapes):
        options = suggestions(freq, n, connu, candidats, nb)
        if not options:
            break
        pas.append({"choix": options[0], "autres": options[1:]})
        connu.add(options[0]["item"])
    return pas


def evaluer(freq, n, test, candidats, nb=3):
    """On cache un lieu de chaque séjour de test et on le prédit à partir du reste du séjour.

    Comparaison avec la popularité seule : proposer les lieux les plus visités pas encore vus."""
    candidats = set(candidats)
    freq_candidats = [c for c in candidats if frozenset([c]) in freq]
    populaires = sorted(freq_candidats, key=lambda i: -freq[frozenset([i])])
    essais, regles, popularite = 0, [0, 0], [0, 0]
    for k, t in enumerate(test):
        lieux = sorted(i for i in t if i in candidats)
        if len(lieux) < 2:
            continue
        cache = lieux[k % len(lieux)]
        connu = set(t) - {cache}
        for compte, prevus in ((regles, [s["item"] for s in suggestions(freq, n, connu, freq_candidats, nb)]),
                               (popularite, [i for i in populaires if i not in connu][:nb])):
            compte[0] += prevus[:1] == [cache]
            compte[1] += cache in prevus
        essais += 1
    taux = lambda c: [100 * v / essais for v in c] if essais else [0, 0]
    return {"essais": essais, "regles": taux(regles), "popularite": taux(popularite), "nb": nb}


def lire_chemin(pas, connu, categorie, nom):
    """Phrases d'interprétation du chemin prévu ; categorie donne lieu, continent ou mode pour chaque item."""
    if not pas:
        return ["Aucun lieu à proposer : tous les lieux fréquents sont déjà dans le séjour."]
    profil = [nom(i) for i in sorted(connu) if categorie[i] != "lieu"]
    vus = [nom(i) for i in sorted(connu) if categorie[i] == "lieu"]
    qui = "Pour un touriste" + (f" ({', '.join(profil)})" if profil else "")
    qui += f" qui a déjà visité {' et '.join(vus)}" if vus else " qui n'a encore rien visité"
    c = pas[0]["choix"]
    if c["si"]:
        phrases = [f"{qui}, le lieu suivant le plus probable est **{nom(c['item'])}** : {fmt(100 * c['confiance'])} % des "
                   f"séjours qui contiennent {' + '.join(nom(i) for i in sorted(c['si']))} l'incluent aussi "
                   f"(lift {fmt(c['lift'], 2)})."]
    else:
        phrases = [f"{qui}, aucune règle plus précise ne s'applique : on propose le lieu le plus visité, "
                   f"**{nom(c['item'])}** ({fmt(100 * c['confiance'])} % des séjours)."]
    if len(pas) > 1:
        etapes = " → ".join(nom(e["choix"]["item"]) for e in pas)
        confiances = ", ".join(f"{fmt(100 * e['choix']['confiance'])} %" for e in pas)
        phrases.append(f"Parcours proposé : **{etapes}**. Chaque étape suppose les précédentes faites ; "
                       f"confiance de chaque étape : {confiances}.")
    propre = max((e["choix"] for e in pas), key=lambda c: c["lift"])
    if propre["lift"] >= 1.2:
        phrases.append(f"**{nom(propre['item'])}** est {fmt(propre['lift'], 1)} fois plus probable pour ce touriste "
                       "que pour un touriste quelconque : c'est l'étape la plus propre à son profil.")
    else:
        phrases.append("Aucune étape n'est nettement plus probable que pour un touriste quelconque (lift proche de 1) : "
                       "le chemin suit surtout la popularité des lieux.")
    return phrases
