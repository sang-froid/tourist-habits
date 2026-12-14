# Les algorithmes utilisés

Les 4 algorithmes sont dans `miners.py`. Ils cherchent les **itemsets fréquents**, c'est-à-dire les ensembles d'items (pour nous, des lieux) présents ensemble dans au moins *minsup* transactions (des séjours). Ce nombre de transactions est le **support** de l'itemset, noté σ.

**Exemple commun**, tiré de l'article de Zaki et Gouda (2003). On prend *minsup* = 3.

| Transaction | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|---|
| Items | A C T W | C D W | A C T W | A C D W | A C D T W | C D T |

Cette base contient **19 itemsets fréquents**, dont **7 fermés** (voir dCharm). Les 4 algorithmes trouvent les mêmes 19, mais par des chemins différents.

## Vue d'ensemble

| | Apriori | Eclat | dEclat | dCharm |
|---|---|---|---|---|
| Parcours | en largeur, niveau par niveau | en profondeur | en profondeur | en profondeur |
| Données manipulées | les transactions | les tidsets t(X) | les diffsets d(X) | les diffsets d(X) |
| Support de XY | compté en relisant la base | \|t(X) ∩ t(Y)\| | σ(X) − \|d(XY)\| | σ(X) − \|d(XY)\| |
| Résultat | itemsets fréquents | itemsets fréquents | itemsets fréquents | itemsets **fermés** |
| Le plus rapide sur | aucun jeu à bas support | données creuses | données denses | données denses et redondantes |
| Point faible | relit la base à chaque niveau | tidsets énormes sur données denses | diffsets énormes sur données creuses | test de subsomption coûteux |

Les mesures sont dans [`BENCHMARK.md`](BENCHMARK.md).

## Apriori (Agrawal et Srikant, 1994)

**Idée.** Si un itemset n'est pas fréquent, aucun de ses sur-ensembles ne l'est. On construit donc les itemsets taille par taille :
1. on joint deux k-itemsets fréquents qui partagent leurs k−1 premiers items, ce qui donne un candidat de taille k+1 ;
2. on élimine tout candidat dont un sous-ensemble de taille k n'est pas fréquent ;
3. on relit toute la base pour compter le support des candidats restants.

**Exemple.** Au niveau 2, il reste 8 paires fréquentes : AD et DT ont un support de 2. La jointure de CD et CT donne le candidat CDT, éliminé sans être compté puisque DT n'est pas fréquent. Les 5 candidats restants (ACT, ACW, ATW, CDW, CTW) sont tous fréquents, puis ACTW au niveau 4.

**Notre version.** Pour chaque transaction, on prend la méthode de comptage la moins coûteuse : énumérer ses sous-ensembles de taille k, ou parcourir la liste des candidats.

## Eclat (Zaki, 2000)

**Idée.** On passe au format **vertical** : pour chaque item X, on stocke son **tidset** t(X), l'ensemble des transactions qui le contiennent. Le support d'une combinaison s'obtient alors par une intersection, sans relire la base : t(XY) = t(X) ∩ t(Y), et σ(XY) = |t(XY)|. Le parcours se fait en profondeur, par **classes d'équivalence**, c'est-à-dire par groupes d'itemsets qui ont le même préfixe.

**Exemple.** t(A) = {1,3,4,5} et t(C) = {1,…,6} donnent t(AC) = {1,3,4,5}, donc σ = 4 : AC est gardé. t(AD) = {1,3,4,5} ∩ {2,4,5,6} = {4,5}, donc σ = 2 : AD est éliminé.

**Notre version.** Les items sont triés par support croissant, pour traiter d'abord les petites classes.

## dEclat (Zaki et Gouda, 2003)

**Idée.** Au lieu de t(XY), on stocke le **diffset** d(XY) = t(X) − t(Y), c'est-à-dire les transactions qui contiennent X mais pas Y. Le support se calcule par soustraction : σ(XY) = σ(X) − |d(XY)|. Plus profond dans l'arbre, d(PXY) = d(PY) − d(PX). Sur des données denses, deux items apparaissent presque toujours ensemble, si bien que les diffsets sont minuscules.

