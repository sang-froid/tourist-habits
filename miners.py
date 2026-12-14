"""Apriori, Eclat, dEclat et dCharm (Zaki & Gouda, KDD 2003).

Chaque algorithme prend une liste de transactions (frozensets) et un support minimal absolu,
et renvoie {itemset: support}. dCharm ne renvoie que les itemsets fermés.

Usage : python miners.py ALGO BASE MIN_SUP   (ex. python miners.py dcharm data/indonesie_lieux.txt 0.02)
"""
import math
import sys
import time
from collections import Counter, defaultdict
from itertools import combinations, groupby


def read_db(path):
    with open(path) as f:
        return [frozenset(map(int, line.split())) for line in f if line.strip() and line[0] not in "#%@"]


def vertical(db):
    tids = defaultdict(set)
    for tid, t in enumerate(db):
        for i in t:
            tids[i].add(tid)
    return tids


def apriori(db, minsup):
    counts = Counter(i for t in db for i in t)
    level = {(i,): s for i, s in counts.items() if s >= minsup}
    out = {}
    k = 1
    txs = db
    while level:
        out.update((frozenset(x), s) for x, s in level.items())
        cands = _apriori_gen(sorted(level))
        k += 1
        if not cands:
            break
        actifs = {i for x in cands for i in x}
        suiv = []
        counts = Counter()
        for t in txs:
            if len(t) < k:
                continue
            tf = tuple(sorted(i for i in t if i in actifs))
            if len(tf) < k:
                continue
            suiv.append(tf)
            if math.comb(len(tf), k) <= len(cands):
                counts.update(c for c in combinations(tf, k) if c in cands)
            else:
                tset = frozenset(tf)
                counts.update(c for c in cands if tset.issuperset(c))
        txs = suiv
        level = {c: s for c, s in counts.items() if s >= minsup}
    return out


def _apriori_gen(frequent):
    known = set(frequent)
    cands = set()
    for _, groupe in groupby(frequent, key=lambda x: x[:-1]):
        for a, b in combinations(list(groupe), 2):
            c = a + b[-1:]
            if all(c[:i] + c[i + 1:] in known for i in range(len(c) - 2)):
                cands.add(c)
    return cands


def eclat(db, minsup):
    classe = [(frozenset([i]), t) for i, t in vertical(db).items() if len(t) >= minsup]
    classe.sort(key=lambda m: len(m[1]))
    out = {}
    _eclat_extend(classe, minsup, out)
    return out


def _eclat_extend(classe, minsup, out):
    for i, (X, tX) in enumerate(classe):
        out[X] = len(tX)
        nouvelle = []
        for Y, tY in classe[i + 1:]:
            tXY = tX & tY
            if len(tXY) >= minsup:
                nouvelle.append((X | Y, tXY))
        if nouvelle:
            _eclat_extend(nouvelle, minsup, out)


def declat(db, minsup):
    classe = [(frozenset([i]), t, len(t)) for i, t in vertical(db).items() if len(t) >= minsup]
    classe.sort(key=lambda m: m[2])
    out = {}
    _declat_extend(classe, minsup, out, tidsets=True)
    return out


def _declat_extend(classe, minsup, out, tidsets):
    # Au premier niveau les membres portent t(X) ; ensuite d(X) = t(P) - t(X).
    for i, (X, eX, sX) in enumerate(classe):
        out[X] = sX
        nouvelle = []
        for Y, eY, sY in classe[i + 1:]:
            d = eX - eY if tidsets else eY - eX
            s = sX - len(d)
            if s >= minsup:
                nouvelle.append((X | Y, d, s))
        if nouvelle:
            _declat_extend(nouvelle, minsup, out, tidsets=False)


def declat_bascule(db, minsup):
    # Une classe garde ses tidsets tant que ses diffsets seraient plus gros (|d(PXY)| = σ(PX) - σ(PXY)).
    classe = [(frozenset([i]), t, len(t)) for i, t in vertical(db).items() if len(t) >= minsup]
    classe.sort(key=lambda m: m[2])
    out = {}
    _bascule_extend(classe, minsup, out, tidsets=True)
    return out


