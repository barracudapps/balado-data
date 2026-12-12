"""Source Wikidata (CC0) : lieux du pays avec coordonnées, libellés et descriptions courtes en 4 langues,
nombre de liens interwikis (signal de notoriété), titre des articles Wikipédia et image Commons.

Les textes Wikipédia (CC BY-SA 4.0) ne sont PAS copiés dans les données : l'app ne garde que le titre de l'article
et récupère le résumé à la demande, avec attribution et lien (voir docs/DATA_SOURCES.md).
WDQS : 60 s par requête, 5 requêtes parallèles par IP ; on enchaîne les requêtes une à une.
"""
import time
import urllib.parse

from .common import http_json, r5

WDQS = "https://query.wikidata.org/sparql"

# Classe Wikidata -> catégorie Balado. Sous-classes directes incluses (P279 sur un niveau).
CLASSES = [
    ("Q33506", "museum"),        # musée
    ("Q207694", "museum"),       # musée d'art
    ("Q1007870", "gallery"),     # galerie d'art
    ("Q23413", "castle"),        # château fort
    ("Q751876", "castle"),       # château (demeure)
    ("Q57821", "castle"),        # fortification
    ("Q16970", "religious"),     # église (bâtiment)
    ("Q2977", "religious"),      # cathédrale
    ("Q160742", "religious"),    # abbaye
    ("Q44613", "religious"),     # monastère
    ("Q109607", "ruins"),        # ruines
    ("Q839954", "ruins"),        # site archéologique
    ("Q4989906", "heritage"),    # monument
    ("Q5003624", "memorial"),    # mémorial
    ("Q38720", "mill"),          # moulin à vent
    ("Q185187", "mill"),         # moulin à eau
    ("Q39715", "tower"),         # phare
    ("Q1440300", "tower"),       # tour d'observation
    ("Q22698", "park"),          # parc
    ("Q167346", "garden"),       # jardin botanique
    ("Q179049", "nature"),       # réserve naturelle
    ("Q34038", "waterfall"),     # chute d'eau
    ("Q35509", "cave"),          # grotte
    ("Q40080", "beach"),         # plage
    ("Q43501", "zoo"),           # zoo
    ("Q2281788", "aquarium"),    # aquarium public
    ("Q194195", "theme_park"),   # parc d'attractions
    ("Q740326", "water_park"),   # parc aquatique
    ("Q24354", "theatre"),       # salle de théâtre
    ("Q41253", "cinema"),        # cinéma (salle)
    ("Q131734", "brewery"),      # brasserie
    ("Q570116", "attraction"),   # attraction touristique
    ("Q6017969", "viewpoint"),   # point de vue
    ("Q174782", "heritage"),     # place (urbanisme) : seulement les places notables (MIN_LINKS)
]

# Seuil de notoriété (sitelinks) pour les classes trop larges.
MIN_LINKS = {"Q174782": 8}

LANGS = ("fr", "nl", "en", "de")

# Requête légère par classe ; libellés, descriptions et titres Wikipédia viennent ensuite de wbgetentities.
QUERY = """
SELECT ?item ?coord ?links ?img ?web WHERE {
  { ?item wdt:P31 wd:%(cls)s . } UNION { ?item wdt:P31/wdt:P279 wd:%(cls)s . }
  ?item wdt:P17 wd:%(country)s ; wdt:P625 ?coord ; wikibase:sitelinks ?links .
  FILTER NOT EXISTS { ?item wdt:P576 ?dissolved . }
  FILTER NOT EXISTS { ?item wdt:P31 wd:Q493522 . }
  OPTIONAL { ?item wdt:P18 ?img . }
  OPTIONAL { ?item wdt:P856 ?web . }
}
"""

WB_API = "https://www.wikidata.org/w/api.php"


