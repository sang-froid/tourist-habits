# Tourist Habits

Projet final de Data Mining, Master IFRI, groupe 4.

On implémente dEclat et dCharm (Zaki et Gouda, [Fast Vertical Mining Using Diffsets](https://www.philippe-fournier-viger.com/spmf/dEclat_dCharm.pdf), KDD 2003) et on les compare à Apriori et Eclat. Les algorithmes sont appliqués aux séjours de touristes en Indonésie (Bali, Malang, Yogyakarta) pour trouver les lieux visités ensemble, les profils de voyageurs associés à chaque lieu et l'ordre des visites.

## Installation

Il faut Python 3.10 ou plus.

```
pip install -r requirements.txt
```

L'interface n'utilise que Flask. Pour `scripts/analyse.py` et `scripts/bench.py`, il faut aussi installer `matplotlib` et `numpy`.

## Utilisation

```
python app.py                                          # interface sur http://127.0.0.1:5000
python miners.py dcharm data/indonesie_lieux.txt 0.01  # extraction en ligne de commande
python -m scripts.build_base                           # reconstruit la base à partir du zip
python -m scripts.analyse                              # règles, packages et figures
python -m scripts.bench indonesie                      # temps selon le support
python -m unittest discover tests -v                   # tests
```

Sous Windows, `scripts/bench.py` ne coupe pas les exécutions au bout de 60 s, car `SIGALRM` n'existe que sous Linux.

Les jeux FIMI (`chess`, `mushroom`, `retail`, `T10I4D100K`) ne sont pas inclus. Pour les utiliser, placez-les dans `datasets/` : `scripts/bench.py` les mesure alors.

## L'interface

Elle porte sur la base Indonésie et utilise dCharm. Sur cette base, les 4 algorithmes trouvent les mêmes itemsets ; seule la vue Comparer les met en concurrence.

- **Itemsets :** itemsets fréquents, fermés ou maximaux, avec un filtre sur la taille et le contenu.
- **Règles :** règles d'association, filtrées par confiance et par lift.
- **Parcours :** ce qui accompagne un lieu ou un profil, puis l'ordre des visites mois par mois.
- **Prédiction :** les prochains lieux probables d'un touriste, à partir de son profil et des lieux déjà vus. La page indique aussi le taux de réussite, mesuré sur 20 % des séjours mis de côté.
- **Les items :** ce que représente chaque code de la base.
- **Comparer :** le temps d'Apriori, Eclat, dEclat et dCharm selon le support minimal.

## Fichiers

| Fichier | Rôle |
|---|---|
| `miners.py` | Apriori, Eclat, dEclat, dCharm |
| `scripts/build_base.py` | construction des transactions à partir de `data/Tourism Dataset.zip` |
| `data/indonesie_lieux.txt`, `data/alphabet_lieux.csv` | la base (un séjour par ligne) et la signification des codes |
| `data/indonesie_mois.txt` | les mêmes séjours, lieux groupés par mois |
| `familles.py`, `regles.py`, `parcours.py`, `prediction.py` | fermés et maximaux, règles, arbres de parcours, prédiction (calcul seul) |
| `textes.py` | noms des items, format des nombres, phrases d'interprétation |
| `scripts/analyse.py`, `scripts/bench.py`, `scripts/tailles.py` | analyses et mesures pour le rapport |
| `app.py`, `graphique.py`, `templates/` | l'interface web et la courbe de la vue Comparer |
| `data/photos_lieux.csv`, `public/static/lieux/` | photos des lieux et leurs crédits |
| `tests/test_miners.py` | tests (force brute, prédiction, `run`) |
| `docs/ALGORITHMES.md` | exemple déroulé pas à pas |
| `docs/BASES.md` | construction des deux versions de la base |
| `docs/BENCHMARK.md` | analyse des mesures de temps |
| `results/` | sorties des scripts, régénérables : `bench/` (temps) et `analyse/` (règles, packages, figures) |
| `rapport/` | le rapport (docx et pdf) et ses images, dont les captures de l'interface |
