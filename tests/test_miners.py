"""Tests : python -m unittest discover tests -v"""
import math
import os
import random
import tempfile
import unittest
from collections import Counter
from itertools import combinations

from miners import apriori, dcharm, declat, declat_bascule, eclat, read_db, run
from prediction import chemin, suggestions
from familles import fermes_et_maximaux

A, C, D, T, W = 1, 2, 3, 4, 5
PAPER = [frozenset(t) for t in ([A, C, T, W], [C, D, W], [A, C, T, W], [A, C, D, W], [A, C, D, T, W], [C, D, T])]


def brute_force(db, minsup):
    counts = Counter()
    for t in db:
        for k in range(1, len(t) + 1):
            counts.update(frozenset(c) for c in combinations(sorted(t), k))
    return {x: s for x, s in counts.items() if s >= minsup}


def closed_of(freq):
    return {x: s for x, s in freq.items() if not any(x < y and s == sy for y, sy in freq.items())}


class PaperExample(unittest.TestCase):
    def test_apriori(self):
        self.assertEqual(apriori(PAPER, 3), brute_force(PAPER, 3))

    def test_eclat(self):
        self.assertEqual(eclat(PAPER, 3), brute_force(PAPER, 3))

    def test_declat(self):
        self.assertEqual(declat(PAPER, 3), brute_force(PAPER, 3))

    def test_declat_bascule(self):
        self.assertEqual(declat_bascule(PAPER, 3), brute_force(PAPER, 3))

    def test_dcharm(self):
        expected = {frozenset(x): s for x, s in [((C,), 6), ((C, W), 5), ((C, D), 4), ((C, T), 4),
                                                 ((A, C, W), 4), ((C, D, W), 3), ((A, C, T, W), 3)]}
        self.assertEqual(dcharm(PAPER, 3), expected)
        self.assertEqual(expected, closed_of(brute_force(PAPER, 3)))

    def test_fermes_et_maximaux(self):
        fermes, maximaux = fermes_et_maximaux(brute_force(PAPER, 3))
        self.assertEqual(fermes, dcharm(PAPER, 3))
        self.assertEqual(maximaux, {frozenset([A, C, T, W]): 3, frozenset([C, D, W]): 3})


class RandomBases(unittest.TestCase):
    def bases(self):
        rng = random.Random(4)
        for _ in range(30):
            db = [frozenset(rng.sample(range(1, 9), rng.randint(1, 6))) for _ in range(rng.randint(5, 25))]
            yield db, rng.randint(1, 5)

    def check(self, algo, closed=False):
        for db, minsup in self.bases():
            expected = brute_force(db, minsup)
            self.assertEqual(algo(db, minsup), closed_of(expected) if closed else expected, (db, minsup))

    def test_apriori(self):
        self.check(apriori)

    def test_eclat(self):
        self.check(eclat)

    def test_declat(self):
        self.check(declat)

    def test_dcharm(self):
        self.check(dcharm, closed=True)

    def test_declat_bascule(self):
        self.check(declat_bascule)

    def test_declat_bascule_creux(self):
        rng = random.Random(7)
        for _ in range(30):
            db = [frozenset(rng.sample(range(1, 31), rng.randint(1, 4))) for _ in range(rng.randint(20, 60))]
            minsup = rng.randint(1, 3)
            self.assertEqual(declat_bascule(db, minsup), brute_force(db, minsup), (db, minsup))


class IndonesiaBase(unittest.TestCase):
    db = read_db("data/indonesie_lieux.txt")
    minsup = math.ceil(0.02 * len(db))
    expected = brute_force(db, minsup)

    def test_frequent(self):
        for algo in (apriori, eclat, declat, declat_bascule):
            with self.subTest(algo=algo.__name__):
                self.assertEqual(algo(self.db, self.minsup), self.expected)

    def test_closed(self):
        self.assertEqual(dcharm(self.db, self.minsup), closed_of(self.expected))


class Run(unittest.TestCase):
    def setUp(self):
        fd, self.path = tempfile.mkstemp(suffix=".txt")
        with os.fdopen(fd, "w") as f:
            f.write("# base de l'article\n" + "\n".join(" ".join(map(str, sorted(t))) for t in PAPER) + "\n")

    def tearDown(self):
        os.remove(self.path)

    def test_output_shape(self):
        patterns, secs = run("dCharm", self.path, 0.5)
        self.assertEqual(patterns[0], ((C,), 6))
        self.assertEqual(len(patterns), 7)
        self.assertEqual([s for _, s in patterns], sorted((s for _, s in patterns), reverse=True))
        self.assertGreaterEqual(secs, 0)

    def test_bad_arguments(self):
        with self.assertRaises(ValueError):
            run("fpgrowth", self.path, 0.5)
        with self.assertRaises(ValueError):
            run("apriori", self.path, 0)


class Prediction(unittest.TestCase):
    freq = brute_force(PAPER, 1)

    def test_chemin(self):
        """Qui a A a toujours C et W : le chemin les propose, avec une confiance de 100 %."""
        pas = chemin(self.freq, len(PAPER), {A}, [C, D, T, W], etapes=2)
        self.assertEqual({p["choix"]["item"] for p in pas}, {C, W})
        self.assertEqual([p["choix"]["confiance"] for p in pas], [1.0, 1.0])

    def test_regle_la_plus_specifique(self):
        """Avec A et D connus, T ne vient qu'une fois sur deux : la règle {A, D} → T l'emporte sur A → T (3/4)."""
        t = next(s for s in suggestions(self.freq, len(PAPER), {A, D}, [C, T, W], nb=3) if s["item"] == T)
        self.assertEqual((t["si"], t["confiance"]), (frozenset({A, D}), 0.5))

    def test_sans_information(self):
        """Sans rien savoir, on propose le plus fréquent : C est dans les 6 transactions."""
        s = suggestions(self.freq, len(PAPER), set(), [A, C, D, T, W], nb=1)[0]
        self.assertEqual((s["item"], s["confiance"], s["si"]), (C, 1.0, frozenset()))


if __name__ == "__main__":
    unittest.main()
