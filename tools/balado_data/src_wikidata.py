"""Source Wikidata (CC0) : lieux du pays avec coordonnées, libellés et descriptions courtes en 4 langues,
nombre de liens interwikis (signal de notoriété), titre des articles Wikipédia et image Commons.

Les textes Wikipédia (CC BY-SA 4.0) ne sont PAS copiés dans les données : l'app ne garde que le titre de l'article
et récupère le résumé à la demande, avec attribution et lien (voir docs/DATA_SOURCES.md).
WDQS : 60 s par requête, 5 requêtes parallèles par IP ; on enchaîne les requêtes une à une.

Robustesse (runners GitHub, souvent ralentis par l'API Wikidata) :
- un budget de temps par pays (`Budget`) : au-delà, plus aucune requête, on reprend le cache ;
- un cache d'un run à l'autre (`cache`, fichier restauré par actions/cache) : résultats de chaque classe et libellés de
  chaque entité. Une classe ou un lot en échec reprend la valeur de la veille ;
- requêtes wbgetentities légères (sans les déclarations, sauf pour les objets liés depuis OSM).
"""
import time
import urllib.error
import urllib.parse

from .common import http_json, r5


class Budget(object):
    """Échéance commune à toute l'étape Wikidata d'un pays (None = sans limite)."""

    def __init__(self, seconds=None):
        self.end = time.time() + seconds if seconds else None

    def left(self):
        return float("inf") if self.end is None else self.end - time.time()

    def over(self):
        return self.left() <= 0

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
# Titres Wikipédia gardés (1.5.0 : italien et espagnol, langues d'interface ajoutées ; beaucoup de lieux italiens ou
# espagnols n'ont un article que dans la langue du pays). Libellés et descriptions restent en 4 langues (poids).
WP_LANGS = LANGS + ("it", "es")
# Langues locales du pays (config `wd_local_langs`, 1.5.0 : da, it, es, pt…) : le libellé dans la langue du pays sert de
# nom local (`_`) aux fiches Wikidata sans nom OSM ; réglé par build.py.
LOCAL_LANGS = ()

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

# Même requête restreinte à un rectangle (service wikibase:box) : pour les grands pays (France, Allemagne), une classe
# trop fournie (églises…) dépasse les 60 s de WDQS ; on la découpe alors en tuiles, redécoupées en 4 si besoin.
BOX_QUERY = """
SELECT ?item ?coord ?links ?img ?web WHERE {
  SERVICE wikibase:box { ?item wdt:P625 ?coord .
    bd:serviceParam wikibase:cornerSouthWest "Point(%(w).4f %(s).4f)"^^geo:wktLiteral .
    bd:serviceParam wikibase:cornerNorthEast "Point(%(e).4f %(n).4f)"^^geo:wktLiteral . }
  { ?item wdt:P31 wd:%(cls)s . } UNION { ?item wdt:P31/wdt:P279 wd:%(cls)s . }
  ?item wdt:P17 wd:%(country)s ; wikibase:sitelinks ?links .
  FILTER NOT EXISTS { ?item wdt:P576 ?dissolved . }
  FILTER NOT EXISTS { ?item wdt:P31 wd:Q493522 . }
  OPTIONAL { ?item wdt:P18 ?img . }
  OPTIONAL { ?item wdt:P856 ?web . }
}
"""
TILE_DEG = 2.0
MAX_SPLIT = 2

WB_API = "https://www.wikidata.org/w/api.php"


def _apply_cached(rec, c):
    """Libellés, descriptions, titres Wikipédia et notoriété gardés au run précédent."""
    rec["_links"] = max(rec.get("_links", 0), c.get("links", 0))
    for key in ("n", "d", "wp"):
        if c.get(key):
            rec.setdefault(key, {}).update(c[key])
    for key in ("img", "web"):
        if c.get(key) and key not in rec:
            rec[key] = c[key]


def _remember(rec, ents):
    ents[rec["sid"]] = {"links": rec.get("_links", 0),
                        "n": {k: v for k, v in rec.get("n", {}).items() if k != "_" or LOCAL_LANGS},
                        "d": rec.get("d") or {}, "wp": rec.get("wp") or {}, "img": rec.get("img"), "web": rec.get("web")}


