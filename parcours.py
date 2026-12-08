"""Parcours des touristes : arbres des combinaisons et des mois, ordre des visites."""
from collections import Counter


def lire_mois(path):
    """Une ligne par transaction, les items groupés par mois et séparés par « | »."""
    with open(path) as f:
        return [[frozenset(map(int, g.split())) for g in ligne.split("|")] for ligne in f if ligne.strip()]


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
