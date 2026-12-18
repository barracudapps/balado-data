"""Déduplication et fusion des fiches de plusieurs sources (pur, testé dans tools/tests).

Règles (docs/SPEC.md, « Pipeline ») :
1. Lien explicite : un objet OSM portant wikidata=Q… rejoint la fiche Wikidata Q….
2. Proximité + nom : deux fiches à moins de R mètres (R selon la catégorie) dont les noms se ressemblent
   (similarité >= 0.80, ou >= 0.60 à moins de 60 m avec une catégorie compatible) sont fusionnées.
3. Garde-fou : un groupe ne contient jamais deux identifiants Wikidata différents.
4. Les sources « enrichissement seulement » (visit.brussels) ne créent pas de fiche si elles restent seules.
"""
import math
import re

from .common import haversine_m, name_similarity, norm_name
from .sources import OFFICIAL

SOURCE_PRIORITY = {"osm": 0, "tvl": 1, "lft": 1, "rce": 1, "dt": 2, "wd": 3, "vbx": 4}
# Sources qui peuvent contenir le même lieu deux fois (plusieurs contributeurs ou offices de tourisme) : leurs fiches
# fusionnent entre elles avec les règles prudentes appliquées à OSM.
SELF_MERGE = {"osm", "dt"}
BIG = {"park", "nature", "castle", "theme_park", "zoo", "beach", "garden", "water_park", "ruins", "cave"}
LANGS = ("fr", "nl", "en", "de")

# Familles de catégories compatibles pour une fusion « nom moyen + très proche ».
_FAMILY = {
    "museum": "culture", "gallery": "culture", "science": "culture", "arts_centre": "culture",
    "theatre": "culture", "planetarium": "culture", "cinema": "culture",
    "castle": "built", "heritage": "built", "religious": "built", "ruins": "built", "memorial": "built",
    "mill": "built", "tower": "built", "artwork": "built",
    "park": "green", "garden": "green", "nature": "green", "viewpoint": "green", "waterfall": "green",
    "cave": "green", "beach": "green", "picnic": "green",
}


def _family(c):
    return _FAMILY.get(c, c)


_NUM = re.compile(r"\d+")


def numbers_conflict(a, b):
    """« Trou n°1 » et « Trou n°2 » : des numéros différents désignent des objets différents."""
    na = set(_NUM.findall(" ".join(all_names(a))))
    nb = set(_NUM.findall(" ".join(all_names(b))))
    return bool(na and nb and not (na & nb))


# chiffres romains complets (« Karinhöhle XIII » et « XVIII », contrôle manuel AT 1.5.0)
_ROMAN = r"(?=[ivxlcdm])m{0,3}(?:cm|cd|d?c{0,3})(?:xc|xl|l?x{0,3})(?:ix|iv|v?i{0,3})"
_SUFFIX = re.compile(r"(?:^|[\s\-–(])([a-z]|" + _ROMAN + r"|nord|sud|est|ouest|north|south|east|west|noord|zuid|"
                     r"oost|süd|ost|nord-est|nord-ouest|sud-est|sud-ouest)\)?$")


def suffix_conflict(a, b):
    """« Fensterdall Zone A » et « Zone B », « Fort II » et « Fort III », « Casemate Est » et « Ouest » : suffixes
    d'une lettre, romains ou cardinaux différents."""
    def sfx(rec):
        out = set()
        for x in all_names(rec):
            m = _SUFFIX.search(x.strip().lower())
            if m:
                out.add(m.group(1))
        return out
    sa, sb = sfx(a), sfx(b)
    return bool(sa and sb and not (sa & sb))


# Noms génériques (après normalisation) : « Aire de jeux », « Ouvrage », « Lavoir »… Deux objets ainsi nommés ne
# fusionnent que s'ils sont presque au même endroit (contrôle manuel FR, docs/DEDUP_AUDIT.md).
GENERIC = set("""aire jeux|aire pique nique|ouvrage|parc|jardin|eglise|chapelle|calvaire|lavoir|fontaine|croix|monument morts|
point vue|belvedere|kerk|kapel|speeltuin|speelplaats|molen|kirche|kapelle|spielplatz|aussichtspunkt|denkmal|
playground|park|church|chapel|viewpoint|memorial|museum|musee|chateau|kasteel|schloss|burg|
chiesa|cappella|parco|giardino|belvedere|museo|castello|fontana|parco giochi|monumento caduti|
iglesia|capilla|ermita|parque|jardin|mirador|castillo|fuente|parque infantil|
igreja|capela|parque|jardim|miradouro|museu|castelo|fonte|parque infantil|
kirke|kapel|legeplads|udsigtspunkt|slot|mindesmaerke|
war memorial|village hall|parish church""".replace("\n", "").split("|"))


