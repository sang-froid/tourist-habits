"""Tout ce qui transforme des codes et des nombres en mots : noms des items, format des nombres,
phrases d'interprétation affichées dans l'interface."""
import csv
from collections import Counter

NOMS = {"apriori": "Apriori", "eclat": "Eclat", "declat": "dEclat", "dcharm": "dCharm"}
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


def fmt(x, d=0):
    """Nombre au format français : 3 815 ; 4,3 ; 0,5."""
    texte = f"{x:,g}" if d is None else f"{x:,.{d}f}"
    return texte.replace(",", " ").replace(".", ",")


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


def read_alphabet(path):
    """{code: ligne du CSV}. Sans colonne « lieu », le nom est pris dans la 2e colonne."""
    with open(path, encoding="utf-8-sig") as f:
        lecteur = csv.DictReader(f)
        cols = lecteur.fieldnames or []
        out = {}
        for r in lecteur:
            if "lieu" not in r and len(cols) > 1:
                r["lieu"] = r[cols[1]]
            out[int(r["code"])] = r
        return out


def lire_combinaisons(freq, n, racine, candidats, nom):
    r = frozenset([racine])
    sr = freq[r]
    phrases = [f"**{nom(racine)}** figure dans {fmt(sr)} transactions sur {fmt(n)} ({fmt(100 * sr / n, 1)} %)."]
    suite = [(x, freq[r | {x}]) for x in candidats if x != racine and r | {x} in freq]
    if not suite:
        return phrases + ["Aucun autre item ne l'accompagne assez souvent à ce support : baissez le support minimal."]
    lift = {x: s / sr / (freq[frozenset([x])] / n) for x, s in suite}
    x, s = max(suite, key=lambda p: p[1])
    phrase = f"Le plus souvent, on y associe **{nom(x)}** : {fmt(100 * s / sr)} % de ces transactions le contiennent aussi"
    if 0.9 <= lift[x] <= 1.1:
        phrase += f", mais c'est à peu près sa fréquence partout (lift {fmt(lift[x], 2)}) : ce lien vient de sa popularité"
    phrases.append(phrase + ".")
    fort = max(lift, key=lift.get)
    if lift[fort] >= 1.2:
        phrases.append(f"L'association la plus marquée est avec **{nom(fort)}** : lift {fmt(lift[fort], 2)}, "
                       f"soit {fmt(lift[fort], 1)} fois plus souvent que dans l'ensemble de la base.")
    faible = min(lift, key=lift.get)
    if lift[faible] <= 0.85:
        phrases.append(f"À l'inverse, **{nom(faible)}** y est moins présent qu'ailleurs (lift {fmt(lift[faible], 2)}) : "
                       "les deux se combinent peu.")
    autorises = set(candidats) | {racine}
    long = max((z for z in freq if racine in z and z <= autorises), key=lambda z: (len(z), freq[z]))
    if len(long) > 2:
        reste = " + ".join(nom(i) for i in sorted(long - r, key=lambda i: -freq[frozenset([i])]))
        phrases.append(f"La plus longue combinaison encore fréquente ajoute {reste} ({fmt(freq[long])} transactions).")
    return phrases


def lire_chronologie(sequences, n, paires, villes, nom, filtre=None):
    m = len(sequences)
    if filtre is None:
        phrases = [f"{fmt(m)} séjours sur {fmt(n)} ({fmt(100 * m / n, 1)} %) s'étalent sur plusieurs mois : ce sont les "
                   "seuls dont on connaît l'ordre. Les autres ont toutes leurs visites dans le même mois."]
    else:
        phrases = [f"{fmt(m)} séjours passant par **{nom(filtre)}** s'étalent sur plusieurs mois : seuls ceux-là "
                   "donnent un ordre de visite."]
    if not m:
        return phrases
    debut, c = Counter(s[0] for s in sequences).most_common(1)[0]
    phrases.append(f"Le premier mois, le cas le plus courant est **{' + '.join(nom(i) for i in sorted(debut))}** "
                   f"({fmt(c)} séjours, {fmt(100 * c / m)} %).")
    if paires:
        p = paires[0]
        phrase = (f"Pour la paire la plus fréquente, {nom(p['a'])} vient en premier dans {p['ab']} séjours "
                  f"et {nom(p['b'])} dans {p['ba']}")
        phrases.append(phrase + (" : aucun sens de visite ne domine." if p["part"] < 0.6 else "."))
        nettes = [q for q in paires if q["ab"] + q["ba"] >= 15 and q["part"] >= 0.65]
        if nettes:
            q = max(nettes, key=lambda q: q["part"])
            phrases.append(f"L'ordre le plus net : **{nom(q['a'])}** avant **{nom(q['b'])}** dans "
                           f"{fmt(100 * q['part'])} % des cas ({q['ab']} séjours contre {q['ba']}).")
        else:
            phrases.append("Aucune paire fréquente n'a d'ordre net (65 % ou plus dans un sens) : les touristes "
                           "combinent les lieux sans itinéraire type.")
    for v in villes[:2]:
        phrases.append(f"Entre villes : {v['a']} puis {v['b']} dans {v['ab']} séjours, l'inverse dans {v['ba']}.")
    return phrases


def lire_itemsets(familles, n, nom):
    f, c, m = (familles.get(k) for k in ("frequents", "fermes", "maximaux"))
    phrases = []
    if f is not None:
        phrases.append(f"À ce support : {fmt(len(f))} itemsets fréquents, dont {fmt(len(c))} fermés et {fmt(len(m))} maximaux. "
                       "Les fermés résument les fréquents sans perte (même support) ; les maximaux sont les combinaisons "
                       "les plus longues qui restent fréquentes.")
        if f and len(c) / len(f) > 0.9:
            phrases.append("Presque tous les fréquents sont fermés : aucun item n'accompagne systématiquement un autre.")
        elif f:
            phrases.append(f"dCharm réduit la sortie de {fmt(100 * (1 - len(c) / len(f)))} % : certains items "
                           "apparaissent toujours ensemble.")
    tous = f if f is not None else c
    paires = [(x, s) for x, s in tous.items() if len(x) >= 2]
    if paires:
        x, s = max(paires, key=lambda p: p[1])
        phrases.append(f"La combinaison la plus fréquente de deux items ou plus est **{' + '.join(nom(i) for i in sorted(x))}** : "
                       f"{fmt(s)} transactions ({fmt(100 * s / n, 1)} %).")
    if m:
        x = max(m, key=lambda z: (len(z), m[z]))
        if len(x) > 2:
            phrases.append(f"Le plus long itemset maximal compte {len(x)} items : "
                           f"{' + '.join(nom(i) for i in sorted(x))} ({fmt(m[x])} transactions).")
    return phrases


def lire_regles(regles, nom):
    if not regles:
        return []
    texte = lambda items: " + ".join(nom(i) for i in items)
    r = regles[0]
    phrases = [f"Règle la plus marquée : quand une transaction contient **{texte(r['x'])}**, elle contient aussi "
               f"**{texte(r['y'])}** dans {fmt(100 * r['confiance'])} % des cas, soit {fmt(r['lift'], 1)} fois plus "
               f"souvent qu'en moyenne ({fmt(r['support'])} transactions)."]
    s = max(regles, key=lambda q: (q["confiance"], q["support"]))
    if s is not r:
        phrases.append(f"Règle la plus sûre : {texte(s['x'])} → {texte(s['y'])}, confiance {fmt(100 * s['confiance'])} % "
                       f"(lift {fmt(s['lift'], 2)}).")
    return phrases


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
