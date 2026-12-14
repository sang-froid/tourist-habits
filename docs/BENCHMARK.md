# Apriori, Eclat, dEclat et dCharm : analyse des mesures (tâche 2)

**En bref.** Aucun algorithme n'est le plus rapide partout. Tout dépend de la densité des données, c'est-à-dire de la fréquence à laquelle les items apparaissent ensemble.

- **Données denses** (Chess, Mushroom) : dEclat et dCharm sont les plus rapides. dEclat va 2 à 18 fois plus vite qu'Eclat, qui lui-même va 7 à 24 fois plus vite qu'Apriori.
- **Données creuses** (Retail, T10I4D100K) : Eclat et Apriori sont les plus rapides. dEclat y est jusqu'à 2,1 fois plus lent qu'Eclat. Apriori, qui retire à chaque niveau les items devenus inutiles, fait jeu égal avec Eclat sur Retail et le bat sur T10I4D100K à 2 % et 1 %.
- **Base Indonésie** : tout prend moins de 50 ms, quels que soient l'algorithme et le support. Le choix de l'algorithme n'a donc pas d'importance pour le temps.

Ces résultats rejoignent l'article de Zaki et Gouda (2003) : les diffsets ne sont avantageux que lorsqu'ils sont plus petits que les tidsets. L'article prévoit le cas des données creuses : il y conseille de ne passer aux diffsets qu'à partir des 3-itemsets, alors que notre dEclat les utilise dès les 2-itemsets (voir §3).

## 1. Protocole

| | |
|---|---|
| Code | `miners.py` : les 4 algorithmes en Python, avec les mêmes structures de données (des `set` Python). La comparaison porte donc sur les algorithmes, pas sur le langage. |
| Mesure | Le temps d'extraction seul (`time.perf_counter`). La lecture du fichier n'est pas comptée, mais la construction du format vertical (les tidsets) l'est, car elle fait partie du travail d'Eclat, de dEclat et de dCharm. |
| Répétitions | Chaque point est la **médiane de 3 exécutions**, c'est-à-dire la valeur du milieu des 3 temps triés. Le CSV garde aussi le plus petit et le plus grand des 3 (`secondes_min`, `secondes_max`). Avant chaque exécution, la mémoire est nettoyée (`gc.collect()`) et la sortie de l'exécution précédente n'est plus gardée. |
| Supports | Du plus grand au plus petit, pour chaque jeu. Si une exécution dépasse **60 s**, l'algorithme est arrêté et n'est plus testé aux supports plus bas. |
| Vérification | À chaque support, Apriori, Eclat et dEclat doivent trouver le même nombre d'itemsets (un `assert` dans `scripts/bench.py`). `tests/test_miners.py` compare chaque algorithme à une force brute (16 tests en tout, avec ceux de `run` et de la prédiction). |
| Machine | Intel Core i5-13420H, 7 Go de RAM sous WSL2, Python 3.12.3, un seul cœur. |
| Reproduire | `python -m scripts.bench` écrit un CSV (les chiffres) et un PNG (les courbes) par jeu dans `results/bench/`. `python -m scripts.tailles` affiche le tableau des tailles du §3 (sur la base actuelle, la v2, les chiffres v1 viennent de la version précédente de `scripts/build_base.py`). |

**Lire les figures.** L'axe horizontal est le support minimal, décroissant de gauche à droite : plus on va à droite, plus il y a de motifs à trouver. L'axe vertical est le temps, en échelle logarithmique : chaque graduation multiplie le temps par 2 ou par 2,5.

## 2. Les jeux de données

| Jeu | Transactions | Items présents | Items par transaction | Densité | Profil |
|---|---:|---:|---:|---:|---|
| Chess | 3 196 | 75 | 37,0 | 49,3 % | dense |
| Mushroom | 8 124 | 119 | 23,0 | 19,3 % | dense |
| Retail | 88 162 | 16 470 | 10,3 | 0,06 % | creux (tickets de caisse) |
| T10I4D100K | 100 000 | 870 | 10,1 | 1,2 % | creux (synthétique) |
| Indonésie v1 | 6 217 | 20 | 2,3 | 11,5 % | creux en pratique (voir §5) |
| Indonésie v2 | 6 409 | 40 | 4,3 | 10,8 % | creux en pratique |

