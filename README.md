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
| 4. Base de données | `build_base.py` | `indonesie_lieux.txt`, `indonesie_mois.txt` (lieux groupés par mois), `alphabet_lieux.csv`, rapport §1, §2 et §4.2 |
| 5. Interprétation | `analyse.py`, `regles.py`, `parcours.py` | `results/analyse/`, onglets Parcours et Les items, rapport §5 et §6 |
| 6. Interface | `app.py`, `templates/index.html` | `results/interface/`, rapport §3.5 |
| Rapport final | — | `rapport/Rapport_Groupe4_dEclat_dCharm.docx` et `.pdf` |

## Lancer

Python 3.10 ou plus. L'interface n'a besoin que de Flask (`pip install -r requirements.txt`) ;
`analyse.py` et `bench.py` demandent en plus `matplotlib` et `numpy`.

```
python build_base.py                              # base de transactions (déjà fournie)
python miners.py dcharm indonesie_lieux.txt 0.01  # extraction en ligne de commande
python analyse.py                                 # tâche 5 : packages, règles, figures
python bench.py indonesie                         # tâche 2 : courbes support vs temps
python -m unittest test_miners -v                 # 16 tests
python app.py                                     # interface : http://127.0.0.1:5000
```

Sous Windows, `bench.py` fonctionne mais n'applique pas le budget de 60 s par exécution (`SIGALRM` n'existe que sous Linux/WSL).
Les jeux FIMI (`chess`, `mushroom`, `retail`, `T10I4D100K`) se placent dans `datasets/` (voir l'en-tête de `bench.py`) ;
ils apparaissent alors aussi dans l'interface.

L'interface a six pages : itemsets (fréquents, fermés ou maximaux), règles, parcours (arbre des combinaisons
à partir d'un lieu ou d'un profil, et ordre chronologique mois par mois), prédiction (les prochains lieux d'un
touriste d'après son profil et les lieux déjà vus, avec la règle qui justifie chaque étape et un test sur 20 %
des séjours mis de côté, `prediction.py`), les items (signification de chaque code)
et la comparaison des temps. Chaque vue affiche une interprétation calculée à partir des résultats ; les listes
d'itemsets et de règles sont paginées par 20.

Les photos des lieux (`public/static/lieux/`) viennent de Wikimedia Commons, sous licence CC BY, CC BY-SA ou CC0 ;
`photos_lieux.csv` donne pour chacune l'auteur, la licence et la page source, repris sur la page `/credits`.

## Héberger sur Vercel

Vercel reconnaît l'application Flask (`app` dans `app.py`) sans configuration : les fonctions Python servent les pages,
`public/` est servi par le CDN. `vercel.json` exclut de la fonction les fichiers inutiles en ligne (rapport, résultats,
scripts d'analyse) et `.python-version` fixe Python 3.12.

1. Sur vercel.com, *Add New Project*, importer le dépôt GitHub.
2. Si le dépôt contient d'autres dossiers, régler *Root Directory* sur le dossier de ce README.
3. *Deploy*. Chaque `git push` redéploie ensuite le site.

En ligne de commande : `npm i -g vercel`, puis `vercel` (aperçu) ou `vercel --prod` depuis ce dossier.
Une base chargée par « Utiliser ma propre base » est rangée dans le dossier temporaire de l'instance : elle disparaît
quand Vercel recycle l'instance, il suffit alors de la recharger.