**Exemple.**
- d(AC) = t(A) − t(C) = ∅, donc σ(AC) = 4 − 0 = 4.
- d(AT) = t(A) − t(T) = {4}, donc σ(AT) = 4 − 1 = 3.
- Dans la classe de AC : d(ACT) = d(AT) − d(AC) = {4}, donc σ(ACT) = σ(AC) − 1 = 3.

**Notre version.** `declat` passe aux diffsets dès les 2-itemsets, sur toutes les données. L'article conseille de ne le faire que si σ(PXY) ≥ σ(PX)/2 : c'est ce que fait `declat_bascule`. Chaque classe garde ses tidsets tant que la somme de ses diffsets serait plus grande que celle de ses tidsets, puis passe aux diffsets pour toute la branche. `scripts/bascule.py` compare les deux versions.

## dCharm (Zaki et Gouda, 2003, d'après CHARM de Zaki et Hsiao, 2002)

**Idée.** Un itemset est **fermé** si aucun de ses sur-ensembles n'a le même support. Les fermés suffisent pour tout retrouver : le support d'un itemset fréquent est celui du plus petit fermé qui le contient. Par exemple, σ(ATW) = σ(ACTW) = 3.

dCharm suit le parcours de dEclat et compare σ(XY) à σ(X) et σ(Y), selon les 4 propriétés de CHARM :

| Cas | Signification | Action |
|---|---|---|
| σ(XY) = σ(X) = σ(Y) | X et Y sont dans les mêmes transactions | X absorbe Y, et Y est retiré de la classe |
| σ(XY) = σ(X) < σ(Y) | X n'apparaît jamais sans Y | X absorbe Y |
| σ(XY) = σ(Y) < σ(X) | Y n'apparaît jamais sans X | Y est retiré, XY va dans la nouvelle classe |
| sinon | | XY va dans la nouvelle classe |

Enfin, le **test de subsomption** ne garde X que s'il n'est pas inclus dans un fermé déjà trouvé de même support.

**Exemple.** A n'apparaît jamais sans C ni W, donc dCharm transforme directement A en ACW (support 4), sans produire AC ni AW. On obtient 7 fermés au lieu de 19 itemsets fréquents : C:6, CW:5, ACW:4, CD:4, CT:4, ACTW:3, CDW:3.

**Notre version.** Le test de subsomption compare X à tous les fermés de même support. CHARM utilise plutôt une table de hachage dont la clé est la somme des tids. Nous ne l'avons pas implémentée, ce qui ralentit dCharm quand il y a beaucoup de fermés (Chess).

## PrefixSpan (Pei et al., 2001)

**Idée.** Une séquence est une liste d'éléments, ici les lieux visités chaque mois d'un séjour. PrefixSpan part de chaque item fréquent, puis prolonge le motif en profondeur. Pour un préfixe, il ne garde que la **base projetée** : la fin de chaque séquence qui contient le préfixe. Il y cherche les items qui prolongent le motif, soit dans le même élément (même mois), soit dans un élément suivant (un mois plus tard).

**Exemple.** Avec les séquences ⟨{1}, {1,2,3}, {1,3}⟩, ⟨{1,4}, {3}⟩, ⟨{5,6}, {1,2}⟩ et ⟨{5}, {7}, {1,6}, {3}⟩ et *minsup* = 2, le préfixe ⟨1⟩ a pour base projetée ⟨{1,2,3}, {1,3}⟩, ⟨{3}⟩ et ⟨{6}, {3}⟩ (plus les restes du même élément). L'item 3 y apparaît dans un élément suivant dans 3 séquences : ⟨1 → 3⟩ a un support de 3.

**Notre version.** `sequences.py`. La base projetée garde, pour chaque séquence, l'indice de l'élément où se termine le préfixe. Les tests comparent le résultat à une force brute.

## Utilisation

```python
from miners import run
patterns, secondes = run("dcharm", "data/indonesie_lieux.txt", 0.02)  # algo, base, support minimal relatif
# patterns = [((items...), support), ...] trié par support décroissant
```

En ligne de commande : `python miners.py dcharm data/indonesie_lieux.txt 0.02`. Les tests (`python -m unittest discover tests -v`) comparent chaque algorithme à une force brute, sur cet exemple, sur 30 bases aléatoires et sur la base Indonésie.
