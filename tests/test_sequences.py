"""Tests : python -m unittest discover tests -v"""
import random
import unittest
from collections import Counter
from itertools import combinations

from parcours import lire_mois
from sequences import contient, motifs_multi_mois, prefixspan


def sous_motifs(seq, longueur_max=4):
    out = set()

    def rec(i, motif):
        if motif:
            out.add(motif)
        if len(motif) == longueur_max:
            return
        for j in range(i, len(seq)):
            items = sorted(seq[j])
            for k in range(1, len(items) + 1):
                for e in combinations(items, k):
                    rec(j + 1, motif + (e,))

    rec(0, ())
    return out


def force_brute(seqs, minsup):
    compte = Counter(m for s in seqs for m in sous_motifs(s))
    return {m: c for m, c in compte.items() if c >= minsup}


class PrefixSpanTest(unittest.TestCase):
    def test_exemple(self):
        seqs = [[frozenset({1}), frozenset({1, 2, 3}), frozenset({1, 3})],
                [frozenset({1, 4}), frozenset({3})],
                [frozenset({5, 6}), frozenset({1, 2})],
                [frozenset({5}), frozenset({7}), frozenset({1, 6}), frozenset({3})]]
        out = prefixspan(seqs, 2)
        self.assertEqual(out, force_brute(seqs, 2))
        self.assertEqual(out[((1,), (3,))], 3)

    def test_aleatoire(self):
        rng = random.Random(4)
        for _ in range(30):
            seqs = [[frozenset(rng.sample(range(1, 7), rng.randint(1, 3))) for _ in range(rng.randint(1, 4))]
                    for _ in range(rng.randint(5, 15))]
            minsup = rng.randint(2, 4)
            self.assertEqual(prefixspan(seqs, minsup), force_brute(seqs, minsup))

    def test_base_indonesie(self):
        seqs = lire_mois("data/indonesie_mois.txt")
        motifs = prefixspan(seqs, 13)
        multi = motifs_multi_mois(motifs)
        self.assertTrue(multi)
        for m, s in multi[:20]:
            self.assertEqual(s, sum(contient(q, m) for q in seqs), m)
        for m, s in motifs.items():
            if len(m) == 1 and len(m[0]) == 1:
                self.assertEqual(s, sum(any(m[0][0] in e for e in q) for q in seqs))


if __name__ == "__main__":
    unittest.main()
