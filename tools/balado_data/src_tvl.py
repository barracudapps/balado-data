"""Source Toerisme Vlaanderen (Modellicentie voor gratis hergebruik v1.0, attribution « Bron: Toerisme Vlaanderen »).

Point d'accès SPARQL public, sans clé : https://linked.toerismevlaanderen.be/sparql
"""
from .common import clean_text, http_json, r5

SPARQL = "https://linked.toerismevlaanderen.be/sparql"

# Libellé anglais du type Toerisme Vlaanderen -> catégorie Balado (None = ignoré : pas une activité).
TYPE_MAP = {
    "Museum": "museum",
    "Building": "heritage",
    "Nature": "nature",
    "Playground": "playground",
    "Amusement park": "theme_park",
    "Excursion": "attraction",
    "Guided tour": "attraction",
    "Boat trip": "attraction",
    "Location": "attraction",
    "Sports location": "attraction",
    "Cemetery": "memorial",
    "Wellness center": "swimming",
}

PREFIX = """
PREFIX schema: <http://schema.org/>
PREFIX dct: <http://purl.org/dc/terms/>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
PREFIX locn: <http://www.w3.org/ns/locn#>
PREFIX geo: <http://www.w3.org/2003/01/geo/wgs84_pos#>
PREFIX foaf: <http://xmlns.com/foaf/0.1/>
PREFIX logies: <https://data.vlaanderen.be/ns/logies#>
"""

Q_MAIN = PREFIX + """
SELECT ?s ?name ?lat ?long ?type ?city WHERE {
  ?s a schema:TouristAttraction ; schema:name ?name ; locn:geometry ?g ; dct:type ?t .
  ?g geo:lat ?lat ; geo:long ?long .
  ?t skos:prefLabel ?type . FILTER(LANG(?type) = "en")
  OPTIONAL { ?s locn:address/locn:postName ?city }
} ORDER BY ?s LIMIT %d OFFSET %d
"""

Q_PAGE = PREFIX + """
SELECT ?s ?page WHERE { ?s a schema:TouristAttraction ; schema:contactPoint/foaf:page ?page . }
ORDER BY ?s LIMIT %d OFFSET %d
"""

Q_DESC = PREFIX + """
SELECT ?s ?v WHERE { ?s a schema:TouristAttraction ; logies:heeftBeschrijving/schema:value ?v . }
ORDER BY ?s LIMIT %d OFFSET %d
"""


def _paged(query, page=2000):
    off = 0
    while True:
        res = http_json(SPARQL, params={"query": query % (page, off)},
                        headers={"Accept": "application/sparql-results+json"})
        rows = res["results"]["bindings"]
        for r in rows:
            yield r
        if len(rows) < page:
            break
        off += page


def fetch(log=print):
    items = {}
    skipped = {}
    for b in _paged(Q_MAIN):
        sid = b["s"]["value"].rsplit("/", 1)[1]
        typ = b["type"]["value"]
        cat = TYPE_MAP.get(typ)
        if not cat:
            skipped[typ] = skipped.get(typ, 0) + 1
            continue
        rec = items.get(sid)
        if rec is None:
            rec = {"src": "tvl", "sid": sid, "n": {}, "c": [cat],
                   "lat": r5(b["lat"]["value"]), "lon": r5(b["long"]["value"])}
            items[sid] = rec
        lang = b["name"].get("xml:lang") or "_"
        rec["n"].setdefault(lang if lang in ("fr", "nl", "en", "de") else "_", b["name"]["value"])
        if b.get("city"):
            rec["city"] = b["city"]["value"]
    for b in _paged(Q_PAGE):
        sid = b["s"]["value"].rsplit("/", 1)[1]
        if sid in items and "web" not in items[sid] and b["page"]["value"].startswith("http"):
            items[sid]["web"] = b["page"]["value"]
    for b in _paged(Q_DESC):
        sid = b["s"]["value"].rsplit("/", 1)[1]
        if sid not in items:
            continue
        lang = b["v"].get("xml:lang")
        if lang in ("fr", "nl", "en", "de"):
            txt = clean_text(b["v"]["value"], 400)
            if txt:
                items[sid].setdefault("d", {}).setdefault(lang, txt)
    log("  tvl : %d attractions retenues, ignorées par type : %s" % (len(items), skipped))
    return items