# Catégories « satellites » : une aire de jeux ou de pique-nique porte souvent le nom du parc, du château ou du point de
# vue voisin (« Schillerpark », « Hollerburg ») ; elle ne fusionne qu'avec une fiche de même catégorie.
SOLO = {"playground", "picnic"}
# Petits objets (œuvres, tables) : deux objets de la même source ne fusionnent qu'à 30 m au plus.
SMALL = {"artwork", "picnic", "playground"}


def generic_names(a, b):
    return any(norm_name(x) in GENERIC for x in all_names(a) + all_names(b))


def single_token_names(a, b):
    """Vrai si l'un des deux noms (normalisés) n'a qu'un mot : « Binche » contre « Palais de Binche »."""
    return any(len(norm_name(x).split()) <= 1 for x in all_names(a) + all_names(b))


def compatible(a, b):
    ca, cb = a["c"][0], b["c"][0]
    return "attraction" in (ca, cb) or _family(ca) == _family(cb)


def radius_for(a, b):
    big = a["c"][0] in BIG or b["c"][0] in BIG
    return 600.0 if big else 250.0


def all_names(rec):
    return [v for v in rec.get("n", {}).values() if v]


def best_similarity(a, b):
    best = 0.0
    for x in all_names(a):
        for y in all_names(b):
            s = name_similarity(x, y)
            if s > best:
                best = s
                if best >= 1.0:
                    return best
    return best


class _UF(object):
    def __init__(self, recs):
        self.p = list(range(len(recs)))
        self.wd = [set([r["wd"]]) if r.get("wd") else set() for r in recs]

    def find(self, i):
        while self.p[i] != i:
            self.p[i] = self.p[self.p[i]]
            i = self.p[i]
        return i

    def union(self, i, j):
        ri, rj = self.find(i), self.find(j)
        if ri == rj:
            return True
        if self.wd[ri] and self.wd[rj] and self.wd[ri] != self.wd[rj]:
            return False  # deux entités Wikidata distinctes : jamais fusionnées
        self.p[rj] = ri
        self.wd[ri] |= self.wd[rj]
        return True


def should_merge(a, b):
    """Décision de fusion pour deux fiches (hors lien Wikidata). Renvoie (bool, distance, similarité)."""
    if a.get("wd") and b.get("wd") and a["wd"] != b["wd"]:
        return False, None, None
    if a["src"] == b["src"] and a["src"] not in SELF_MERGE:
        return False, None, None  # une même source officielle ne se duplique pas elle-même
    d = haversine_m(a["lat"], a["lon"], b["lat"], b["lon"])
    if d > radius_for(a, b):
        return False, d, None
    s = best_similarity(a, b)
    if numbers_conflict(a, b) or suffix_conflict(a, b):
        return False, d, s
    if s < 0.95 and d > 250 and a["c"][0] != b["c"][0]:
        return False, d, s  # nom seulement inclus, loin, catégories différentes : point de vue dans une réserve…
    ca, cb = a["c"][0], b["c"][0]
    if (ca in SOLO or cb in SOLO) and ca != cb:
        return False, d, s
    if not compatible(a, b) and not ((s >= 0.95 and d <= 100) or d <= 25):
        return False, d, s  # catégories sans rapport (jardin et église) : nom quasi identique, ou même bâtiment
    if generic_names(a, b) and d > 30:
        return False, d, s
    if s < 0.95 and single_token_names(a, b) and d > 40:
        return False, d, s  # « Eclaron » (le village) contre « église Saint-Laurent d'Éclaron »
    if a["src"] == b["src"] and (ca in SMALL or cb in SMALL) and d > 30:
        return False, d, s
    if a["src"] == b["src"]:
        # Deux objets OSM (ou DATAtourisme) : même famille exigée (une plaine de jeux dans un parc reste distincte), et nom identique
        # ou très proches (contrôle manuel : docs/DEDUP_AUDIT.md).
        same = _family(a["c"][0]) == _family(b["c"][0])
        return (same and s >= 0.80 and (s >= 0.95 or d <= 100)), d, s
    if s >= 0.80:
        return True, d, s
    if s >= 0.60 and d <= 60 and _family(a["c"][0]) == _family(b["c"][0]):
        return True, d, s
    return False, d, s


