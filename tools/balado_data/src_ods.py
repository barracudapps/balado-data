"""Sources publiées sur des portails Opendatasoft (API Explore v2.1, sans clé).

- visit.brussels via la Ville de Bruxelles (CC BY 4.0) : sert à ENRICHIR les fiches déjà trouvées (noms FR/NL,
  site web, catégorie). Ses coordonnées viennent en partie de Google Maps (citées dans ses attributions) : on ne
  crée donc pas de fiche à partir de ses seules coordonnées (prudence, voir docs/DATA_SOURCES.md).
- Points Verts de l'ADEPS (Fédération Wallonie-Bruxelles, CC BY 4.0) : marches balisées du dimanche (événements).
  Les champs personnels (nom, prénom, GSM de l'organisateur) ne sont jamais copiés.
- Pivot (CGT) et iMio : licence non précisée sur le portail -> désactivés tant que le propriétaire n'a pas
  obtenu une confirmation écrite (voir docs/DATA_SOURCES.md, « À faire par le propriétaire »).
"""
import datetime

from .common import clean_text, http_json, r5


def _records(base, dataset, where=None, select=None, order_by=None, page=100, max_rows=20000):
    """Lit un jeu de données page par page (l'API limite offset+limit à 10 000 : on passe à l'export au-delà)."""
    if max_rows > 9900:
        params = {"lang": "fr", "timezone": "UTC"}
        if where:
            params["where"] = where
        if select:
            params["select"] = select
        data = http_json("%s/api/explore/v2.1/catalog/datasets/%s/exports/json" % (base, dataset), params=params)
        for r in data[:max_rows]:
            yield r
        return
    off = 0
    while off < max_rows:
        params = {"limit": page, "offset": off}
        if where:
            params["where"] = where
        if select:
            params["select"] = select
        if order_by:
            params["order_by"] = order_by
        res = http_json("%s/api/explore/v2.1/catalog/datasets/%s/records" % (base, dataset), params=params)
        rows = res.get("results", [])
        for r in rows:
            yield r
        if len(rows) < page:
            break
        off += page


# Catégorie visit.brussels (EN) -> catégorie Balado.
VBX_MAP = [
    ("Museum", "museum"), ("Art gallery", "gallery"), ("Gallery", "gallery"), ("Cinema", "cinema"),
    ("Performing Arts Venue", "theatre"), ("Concert hall", "theatre"), ("Park", "park"),
    ("Monument", "heritage"), ("Heritage", "heritage"), ("Church", "religious"), ("Market", "market"),
    ("Attractions", "attraction"),
]


def fetch_visitbrussels(log=print):
    base = "https://opendata.brussels.be"
    out = {}
    for r in _records(base, "lieux_culturels_touristiques_evenementiels_visitbrussels_vbx", max_rows=5000):
        gp = r.get("add_geo_point_2") or {}
        if not gp.get("lat"):
            continue
        cats = r.get("visit_category_en_multi") or []
        cat = None
        for key, c in VBX_MAP:
            if any(key.lower() in (x or "").lower() for x in cats):
                cat = c
                break
        if not cat:
            continue
        n = {}
        if r.get("translations_fr_name"):
            n["fr"] = r["translations_fr_name"]
        if r.get("translations_nl_name"):
            n["nl"] = r["translations_nl_name"]
        rec = {"src": "vbx", "sid": str(r["id"]), "n": n, "c": [cat], "lat": r5(gp["lat"]), "lon": r5(gp["lon"]),
               "_enrich_only": True}
        if r.get("translations_fr_website"):
            rec["web"] = r["translations_fr_website"]
        if r.get("add_municipality_fr"):
            rec["city"] = r["add_municipality_fr"]
        out[rec["sid"]] = rec
    log("  visit.brussels : %d lieux (enrichissement seulement)" % len(out))
    return out


def fetch_points_verts(today=None, horizon_days=120, log=print):
    """Marches Points Verts à venir (aujourd'hui .. +horizon). Événements d'une journée, 8 h – 18 h."""
    today = today or datetime.date.today()
    end = today + datetime.timedelta(days=horizon_days)
    where = "date >= date'%s' AND date <= date'%s'" % (today.isoformat(), end.isoformat())
    out = []
    base = "https://www.odwb.be"
    for r in _records(base, "points-verts-de-ladeps", where=where, order_by="date", max_rows=5000):
        if (r.get("statut") or "").upper() not in ("OK", "MODIFIE", "MODIFIÉ"):
            continue
        gp = r.get("geopoint") or {}
        if not gp.get("lat"):
            continue
        dists = ["5", "10"] if r.get("10km") == "Oui" else ["5"]
        if r.get("15km") == "Oui":
            dists.append("15")
        dists.append("20")
        loc = (r.get("entite") or r.get("localite") or "").title()
        ev = {
            "src": "adeps",
            "sid": "pv-%s" % r["id"],
            "n": {"fr": "Marche Points Verts – %s" % loc, "nl": "Wandeling Points Verts – %s" % loc,
                  "en": "Points Verts walk – %s" % loc, "de": "Points-Verts-Wanderung – %s" % loc},
            "c": ["ev_walk"],
            "lat": r5(gp["lat"]), "lon": r5(gp["lon"]),
            "start": "%sT08:00" % r["date"], "end": "%sT18:00" % r["date"],
            "fee": False,
            "venue": clean_text(" ".join(x for x in [r.get("lieu_de_rendez_vous"), r.get("localite")] if x), 120),
            "org": clean_text(r.get("groupement"), 80),
            "km": dists,
            "web": "https://www.odwb.be/explore/dataset/points-verts-de-ladeps/",
        }
        flags = []
        if r.get("pmr") == "Oui":
            ev["wc"] = "limited"
        if r.get("poussettes") == "Oui":
            flags.append("stroller")
        if r.get("velo") == "Oui" or r.get("vtt") == "Oui":
            flags.append("bike")
        if r.get("balade_guidee") == "Oui":
            flags.append("guided")
        if flags:
            ev["f"] = flags
        out.append(ev)
    log("  Points Verts : %d marches à venir" % len(out))
    return out
