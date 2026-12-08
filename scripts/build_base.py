"""Construit data/indonesie_lieux.txt et data/alphabet_lieux.csv à partir de « data/Tourism Dataset.zip ».

Une transaction est un séjour : les lieux distincts visités par un touriste, coupés dès que deux
visites successives sont séparées de plus de MAX_GAP mois, plus son continent (31 à 35) et le mode
de voyage dominant (36 à 40). Seuls les séjours d'au moins 2 lieux sont gardés.

data/indonesie_mois.txt reprend les mêmes séjours, ligne pour ligne, avec les lieux groupés par mois
de visite (groupes séparés par « | ») : c'est le seul ordre chronologique disponible.
"""
import csv
import io
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter, defaultdict

ZIP = "data/Tourism Dataset.zip"
BASE = "data/indonesie_lieux.txt"
ALPHABET = "data/alphabet_lieux.csv"
MOIS = "data/indonesie_mois.txt"
MAX_GAP = 1
# Les AttractionCityId (1, 2, 3) ne correspondent pas aux CityId de City.xlsx : noms repris des adresses.
VILLES = {"1": "Bali", "2": "Malang", "3": "Yogyakarta"}
CODE_CONTINENT = 30
CODE_MODE = 35
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def read_sheet(archive, name):
    xlsx = zipfile.ZipFile(io.BytesIO(archive.read(f"Tourism Dataset/{name}.xlsx")))
    shared = []
    if "xl/sharedStrings.xml" in xlsx.namelist():
        root = ET.fromstring(xlsx.read("xl/sharedStrings.xml"))
        shared = ["".join(t.text or "" for t in si.iter(NS + "t")) for si in root.iter(NS + "si")]
    rows = []
    for row in ET.fromstring(xlsx.read("xl/worksheets/sheet1.xml")).iter(NS + "row"):
        cells = {}
        for c in row.iter(NS + "c"):
            v = c.find(NS + "v")
            v = None if v is None else v.text
            cells[c.get("r").rstrip("0123456789")] = shared[int(v)] if c.get("t") == "s" and v else v
        rows.append(cells)
    header = rows[0]
    return [{header[col]: v for col, v in r.items()} for r in rows[1:]]


def sejours(visites, key):
    groupes = defaultdict(list)
    for v in visites:
        groupes[key(v)].append(v)
    out = []
    for groupe in groupes.values():
        groupe.sort(key=lambda v: v["mois"])
        courant = [groupe[0]]
        for prec, v in zip(groupe, groupe[1:]):
            if v["mois"] - prec["mois"] > MAX_GAP:
                out.append(courant)
                courant = []
            courant.append(v)
        out.append(courant)
    return out


def main():
    with zipfile.ZipFile(ZIP) as archive:
        items = read_sheet(archive, "Item")
        types = {t["AttractionTypeId"]: t["AttractionType"] for t in read_sheet(archive, "Type")}
        visites = read_sheet(archive, "Transaction")
        continent = {u["UserId"]: u["ContenentId"] for u in read_sheet(archive, "User")}
        continents = {c["ContenentId"]: c["Contenent"] for c in read_sheet(archive, "Continent")}
        modes = {m["VisitModeId"]: m["VisitMode"] for m in read_sheet(archive, "Mode")}

    items.sort(key=lambda i: int(i["AttractionId"]))
    code = {i["AttractionId"]: k for k, i in enumerate(items, 1)}
    for v in visites:
        v["mois"] = int(v["VisitYear"]) * 12 + int(v["VisitMonth"])

    transactions, par_mois = [], []
    for s in sejours(visites, key=lambda v: v["UserId"]):
        lieux = sorted({code[v["AttractionId"]] for v in s})
        if len(lieux) >= 2:
            mode = Counter(v["VisitMode"] for v in s).most_common(1)[0][0]
            transactions.append(lieux + [CODE_CONTINENT + int(continent[s[0]["UserId"]]), CODE_MODE + int(mode)])
            mois = sorted({v["mois"] for v in s})
            par_mois.append([sorted({code[v["AttractionId"]] for v in s if v["mois"] == m}) for m in mois])

    for t in transactions:
        assert all(c <= len(items) for c in t[:-2]) and len(t) >= 4, t
        assert CODE_CONTINENT < t[-2] <= CODE_CONTINENT + 5 and CODE_MODE < t[-1] <= CODE_MODE + 5, t

    n = len(transactions)
    support = Counter(i for t in transactions for i in t)
    with open(BASE, "w", newline="\n") as f:
        f.writelines(" ".join(map(str, t)) + "\n" for t in transactions)
    with open(MOIS, "w", newline="\n") as f:
        f.writelines(" | ".join(" ".join(map(str, g)) for g in groupes) + "\n" for groupes in par_mois)
    with open(ALPHABET, "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["code", "lieu", "region", "type", "id_origine", "nb_sejours", "support_pct"])
        for i in items:
            c = code[i["AttractionId"]]
            w.writerow([c, i["Attraction"], VILLES[i["AttractionCityId"]], types[i["AttractionTypeId"]],
                        i["AttractionId"], support[c], f"{100 * support[c] / n:.1f}"])
        contexte = [(CODE_CONTINENT, "Continent", continents), (CODE_MODE, "Mode", modes)]
        for base_code, nom, table in contexte:
            for id_origine in sorted(set(table) - {"0"}, key=int):
                c = base_code + int(id_origine)
                w.writerow([c, f"{nom}={table[id_origine]}", "", "Contexte", id_origine,
                            support[c], f"{100 * support[c] / n:.1f}"])
    print(f"{n} séjours écrits dans {BASE}, {len(items) + 10} items dans {ALPHABET}")


if __name__ == "__main__":
    main()
