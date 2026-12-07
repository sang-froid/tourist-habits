Travail de groupe :

- Numéro de groupe : 4
- Algo : Eclat -> apriori (dfs)
- Papier de l'algo : [philippe-fournier-viger.com/spmf/dEclat\_dCharm.pdf](https://www.philippe-fournier-viger.com/spmf/dEclat_dCharm.pdf)
- Théme 2 : **Tourist Habits Analysis** — combinaisons d’activités, itinéraires ; packages touristiques.

Travail demandé :

1- explication de l'algo (petit exemple étape par étape comment ça marche)
2- comparaison conceptuellement et pratiquement de votre algo avec vos
implémnetations à priori (courbe: support vs temps)
3- modélisation de votre problème (dégager un problème à résoudre, le
modéliser en pattern mining, présenter donc ce qui représente l'alphabet, un
pattern, et la base de données
4- constituer votre base de données + exécuter l'algo dessus
5- interpreter les résultats et expliquer comment les résultats résolvent votre
problème
6- décrire l'interface d'exécution complète de votre solution

## Où trouver chaque tâche

| Tâche | Code | Résultats |
|---|---|---|
| 1. Explication pas à pas | `miners.py`, `docs/ALGORITHMES.md` | rapport §3 |
| 2. Comparaison avec Apriori | `bench.py`, `tailles.py` | `results/*.png`, `results/*.csv`, rapport §4.1 |
| 3. Modélisation | — | rapport §2.2 |
| 4. Base de données | `build_base.py` | `indonesie_lieux.txt`, `alphabet_lieux.csv`, rapport §1, §2 et §4.2 |
| 5. Interprétation | `analyse.py`, `regles.py` | `results/analyse/`, rapport §5 et §6 |
| 6. Interface | `app.py`, `templates/index.html` | `results/interface/`, rapport §3.5 |
| Rapport final | — | `rapport/Rapport_Groupe4_dEclat_dCharm.docx` et `.pdf` |

## Lancer

Python 3.10 ou plus, avec `matplotlib`, `numpy` et `flask`.

```
python build_base.py                              # base de transactions (déjà fournie)
python miners.py dcharm indonesie_lieux.txt 0.01  # extraction en ligne de commande
python analyse.py                                 # tâche 5 : packages, règles, figures
python bench.py indonesie                         # tâche 2 : courbes support vs temps
python -m unittest test_miners -v                 # 12 tests
python app.py                                     # interface : http://127.0.0.1:5000
```

Sous Windows, `bench.py` fonctionne mais n'applique pas le budget de 60 s par exécution (`SIGALRM` n'existe que sous Linux/WSL).
Les jeux FIMI (`chess`, `mushroom`, `retail`, `T10I4D100K`) se placent dans `datasets/` (voir l'en-tête de `bench.py`) ;
ils apparaissent alors aussi dans l'interface.
