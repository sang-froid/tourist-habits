# Tourist Habits

Projet final de Data Mining, Master IFRI, groupe 4.

On implémente dEclat et dCharm (Zaki et Gouda, [Fast Vertical Mining Using Diffsets](https://www.philippe-fournier-viger.com/spmf/dEclat_dCharm.pdf), KDD 2003) et on les compare à Apriori et Eclat. Les algorithmes sont appliqués aux séjours de touristes en Indonésie (Bali, Malang, Yogyakarta) pour trouver les lieux visités ensemble et les profils de voyageurs associés à chaque lieu. PrefixSpan (Pei et al., ICDE 2001) cherche l'ordre des visites.

**Application en ligne :** <https://tourist-habits-production.up.railway.app>

## Données

*Tourism Dataset* : C. Huda et al., [A tourism dataset from historical transaction for recommender systems](https://doi.org/10.1016/j.dib.2023.109990), Data in Brief, 2023. Données sur [Mendeley Data](https://data.mendeley.com/datasets/h58s544674/1), usage non commercial. L'archive est dans `data/Tourism Dataset.zip`.

## Installation

Il faut Python 3.10 ou plus.

```
pip install -r requirements.txt
```

L'interface n'utilise que Flask. Pour les scripts de `scripts/`, il faut aussi installer `matplotlib` et `numpy`.

## Utilisation

```
python app.py                                          # interface sur http://127.0.0.1:5000
python miners.py dcharm data/indonesie_lieux.txt 0.01  # extraction en ligne de commande
python -m scripts.build_base                           # reconstruit la base à partir du zip
python -m scripts.analyse                              # règles, packages et figures
python -m scripts.sequences                            # PrefixSpan : motifs séquentiels et figure
python -m scripts.robustesse                           # choix du prétraitement, test de Fisher sur les règles
python -m scripts.bench indonesie                      # temps selon le support
python -m scripts.bascule                              # dEclat avec et sans bascule tidsets/diffsets
python -m unittest discover tests -v                   # tests
```

Les jeux FIMI (`chess`, `mushroom`, `retail`, `T10I4D100K`) ne sont pas inclus. Pour les utiliser, placez-les dans `datasets/` (voir l'en-tête de `scripts/bench.py`) : `scripts/bench.py` et `scripts/bascule.py` les mesurent alors.

## L'interface

Elle porte sur la base Indonésie et utilise dCharm. Sur cette base, les 4 algorithmes trouvent les mêmes itemsets. Seule la vue Comparer les met en concurrence.

- **Itemsets :** itemsets fréquents, fermés ou maximaux, avec un filtre sur la taille et le contenu.
- **Règles :** règles d'association, filtrées par confiance et par lift.
- **Parcours :** ce qui accompagne un lieu ou un profil, puis l'ordre des visites mois par mois et les motifs séquentiels de PrefixSpan.
- **Prédiction :** les prochains lieux probables d'un touriste, à partir de son profil et des lieux déjà vus. La page indique aussi le taux de réussite, mesuré sur 20 % des séjours mis de côté.
- **Les items :** ce que représente chaque code de la base.
- **Comparer :** le temps d'Apriori, Eclat, dEclat et dCharm selon le support minimal.

## Fichiers

| Fichier | Rôle |
|---|---|
| `miners.py` | Apriori, Eclat, dEclat (avec et sans bascule), dCharm |
| `sequences.py` | PrefixSpan |
| `scripts/build_base.py` | construction des transactions à partir de `data/Tourism Dataset.zip` |
| `data/indonesie_lieux.txt`, `data/alphabet_lieux.csv` | la base (un séjour par ligne) et la signification des codes |
| `data/indonesie_mois.txt` | les mêmes séjours, lieux groupés par mois |
| `familles.py`, `regles.py`, `parcours.py`, `prediction.py` | fermés et maximaux, règles, arbres de parcours, prédiction (calcul seul) |
| `textes.py` | noms des items, format des nombres, phrases d'interprétation |
| `scripts/analyse.py`, `scripts/sequences.py`, `scripts/robustesse.py` | règles, packages, motifs séquentiels, tests de robustesse et figures |
| `scripts/bench.py`, `scripts/bascule.py`, `scripts/tailles.py` | mesures de temps et de taille des tidsets/diffsets |
| `app.py`, `graphique.py`, `templates/` | l'interface web et la courbe de la vue Comparer |
| `Procfile` | lancement avec gunicorn (déploiement Railway) |
| `data/photos_lieux.csv`, `public/static/lieux/` | photos des lieux et leurs crédits |
| `tests/test_miners.py`, `tests/test_sequences.py` | tests (force brute, prédiction, `run`, PrefixSpan) |
| `docs/ALGORITHMES.md` | exemple déroulé pas à pas |
| `docs/BASES.md` | construction des deux versions de la base |
| `docs/BENCHMARK.md` | analyse des mesures de temps |
| `results/` | sorties des scripts : `bench/` (temps), `analyse/` (règles, packages, motifs, figures) et `visualisations/` (figures du rapport) |