def _enrich(items, log):
    """Libellés, descriptions (4 langues) et titres Wikipédia, par lots de 50 (API wbgetentities)."""
    ids = sorted(items)
    for k in range(0, len(ids), 50):
        batch = ids[k:k + 50]
        params = {"action": "wbgetentities", "ids": "|".join(batch), "format": "json",
                  "props": "labels|descriptions|sitelinks|claims", "languages": "|".join(LANGS), "maxlag": "5"}
        for attempt in range(5):
            res = http_json(WB_API, params=params)
            if (res.get("error") or {}).get("code") != "maxlag":
                break
            time.sleep(5 * (attempt + 1))  # serveurs en retard : on patiente, comme demandé par l'API
        for qid, ent in (res.get("entities") or {}).items():
            rec = items.get(qid)
            if not rec:
                continue
            links = ent.get("sitelinks") or {}
            rec["_links"] = max(rec.get("_links", 0), len(links))
            claims = ent.get("claims") or {}
            if "img" not in rec and claims.get("P18"):
                try:
                    rec["img"] = claims["P18"][0]["mainsnak"]["datavalue"]["value"]
                except (KeyError, IndexError):
                    pass
            if "web" not in rec and claims.get("P856"):
                try:
                    rec["web"] = claims["P856"][0]["mainsnak"]["datavalue"]["value"]
                except (KeyError, IndexError):
                    pass
            for lang in LANGS:
                lv = (ent.get("labels") or {}).get(lang)
                if lv:
                    rec["n"][lang] = lv["value"]
                dv = (ent.get("descriptions") or {}).get(lang)
                if dv:
                    rec.setdefault("d", {})[lang] = dv["value"][:200]
                sl = links.get(lang + "wiki")
                if sl:
                    rec.setdefault("wp", {})[lang] = sl["title"]
        time.sleep(0.3)
    log("  wikidata : libellés de %d entités" % len(ids))


def _parse_point(wkt):
    # « Point(4.35 50.84) » ; on ignore les coordonnées d'autres globes.
    if not wkt.startswith("Point("):
        return None
    lon, lat = wkt[6:-1].split()
    return float(lat), float(lon)


def fetch(country_qid, bbox, log=print):
    """Renvoie {qid: fiche brute}. Une fiche peut cumuler plusieurs catégories (classes multiples)."""
    items = {}
    for cls, cat in CLASSES:
        q = QUERY % {"cls": cls, "country": country_qid}
        t0 = time.time()
        try:
            res = http_json(WDQS, data={"query": q}, headers={"Accept": "application/sparql-results+json"},
                            timeout=90, retries=1)
        except Exception as e:  # une classe en échec n'arrête pas le pipeline
            log("  wikidata %s (%s) : échec %s" % (cls, cat, e))
            continue
        n = 0
        for b in res["results"]["bindings"]:
            qid = b["item"]["value"].rsplit("/", 1)[1]
            pt = _parse_point(b["coord"]["value"])
            if not pt:
                continue
            lat, lon = pt
            if int(b["links"]["value"]) < MIN_LINKS.get(cls, 0):
                continue
            if not (bbox[0] <= lat <= bbox[2] and bbox[1] <= lon <= bbox[3]):
                continue
            rec = items.get(qid)
            if rec is None:
                rec = {"src": "wd", "sid": qid, "wd": qid, "n": {}, "c": [], "lat": r5(lat), "lon": r5(lon),
                       "_links": int(b["links"]["value"])}
                items[qid] = rec
                n += 1
            if cat not in rec["c"]:
                rec["c"].append(cat)
            if b.get("img") and "img" not in rec:
                # Nom de fichier Commons ; l'app récupère auteur et licence de l'image avant de l'afficher.
                rec["img"] = urllib.parse.unquote(b["img"]["value"].rsplit("/", 1)[1])
            if b.get("web") and "web" not in rec:
                rec["web"] = b["web"]["value"]
        log("  wikidata %s %-11s +%d (%.1f s)" % (cls, cat, n, time.time() - t0))
        time.sleep(1.0)
    _enrich(items, log)
    for rec in items.values():
        rec["c"].sort(key=lambda c: CAT_PRIORITY.index(c) if c in CAT_PRIORITY else 99)
    return items


# Catégorie principale quand un objet relève de plusieurs classes (cathédrale-musée -> religious).
CAT_PRIORITY = ["zoo", "aquarium", "theme_park", "water_park", "castle", "religious", "ruins", "mill", "tower",
                "cave", "waterfall", "beach", "nature", "garden", "park", "viewpoint", "brewery", "theatre",
                "cinema", "gallery", "museum", "memorial", "heritage", "attraction"]


def fetch_linked(osm_recs, known, log=print):
    """Fiches Wikidata des objets OSM portant wikidata=Q… absents des requêtes par classe : notoriété (sitelinks),
    libellés, descriptions, titres Wikipédia. Catégorie et position reprises de l'objet OSM."""
    items = {}
    for r in osm_recs:
        q = r.get("wd")
        if not q or q in known or q in items:
            continue
        items[q] = {"src": "wd", "sid": q, "wd": q, "n": {}, "c": list(r["c"]), "lat": r["lat"], "lon": r["lon"],
                    "_links": 0}
    if items:
        _enrich(items, log)
    return items
