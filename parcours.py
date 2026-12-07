"""Vues hiérarchiques des parcours et phrases d'interprétation affichées dans l'interface."""
from collections import Counter


def lire_mois(path):
    """Une ligne par transaction, les items groupés par mois et séparés par « | »."""
    with open(path) as f:
        return [[frozenset(map(int, g.split())) for g in ligne.split("|")] for ligne in f if ligne.strip()]


def fmt(x, d=0):
    return f"{x:,.{d}f}".replace(",", " ").replace(".", ",")


def arbre_combinaisons(freq, n, racine, candidats, largeurs=(6, 4, 3)):
    """Chaque niveau ajoute un item à l'itemset du parent ; on garde les suites les plus fréquentes."""
    def noeud(s, niveau):
        suite = sorted(((x, freq[s | {x}]) for x in candidats if x not in s and s | {x} in freq), key=lambda p: -p[1])
        garde = suite[:largeurs[niveau]] if niveau < len(largeurs) else []
        enfants = []
        for x, sup in garde:
            e = noeud(s | {x}, niveau + 1)
            e.update(item=x, part=sup / freq[s], lift=sup / freq[s] / (freq[frozenset([x])] / n))
            enfants.append(e)
        return {"support": freq[s], "pct": 100 * freq[s] / n, "enfants": enfants, "autres": len(suite) - len(garde)}

    r = noeud(frozenset([racine]), 0)
    r.update(item=racine, part=1.0)
    return r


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


def arbre_chronologique(sequences, largeurs=(6, 4, 3)):
    """Chaque niveau est un mois du séjour ; un nœud regroupe les séjours qui ont visité les mêmes lieux ce mois-là."""
    def noeud(groupe, niveau):
        compte = Counter(s[niveau] for s in groupe if len(s) > niveau)
        garde = compte.most_common(largeurs[niveau]) if niveau < len(largeurs) else []
        enfants = []
        for etape, c in garde:
            e = noeud([s for s in groupe if len(s) > niveau and s[niveau] == etape], niveau + 1)
            e.update(etape=etape, mois=niveau + 1, part=c / len(groupe))
            enfants.append(e)
        return {"support": len(groupe), "enfants": enfants, "autres": sum(compte.values()) - sum(c for _, c in garde)}

    r = noeud(sequences, 0)
    r["part"] = 1.0
    return r


def ordre(sequences, regroupe=lambda i: i, minimum=10):
    """Pour chaque paire, combien de séjours voient l'un avant l'autre (premier mois de visite de chacun)."""
    avant = Counter()
    for s in sequences:
        premier = {}
        for k, g in enumerate(s):
            for i in g:
                premier.setdefault(regroupe(i), k)
        for a, ka in premier.items():
            for b, kb in premier.items():
                if ka < kb:
                    avant[a, b] += 1
    lignes = []
    for a, b in {tuple(sorted(p, key=str)) for p in avant}:
        ab, ba = avant[a, b], avant[b, a]
        if ab + ba >= minimum:
            if ba > ab:
                a, b, ab, ba = b, a, ba, ab
            lignes.append({"a": a, "b": b, "ab": ab, "ba": ba, "part": ab / (ab + ba)})
    return sorted(lignes, key=lambda l: -(l["ab"] + l["ba"]))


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
