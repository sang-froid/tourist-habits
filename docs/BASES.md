# Bases de transactions

Les fichiers de `data/` sont générés par `python -m scripts.build_base` à partir de `data/Tourism Dataset.zip`.

- **Séjour** : les visites d'un même touriste triées par mois. On ouvre un nouveau séjour dès que deux visites successives sont séparées de plus d'1 mois. Le dataset ne donne que le mois et l'année, jamais le jour.
- **Transaction** : l'ensemble des lieux distincts d'un séjour. On ne garde que les séjours d'au moins 2 lieux.

## v1 (version précédente, plus générée par le code actuel)

- Les séjours sont aussi découpés **par ville** (Bali, Malang, Yogyakarta).
- Items : les 30 lieux, avec code = rang de l'`AttractionId` (voir `data/alphabet_lieux.csv`).
- Résultat : 6 217 séjours (6 147 à Bali, 70 à Malang). Yogyakarta a un support de 0, car chaque visiteur n'y a vu qu'un seul lieu.

## v2 (base actuelle)

- Les séjours ne sont **plus découpés par ville** : un voyage Bali puis Yogyakarta le mois suivant forme une seule transaction (itinéraire multi-villes).
- En plus des lieux, chaque séjour reçoit **2 items de contexte** :
  - le continent d'origine du touriste : codes 31 à 35 (`User.ContenentId` + 30) ;
  - le mode de visite dominant du séjour : codes 36 à 40 (`VisitModeId` + 35). En cas d'égalité, c'est le mode rencontré en premier, dans l'ordre chronologique des visites.
- Le filtre « au moins 2 » ne compte que les lieux. Chaque ligne a donc au moins 4 items.
- Résultat : 6 409 séjours, et les lieux de Yogyakarta réapparaissent dans les combinaisons.
- Pour l'interprétation, il faut regarder le lift et pas seulement le support. Exemple : {Australia & Oceania, Family} → {Waterbom} a un lift de 3,5 (306 séjours).