def _bascule_extend(classe, minsup, out, tidsets):
    for i, (X, eX, sX) in enumerate(classe):
        out[X] = sX
        nouvelle = []
        for Y, eY, sY in classe[i + 1:]:
            if tidsets:
                e = eX & eY
                s = len(e)
            else:
                e = eY - eX
                s = sX - len(e)
            if s >= minsup:
                nouvelle.append((X | Y, e, s))
        if not nouvelle:
            continue
        enfants_tid = tidsets
        if tidsets and sum(sX - s for _, _, s in nouvelle) < sum(s for _, _, s in nouvelle):
            nouvelle = [(Z, eX - t, s) for Z, t, s in nouvelle]
            enfants_tid = False
        _bascule_extend(nouvelle, minsup, out, tidsets=enfants_tid)


def dcharm(db, minsup):
    classe = [[frozenset([i]), t, len(t)] for i, t in vertical(db).items() if len(t) >= minsup]
    classe.sort(key=lambda m: m[2])
    closed = defaultdict(list)
    _dcharm_extend(classe, minsup, closed, tidsets=True)
    return {x: s for s, xs in closed.items() for x in xs}


def _dcharm_extend(classe, minsup, closed, tidsets):
    for i, membre in enumerate(classe):
        if membre is None:
            continue
        X, eX, sX = membre
        nouvelle = []
        for j in range(i + 1, len(classe)):
            if classe[j] is None:
                continue
            Y, eY, sY = classe[j]
            d = eX - eY if tidsets else eY - eX
            s = sX - len(d)
            if s < minsup:
                continue
            if s == sX:
                X = X | Y
                if s == sY:
                    classe[j] = None
            elif s == sY:
                classe[j] = None
                nouvelle.append([X | Y, d, s])
            else:
                nouvelle.append([X | Y, d, s])
        # X a pu grossir après la création de certains membres.
        nouvelle = [[Z | X, dZ, sZ] for Z, dZ, sZ in nouvelle]
        if nouvelle:
            nouvelle.sort(key=lambda m: m[2])
            _dcharm_extend(nouvelle, minsup, closed, tidsets=False)
        if not any(X <= c for c in closed[sX]):
            closed[sX].append(X)


ALGOS = {"apriori": apriori, "eclat": eclat, "declat": declat, "dcharm": dcharm}


def extraire(db, algo, min_sup):
    """Renvoie ({itemset: support}, support absolu, secondes d'extraction). min_sup est relatif."""
    # -1e-9 : 0.07 * 100 vaut 7.000000000000001 en flottant.
    minsup = max(1, math.ceil(min_sup * len(db) - 1e-9))
    start = time.perf_counter()
    found = ALGOS[algo](db, minsup)
    return found, minsup, time.perf_counter() - start


def run(algo, path, min_sup):
    """Renvoie ([(items triés, support)] par support décroissant, secondes d'extraction). min_sup est relatif."""
    if algo.lower() not in ALGOS:
        raise ValueError(f"algo inconnu : {algo!r} (choix : {', '.join(ALGOS)})")
    if not 0 < min_sup <= 1:
        raise ValueError(f"min_sup doit être dans ]0, 1], reçu {min_sup}")
    found, _, secs = extraire(read_db(path), algo.lower(), min_sup)
    patterns = sorted(((tuple(sorted(x)), s) for x, s in found.items()), key=lambda p: (-p[1], p[0]))
    return patterns, secs


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__.strip().splitlines()[-1])
    patterns, secs = run(sys.argv[1], sys.argv[2], float(sys.argv[3]))
    for items, sup in patterns:
        print(" ".join(map(str, items)), "#SUP:", sup)
    print(f"# {len(patterns)} patterns en {secs:.3f} s", file=sys.stderr)