def group(recs, log=None):
    """Regroupe les fiches ; renvoie la liste des groupes (listes d'indices) et le journal des fusions."""
    uf = _UF(recs)
    merges = []
    by_wd = {}
    for i, r in enumerate(recs):
        if r.get("wd"):
            by_wd.setdefault(r["wd"], []).append(i)
    for qid, idx in by_wd.items():
        for j in idx[1:]:
            if uf.union(idx[0], j):
                merges.append((idx[0], j, "wikidata", None, 1.0))
    # Index spatial : cellules de ~0,01° (~1,1 km en latitude), on regarde les 9 cellules voisines.
    cell = 0.01
    grid = {}
    for i, r in enumerate(recs):
        grid.setdefault((int(math.floor(r["lat"] / cell)), int(math.floor(r["lon"] / cell))), []).append(i)
    for (cy, cx), idx in grid.items():
        neigh = []
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                neigh.extend(grid.get((cy + dy, cx + dx), []))
        for i in idx:
            for j in neigh:
                if j <= i or uf.find(i) == uf.find(j):
                    continue
                ok, d, s = should_merge(recs[i], recs[j])
                if ok and uf.union(i, j):
                    merges.append((i, j, "near", d, s))
    groups = {}
    for i in range(len(recs)):
        groups.setdefault(uf.find(i), []).append(i)
    return list(groups.values()), merges


def _sorted(members):
    return sorted(members, key=lambda r: SOURCE_PRIORITY.get(r["src"], 9))


def popularity(members):
    """Score 0..1 : notoriété Wikidata (liens interwikis), présence dans une base touristique officielle,
    article Wikipédia, site web, et poids de la catégorie. Formule documentée dans docs/SPEC.md."""
    links = max([m.get("_links", 0) for m in members] + [0])
    s_links = min(1.0, math.log(1 + links) / math.log(1 + 25))
    srcs = set(m["src"] for m in members)
    official = 1.0 if srcs & OFFICIAL else 0.0
    has_wp = 1.0 if any(m.get("wp") for m in members) else 0.0
    has_web = 1.0 if any(m.get("web") for m in members) else 0.0
    cats = set(c for m in members for c in m["c"])
    big = 1.0 if cats & {"theme_park", "zoo", "aquarium", "water_park"} else 0.0
    score = 0.65 * s_links + 0.10 * official + 0.10 * has_wp + 0.05 * has_web + 0.10 * big
    return round(min(1.0, score), 3)


def merge_group(members, country):
    """Fusionne un groupe en une fiche publiée. Renvoie None si le groupe n'a que des sources d'enrichissement."""
    ms = _sorted(members)
    if all(m.get("_enrich_only") for m in ms):
        return None
    main = [m for m in ms if not m.get("_enrich_only")]
    first = main[0]
    ref = {}
    for m in ms:
        ref.setdefault(m["src"], m["sid"])
    wd = next((m["wd"] for m in ms if m.get("wd")), None)
    if wd:
        rid = "%s:wd:%s" % (country.lower(), wd)
    else:
        rid = "%s:%s:%s" % (country.lower(), first["src"], first["sid"])
    names = {}
    for lang in LANGS:
        for m in ms:
            v = m.get("n", {}).get(lang)
            if v:
                names[lang] = v
                break
    default = next((m["n"].get("_") for m in ms if m.get("n", {}).get("_")), None)
    if not default:
        default = names.get("fr") or names.get("nl") or names.get("de") or names.get("en")
    if not default:
        return None
    n = {"_": default}
    for lang, v in names.items():
        if v != default:
            n[lang] = v
    cats = []
    # Les sources d'enrichissement n'ajoutent pas de catégorie (leurs catégories sont trop larges).
    for m in main:
        for c in m["c"]:
            if c not in cats:
                cats.append(c)
    if len(cats) > 1 and cats[0] == "attraction":
        cats = cats[1:] + ["attraction"]
    rec = {"id": rid, "n": n, "c": cats[:3], "lat": first["lat"], "lon": first["lon"]}
    # Descriptions : sources officielles d'abord, puis Wikidata (courte), puis OSM.
    desc = {}
    for src in ("tvl", "lft", "dt", "wd", "osm"):
        for m in ms:
            if m["src"] != src:
                continue
            for lang, v in (m.get("d") or {}).items():
                # Une « description » qui répète le nom n'apporte rien.
                if norm_name(v) in set(norm_name(x) for x in n.values()):
                    continue
                desc.setdefault(lang, v)
    if desc:
        rec["d"] = desc
    for key in ("web", "oh", "fee", "wc", "io", "season", "img", "city"):
        for m in ms:
            if m.get(key) is not None:
                rec[key] = m[key]
                break
    wp = {}
    for m in ms:
        for lang, v in (m.get("wp") or {}).items():
            wp.setdefault(lang, v)
    if wp:
        rec["wp"] = wp
    rec["pop"] = popularity(ms)
    rec["s"] = sorted(ref.keys(), key=lambda s: SOURCE_PRIORITY.get(s, 9))
    rec["ref"] = ref
    return rec