*Densité* = nombre moyen d'items par transaction divisé par le nombre d'items. Dans Indonésie v1, seuls 20 des 30 lieux apparaissent : les 10 lieux de Yogyakarta n'y figurent jamais, car chaque visiteur n'y a vu qu'un seul lieu (voir `docs/BASES.md`).

## 3. Vue d'ensemble

Temps médian à un support bas que les 4 algorithmes atteignent tous (sur Chess, Apriori va jusqu'à 65 %, en 50,7 s). Le plus rapide de chaque ligne est en gras. La ligne Indonésie v1 a été mesurée avec l'ancienne version d'Apriori, sans réduction des transactions.

| Jeu | Support | Apriori | Eclat | dEclat | dCharm | Itemsets fréquents | dont fermés |
|---|---:|---:|---:|---:|---:|---:|---:|
| Chess | 70 % | 21,0 s | 1,36 s | **0,077 s** | 0,095 s | 48 731 | 23 892 |
| Mushroom | 20 % | 38,9 s | 1,65 s | 0,16 s | **0,080 s** | 53 583 | 1 197 |
| Retail | 0,1 % | 6,49 s | **6,37 s** | 9,43 s | 9,40 s | 7 589 | 7 572 |
| T10I4D100K | 0,1 % | 12,6 s | **4,59 s** | 9,49 s | 9,43 s | 27 532 | 26 806 |
| Indonésie v1 | 0,1 % | 10 ms | **3,1 ms** | 4,5 ms | 4,8 ms | 213 | 213 |
| Indonésie v2 | 0,1 % | 42 ms | **12 ms** | 21 ms | 25 ms | 1 736 | 1 734 |

**Pourquoi les diffsets gagnent ou perdent.** Ce tableau mesure, pour chaque paire candidate XY, la taille de l'ensemble construit : le tidset t(XY) pour Eclat, le diffset d(XY) pour dEclat. Toutes les paires sont comptées, qu'elles soient gardées ou non, car chaque ensemble construit a un coût.

| Jeu (support) | Paires calculées | t(XY) moyen (Eclat) | d(XY) moyen (dEclat) | Le diffset est… |
|---|---:|---:|---:|---|
| Chess (70 %) | 50 062 | 2 407 | 8 | 300 fois plus petit |
| Mushroom (20 %) | 54 573 | 1 827 | 31 | 59 fois plus petit |
| Retail (0,5 %) | 24 529 | 37 | 602 | 16 fois plus gros |
| T10I4D100K (0,5 %) | 161 905 | 29 | 1 051 | 36 fois plus gros |
| Indonésie v1 (1 %) | 141 | 95 | 264 | 2,8 fois plus gros |
| Indonésie v2 (1 %) | 916 | 97 | 219 | 2,3 fois plus gros |

Le diffset d(XY) = t(X) − t(Y) contient les transactions qui ont X mais pas Y.

- **Données denses :** quand deux items apparaissent presque toujours ensemble, il en reste très peu. dEclat manipule alors des ensembles minuscules.
- **Données creuses :** deux items se croisent rarement, donc d(XY) ≈ t(X), alors que t(XY) est presque vide. dEclat construit un gros ensemble là où Eclat en construit un presque vide.

C'est toute la différence de temps entre les deux algorithmes.

**Ce que dit l'article.** Zaki et Gouda (§2) donnent la règle : stocker d(PXY) plutôt que t(PXY) n'est rentable que si σ(PXY) ≥ σ(PX)/2, c'est-à-dire si PXY apparaît dans au moins la moitié des transactions de PX.
- Sur leurs jeux réels, pour la plupart denses, ils passent aux diffsets dès les 2-itemsets.
- Sur leurs jeux synthétiques, creux comme T10I4D100K, ils n'y passent qu'à partir des 3-itemsets.

Notre dEclat passe aux diffsets dès les 2-itemsets sur tous les jeux. Sur Retail et T10I4D100K, c'est précisément la configuration que l'article déconseille. Nos résultats ne contredisent donc pas l'article : ils montrent pourquoi cette règle existe.

## 4. Résultats par jeu

### Données denses : Chess et Mushroom

![Chess](../results/bench/chess.png)
![Mushroom](../results/bench/mushroom.png)

- **Apriori est de loin le plus lent.** Il est 10 à 17 fois plus lent qu'Eclat sur Chess, et 7 à 24 fois sur Mushroom, et l'écart grandit quand le support baisse. Il dépasse 60 s à Chess 60 % et à Mushroom 15 %, c'est pourquoi sa courbe s'arrête plus tôt. Retirer à chaque niveau, des transactions, les items qui ne figurent dans aucun candidat l'a accéléré de 17 % sur Chess à 70 % (21,0 s contre 25,2 s) et de 7 % sur Mushroom à 20 % (38,9 s contre 42,0 s), sans changer l'ordre de grandeur. À chaque niveau, il génère des candidats puis relit toute la base pour les compter. Sur Chess, une transaction a 37 items et contient donc un très grand nombre de candidats.
- **dEclat est le plus rapide pour les itemsets fréquents.** Il est 2,9 fois plus rapide qu'Eclat à Chess 90 % et 17,7 fois à Chess 70 %. Sur Mushroom, il l'est de 1,6 fois à 50 % à 10 fois à 20 %. L'écart grandit quand le support baisse, car il y a alors plus de motifs longs, et c'est sur eux que les diffsets sont les plus petits. À Mushroom 10 %, l'écart retombe à 5,8 fois. La cause a été vérifiée : c'est le ramasse-miettes de Python (le module `gc`), qui parcourt régulièrement tous les objets en mémoire pour libérer ceux qui ne servent plus. Avec 574 431 itemsets stockés par l'exécution elle-même, ses passages coûtent environ 1 s, autant à Eclat qu'à dEclat, ce qui pèse surtout sur le petit temps de dEclat. Nettoyer la mémoire avant chaque mesure n'y change rien. Lors d'une mesure séparée, répétée deux fois, couper le ramasse-miettes a fait passer dEclat de 1,9–2,3 s à 0,93 s, et l'écart avec Eclat est remonté à 9 fois.
- **dCharm dépend du nombre de fermés.**
  - Sur Mushroom, seuls 0,9 % des itemsets fréquents sont fermés à 10 % (4 885 sur 574 431). dCharm élague tout le reste et va jusqu'à 7,5 fois plus vite que dEclat (0,21 s contre 1,55 s).
  - Sur Chess, 39 % des itemsets sont fermés à 60 % (98 392). dCharm y est 2,1 fois plus lent que dEclat (1,04 s contre 0,49 s).
  - Une mesure séparée en donne la raison : le test de subsomption prend 0,72 s sur 1,06 s, soit 68 % du temps de dCharm. Ce test vérifie qu'un nouvel itemset n'est pas inclus dans un fermé déjà trouvé de même support. Notre version range les fermés par support et compare chaque nouvel itemset à tous ceux de même support, en moyenne jusqu'à 108 à 60 %. Ce coût grandit vite quand le support baisse : 0,05 s à 70 %, 0,16 s à 65 %, 0,72 s à 60 %. Sans ce test, dCharm aurait pris environ 0,34 s, moins que dEclat (0,73 s dans la même mesure).
  - L'article de CHARM (Zaki et Hsiao 2002, §4.2) écarte justement l'index par support, car « beaucoup d'itemsets sans rapport peuvent avoir le même support ». Il range les fermés dans une table de hachage dont la clé est la somme des tids. Avec les diffsets, cette clé se met à jour comme le support : h(PXY) = h(PX) − (somme des tids de d(PXY)). L'article dEclat/dCharm, lui, ne détaille pas ce test.

### Données creuses : Retail et T10I4D100K

![Retail](../results/bench/retail.png)
![T10I4D100K](../results/bench/T10I4D100K.png)

- **Eclat bat les diffsets dès que le support baisse.** dEclat est 1,1 à 1,5 fois plus lent qu'Eclat sur Retail à partir de 1 %, et 1,4 à 2,1 fois sur T10I4D100K à partir de 2 %. Au-dessus, les 3 algorithmes verticaux font jeu égal. La raison est celle du §3 : les diffsets sont 16 à 36 fois plus gros que les tidsets.
- **dCharm coûte autant que dEclat.** Il en reprend le parcours, et presque tous les itemsets fréquents sont fermés (97 à 100 %). La recherche des fermés ne réduit donc pas la sortie.
- **Apriori reste compétitif.** À chaque niveau, il retire des transactions les items qui ne figurent dans aucun candidat : les transactions raccourcissent, et il y a moins de combinaisons à compter.
  - Sur T10I4D100K, il bat Eclat à 2 % (0,48 s contre 0,70 s) et à 1 % (1,77 s contre 2,44 s), et fait jeu égal à 5 % et à 0,5 %. À 2 %, il y a 155 items fréquents, présents chacun dans au moins 2 004 transactions. Eclat calcule les 11 935 intersections de paires sur des tidsets d'environ 3 000 tids, alors qu'Apriori compte les paires en énumérant les quelque 45 paires de chaque transaction de 10 items. L'article décrit le remède (§3.4, « Optimized initialization ») : calculer d'abord les 2-itemsets fréquents en repassant au format horizontal, puis n'intersecter que les paires fréquentes. Notre Eclat ne le fait pas : ce résultat vient donc de notre version simplifiée, pas de l'algorithme de l'article.
  - Quand le support baisse, le nombre de candidats explose et Apriori redevient le plus lent : à 0,1 %, il est 2,8 fois plus lent qu'Eclat (3,5 fois avant la réduction des transactions).
  - Sur Retail, il fait jeu égal avec Eclat à presque tous les supports (6,5 s contre 6,4 s à 0,1 %) et bat dEclat dès 0,5 % (6,5 s contre 9,4 s à 0,1 %). Avant la réduction des transactions, il prenait 9,5 s à 0,1 %.
- **Un plancher de 0,15 à 0,25 s** apparaît aux supports élevés pour les 3 algorithmes verticaux. C'est le temps de construction des tidsets pour 88 000 à 100 000 transactions.

## 5. La base Indonésie

![Indonésie](../results/bench/indonesie.png)

La figure `indonesie.png` correspond à la base actuelle, la v2. La v1 vient de la version précédente de `scripts/build_base.py` (voir `docs/BASES.md`). Le tableau ci-dessous donne les chiffres des deux versions.

| Support minimal | Séjours (v1) | Fréquents v1 | Fréquents v2 | Temps v1 (ancien Apriori / Eclat) | Temps v2 (Apriori / Eclat) |
|---:|---:|---:|---:|---:|---:|
| 20 % | 1 244 | 6 | 12 | 7,6 / 1,8 ms | 13 / 3,4 ms |
| 10 % | 622 | 12 | 36 | 8,2 / 2,3 ms | 18 / 4,7 ms |
| 5 % | 311 | 19 | 78 | 8,7 / 2,4 ms | 22 / 5,8 ms |
| 2 % | 125 | 36 | 198 | 8,7 / 2,7 ms | 29 / 7,4 ms |
| 1 % | 63 | 60 | 351 | 9,1 / 3,0 ms | 32 / 8,4 ms |
| 0,5 % | 32 | 81 | 565 | 9,0 / 2,9 ms | 33 / 9,7 ms |
| 0,2 % | 13 | 146 | 1 119 | 9,4 / 3,0 ms | 36 / 10 ms |
| 0,1 % | 7 | 213 | 1 736 | 10 / 3,1 ms | 42 / 12 ms |

- **Les courbes sont plates.** Même à 0,1 % (7 séjours), la v1 n'a que 213 itemsets fréquents : il y a 20 lieux et 2,3 lieux par séjour. Aucun algorithme n'a de travail significatif. Les écarts sont réguliers d'un support à l'autre (Apriori est 3 à 4 fois plus lent qu'Eclat), mais ils ne représentent que quelques millisecondes et sont donc sans importance en pratique.
- **La base se comporte comme une base creuse.** Sa densité de 11 % semble élevée, mais avec 2,3 lieux par séjour, deux lieux se croisent rarement. Les diffsets y sont 2,3 à 2,8 fois plus gros que les tidsets, et le classement est Eclat, puis dEclat et dCharm, puis Apriori. Contrairement à Retail, Apriori reste ici 3,4 à 3,9 fois plus lent qu'Eclat.
- **Tous les itemsets fréquents sont fermés** (100 % en v1, et en v2 tous sauf 2 à 0,1 %, soit 1 734 sur 1 736). Sur cette base, dCharm renvoie donc la même chose que les autres algorithmes. Le choisir, comme le propose la modélisation (tâche 3), ne coûte rien, mais ne réduit pas le nombre de motifs à interpréter.
- **La v2 trouve 2 à 8 fois plus de motifs que la v1** au même support, grâce aux items de contexte (continent, mode de voyage) et aux itinéraires entre villes. Elle reste sous les 50 ms. L'interprétation de ces motifs relève de la tâche 5.

**Conséquence pour l'interface (tâche 6).** Sur la base Indonésie, tous les algorithmes répondent instantanément, jusqu'à 0,1 % de support. L'interface utilise donc dCharm, à n'importe quel support, sans risque d'attente. Sa vue Comparer mesure les 4 algorithmes.

## 6. Synthèse

| Situation | À choisir | Raison |
|---|---|---|
| Données denses, tous les itemsets fréquents | dEclat | Les diffsets y sont 60 à 300 fois plus petits que les tidsets. |
| Données denses, beaucoup de redondance | dCharm | Il ne garde que les fermés : 0,9 % des itemsets sur Mushroom à 10 %. |
| Données creuses | Eclat | Les diffsets y sont plus gros que les tidsets. |
| Données creuses, support assez élevé | Apriori, avec réduction des transactions | Peu de candidats, transactions courtes : il bat Eclat sur T10I4D100K à 2 % et 1 %. |
| Base Indonésie (v1 ou v2) | Indifférent (dCharm pour la modélisation) | Moins de 50 ms dans tous les cas. |

**Améliorations possibles.** Les articles décrivent ces trois améliorations, mais aucune n'est implémentée ici :
- ne passer aux diffsets que lorsque σ(PXY) ≥ σ(PX)/2, ce qui aiderait dEclat et dCharm sur les données creuses ;
- calculer les 2-itemsets fréquents au format horizontal avant toute intersection, pour Eclat, dEclat et dCharm sur les données creuses ;
- ranger les fermés de dCharm dans une table de hachage indexée par la somme des tids, ce qui aiderait sur Chess.

Une quatrième amélioration est propre à Python : couper le ramasse-miettes pendant l'extraction (`gc.disable()`) accélérerait tous les algorithmes lorsque la sortie est grosse.

## 7. Limites

- **Seulement 3 exécutions par point.** Sur les points de plus de 50 ms, l'écart entre la plus rapide et la plus lente des 3 est de 5 % en médiane, et de 2 à 10 % pour la moitié des points. Le nettoyage de la mémoire avant chaque mesure a beaucoup réduit ce bruit : dEclat à Mushroom 10 % varie maintenant de 1,54 à 1,64 s, contre 1,7 à 3,0 s avant. Quatre points varient de plus de 50 % et sont à prendre avec prudence : Eclat à Mushroom 10 % et à T10I4D100K 0,5 %, Apriori à Retail 0,1 %, dCharm à Retail 2 %. La médiane des 3 les protège en partie. Les écarts de moins de 10 % entre deux algorithmes ne sont pas significatifs.
- **Le temps mesuré inclut le ramasse-miettes de Python**, qui pèse lourd quand la sortie dépasse plusieurs centaines de milliers d'itemsets (voir §4).
- **La mémoire n'a pas été mesurée.** C'est pourtant l'autre argument de l'article en faveur des diffsets : leur résumé insiste sur la réduction de la mémoire nécessaire aux résultats intermédiaires.
- **Les temps absolus sont ceux de Python.** Ils sont bien plus élevés que ceux de l'article, dont les algorithmes sont écrits en C++. Seule la comparaison entre algorithmes a un sens, car ils partagent tous les mêmes structures.
- **Les courbes d'Apriori s'arrêtent au budget de 60 s**, à Chess 65 % et Mushroom 20 %. Ses temps aux supports plus bas sont inconnus.
- **Nos implémentations sont simplifiées** par rapport aux articles : pas de règle de passage aux diffsets, pas d'initialisation optimisée, pas de hachage pour la subsomption (voir §6).

## Références

- M. J. Zaki et K. Gouda, *Fast Vertical Mining Using Diffsets*, KDD 2003 : <https://www.philippe-fournier-viger.com/spmf/dEclat_dCharm.pdf>. Règle de passage aux diffsets en §2, initialisation optimisée en §3.4.
- M. J. Zaki et C.-J. Hsiao, *CHARM: An Efficient Algorithm for Closed Itemset Mining*, SIAM SDM 2002 : <https://www.cs.rpi.edu/~zaki/PaperDir/SDM02.pdf>. Test de subsomption par hachage en §4.2.