def _enrich(items, log, budget=None, cache=None, claims=False):
    """Libellés, descriptions (4 langues) et titres Wikipédia, par lots de 50 (API wbgetentities). Un lot en échec,
    ou tout ce qui reste quand le budget est épuisé, reprend le cache du run précédent."""
    budget = budget or Budget()
    ents = cache.setdefault("entities", {}) if cache is not None else {}
    # Entités absentes du cache d'abord : si le budget s'épuise, les runs suivants complètent le reste (au lieu de
    # redemander chaque jour les mêmes premières entités).
    ids = sorted(items, key=lambda q: (q in ents, q))
    fresh, cached, missing = 0, 0, 0
    t_start = time.time()
    for k in range(0, len(ids), 50):
        batch = ids[k:k + 50]
        res = {}
        if not budget.over():
            props = "labels|descriptions|sitelinks" + ("|claims" if claims else "")
            params = {"action": "wbgetentities", "ids": "|".join(batch), "format": "json", "props": props,
                      "languages": "|".join(LANGS + tuple(LOCAL_LANGS) + ("mul",)), "maxlag": "5"}
            if not claims:
                # objets des requêtes par classe : leur nombre de liens vient déjà de WDQS (wikibase:sitelinks)
                params["sitefilter"] = "|".join(l + "wiki" for l in WP_LANGS)
            for attempt in range(6):
                try:
                    res = http_json(WB_API, params=params, timeout=60, retries=3)
                except Exception as e:  # lot en échec : cache de la veille
                    log("  wikidata : lot %d en échec (%s)" % (k // 50, e))
                    res = {}
                    break
                if (res.get("error") or {}).get("code") != "maxlag":
                    break
                res = {}
                time.sleep(min(60, 5 * (attempt + 1)))  # serveurs en retard : on patiente, comme demandé par l'API
        got = res.get("entities") or {}
        for qid in batch:
            if qid not in got and qid in ents:
                _apply_cached(items[qid], ents[qid])
                cached += 1
            elif qid not in got:
                missing += 1
        for qid, ent in got.items():
            rec = items.get(qid)
            if not rec:
                continue
            fresh += 1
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
            for lang in WP_LANGS:
                sl = links.get(lang + "wiki")
                if sl:
                    rec.setdefault("wp", {})[lang] = sl["title"]
            for lang in LOCAL_LANGS:
                lv = (ent.get("labels") or {}).get(lang)
                if lv and "_" not in rec["n"]:
                    rec["n"]["_"] = lv["value"]
            mul = (ent.get("labels") or {}).get("mul")
            if mul and not rec["n"]:
                rec["n"]["_"] = mul["value"]  # libellé « toutes langues » quand aucune des 4 langues n'existe
            _remember(rec, ents)
        if not budget.over():
            time.sleep(0.3)
        if k and k % 5000 == 0:
            log("  wikidata : %d / %d entités (%.0f s)" % (k, len(ids), time.time() - t_start))
    log("  wikidata : libellés de %d entités : %d à jour, %d du cache, %d sans libellé%s"
        % (len(ids), fresh, cached, missing, " (budget épuisé)" if budget.over() else ""))


def _parse_point(wkt):
    # « Point(4.35 50.84) » ; on ignore les coordonnées d'autres globes.
    if not wkt.startswith("Point("):
        return None
    lon, lat = wkt[6:-1].split()
    return float(lat), float(lon)


def _sparql(q):
    """Une requête WDQS : 429 respecté (Retry-After, 3 fois au plus) ; un délai dépassé (500) n'est pas répété."""
    for attempt in range(4):
        try:
            return http_json(WDQS, data={"query": q}, headers={"Accept": "application/sparql-results+json"},
                             timeout=90, retries=0)["results"]["bindings"]
        except urllib.error.HTTPError as e:
            if e.code != 429 or attempt == 3:
                raise
            wait = e.headers.get("Retry-After")
            time.sleep(min(300, int(wait)) if wait and wait.isdigit() else 30 * (attempt + 1))


def _boxes(bbox):
    """Une emprise [s, w, n, e] ou une liste d'emprises (continent et îles, 1.6.0) → liste d'emprises."""
    return [bbox] if bbox and not isinstance(bbox[0], (list, tuple)) else list(bbox)


def _tiles(bbox, size):
    s, w, n, e = bbox
    out = []
    y = s
    while y < n:
        x = w
        while x < e:
            out.append((y, x, min(n, y + size), min(e, x + size)))
            x += size
        y += size
    return out


def _class_bindings(cls, country_qid, bbox, log, tiled=False, budget=None):
    """Résultats d'une classe : requête nationale, puis tuiles (redécoupées en 4) si elle échoue."""
    budget = budget or Budget()
    if not tiled:
        try:
            return _sparql(QUERY % {"cls": cls, "country": country_qid}), 0
        except Exception as e:  # délai dépassé (500) : découpage
            log("  wikidata %s : requête nationale en échec (%s), découpage en tuiles" % (cls, e))
    out, failed = [], 0
    todo = [(t, 0) for b in _boxes(bbox) for t in _tiles(b, TILE_DEG)]
    while todo:
        if budget.over():
            failed += len(todo)
            break
        (s, w, n, e), depth = todo.pop(0)
        try:
            out.extend(_sparql(BOX_QUERY % {"cls": cls, "country": country_qid, "s": s, "w": w, "n": n, "e": e}))
        except Exception as ex:
            if depth >= MAX_SPLIT:
                failed += 1
                log("  wikidata %s : tuile %.2f,%.2f abandonnée (%s)" % (cls, s, w, ex))
                continue
            my, mx = (s + n) / 2, (w + e) / 2
            todo.extend([((s, w, my, mx), depth + 1), ((s, mx, my, e), depth + 1),
                         ((my, w, n, mx), depth + 1), ((my, mx, n, e), depth + 1)])
        time.sleep(1.0)
    return out, failed


def _slim(bindings):
    """Résultats WDQS réduits à l'essentiel (cache compact)."""
    return [{k: {"value": v["value"]} for k, v in b.items()} for b in bindings]


def fetch(country_qid, bbox, log=print, tiled_classes=(), budget=None, cache=None):
    """Renvoie {qid: fiche brute}. Une fiche peut cumuler plusieurs catégories (classes multiples).
    `tiled_classes` : classes connues pour dépasser le délai au niveau national (découpées d'emblée).
    `budget` : Budget commun ; `cache` : dict du run précédent, mis à jour (classes et entités)."""
    budget = budget or Budget()
    classes_cache = cache.setdefault("classes", {}) if cache is not None else {}
    items = {}
    for cls, cat in CLASSES:
        t0 = time.time()
        bindings, failed = None, 0
        if not budget.over():
            try:
                bindings, failed = _class_bindings(cls, country_qid, bbox, log, tiled=cls in tiled_classes,
                                                   budget=budget)
            except Exception as e:  # une classe en échec n'arrête pas le pipeline
                log("  wikidata %s (%s) : échec %s" % (cls, cat, e))
        if bindings is not None and not failed:
            classes_cache[cls] = _slim(bindings)
        elif cls in classes_cache:
            log("  wikidata %s (%s) : résultats du run précédent repris" % (cls, cat))
            bindings = classes_cache[cls]
        if bindings is None:
            continue
        n = 0
        for b in bindings:
            qid = b["item"]["value"].rsplit("/", 1)[1]
            pt = _parse_point(b["coord"]["value"])
            if not pt:
                continue
            lat, lon = pt
            if int(b["links"]["value"]) < MIN_LINKS.get(cls, 0):
                continue
            if not any(b[0] <= lat <= b[2] and b[1] <= lon <= b[3] for b in _boxes(bbox)):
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
        log("  wikidata %s %-11s +%d (%.1f s%s)" % (cls, cat, n, time.time() - t0,
                                                   ", %d tuiles perdues" % failed if failed else ""))
        if not budget.over():
            time.sleep(1.0)
    _enrich(items, log, budget=budget, cache=cache)
    for rec in items.values():
        rec["c"].sort(key=lambda c: CAT_PRIORITY.index(c) if c in CAT_PRIORITY else 99)
    return items


# Catégorie principale quand un objet relève de plusieurs classes (cathédrale-musée -> religious).
CAT_PRIORITY = ["zoo", "aquarium", "theme_park", "water_park", "castle", "religious", "ruins", "mill", "tower",
                "cave", "waterfall", "beach", "nature", "garden", "park", "viewpoint", "brewery", "theatre",
                "cinema", "gallery", "museum", "memorial", "heritage", "attraction"]


def fetch_linked(osm_recs, known, log=print, budget=None, cache=None):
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
        # déclarations demandées ici seulement : image et site des objets hors requêtes par classe
        _enrich(items, log, budget=budget, cache=cache, claims=True)
    return items
