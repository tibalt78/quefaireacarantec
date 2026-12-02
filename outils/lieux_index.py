"""Index des lieux d'événements de CARANTEC (lieux.json) : couverture et nouveaux lieux à indexer.

Usage : python3 outils/lieux_index.py
Lit les tableaux EV, WEEKLY, PERIODS et PERMA de index.html, rattache chaque événement à un lieu de lieux.json
(même commune + un des « alias » contenu dans le lieu, sans accents ni majuscules) et liste :
  - les lieux NOUVEAUX (à ajouter dans lieux.json : id, nom, commune, alias, lat/lon) ;
  - les événements SANS lieu précis (« Salle précisée par le club », lieu vide…), normaux.
La même règle de rattachement est dans index.html (fonction lieuDe).
"""
import json, os, re, subprocess, sys, unicodedata, collections
ICI = os.path.dirname(os.path.abspath(__file__)); RACINE = os.path.dirname(ICI)
def n(s): return re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFD", s).encode("ascii", "ignore").decode().lower()).strip()
def tableau(src, nom):
    i = src.find(f"const {nom} = ["); 
    if i < 0: return []
    j = src.index("\n];", i) + 3
    js = src[i:j] + f"\nconsole.log(JSON.stringify({nom}));"
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True)
    return json.loads(r.stdout) if r.returncode == 0 else []
src = open(os.path.join(RACINE, "index.html"), encoding="utf-8").read()
lieux = json.load(open(os.path.join(RACINE, "lieux.json"), encoding="utf-8"))
def lieu_de(c, l):
    c = re.sub(r" \(.*\)", "", c); t = n(l)
    best, long = None, 0   # l'alias le plus long l'emporte (« salle du kelenn » avant « kelenn »)
    for x in lieux:
        if x["commune"] != c: continue
        for a in x["alias"]:
            if a and a in t and len(a) > long: best, long = x, len(a)
    return best
cpt = collections.Counter(); nouveaux = collections.Counter(); sans = collections.Counter(); total = 0; hors = 0
for nom in ("EV", "WEEKLY", "PERIODS", "PERMA"):
    for e in tableau(src, nom):
        if re.sub(r" \(.*\)", "", e.get("c", "")) != "Carantec": hors += 1; continue
        total += 1; x = lieu_de(e.get("c", ""), e.get("l", ""))
        if x: cpt[x["id"]] += 1
        elif e.get("l") and not re.search(r"précisé|défini|communiqué|devant la mairie|Départ|Point Vert|Du lycée", e["l"]): nouveaux[(e.get("c", ""), e["l"])] += 1
        else: sans[(e.get("c", ""), e.get("l", ""))] += 1
print(f"{hors} entrées hors Carantec ignorées · {total} entrées de Carantec · {sum(cpt.values())} rattachées à un lieu ({len(cpt)} lieux utilisés sur {len(lieux)}) · {sum(sans.values())} sans lieu précis · {sum(nouveaux.values())} à indexer")
for (c, l), k in sorted(nouveaux.items()): print("  NOUVEAU LIEU :", c, "|", l)
print("Les plus utilisés :", ", ".join(f"{next(x['nom'] for x in lieux if x['id']==i)} ({k})" for i, k in cpt.most_common(8)))
