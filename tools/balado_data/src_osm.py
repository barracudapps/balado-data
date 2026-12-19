"""Source OpenStreetMap (ODbL 1.0) : extrait Geofabrik du pays, filtré par osmium-tool.

On n'interroge pas l'Overpass public : sa politique déconseille l'usage par des apps et l'interdit presque toujours
en usage commercial. L'extrait quotidien Geofabrik (fichier .osm.pbf) est téléchargé une fois par jour.
"""
import json
import os
import subprocess

from .common import CURL_SAFE, USER_AGENT, clean_text, r5

# Filtre osmium (large) ; la sélection fine se fait dans classify().
OSMIUM_FILTERS = [
    "nwr/tourism=attraction,museum,gallery,viewpoint,zoo,aquarium,theme_park,artwork,picnic_site",
    "nwr/historic=castle,monument,memorial,ruins,fort,archaeological_site,city_gate,manor,palace,tower,citywalls",
    "nwr/leisure=park,garden,nature_reserve,water_park,swimming_area,beach_resort,miniature_golf,escape_game,"
    "bowling_alley,trampoline_park,playground,ice_rink,horse_riding,sports_centre,swimming_pool",
    "nwr/amenity=theatre,cinema,arts_centre,planetarium,marketplace",
    "nwr/natural=beach,cave_entrance,waterfall,peak",
    "nwr/waterway=waterfall",
    "nwr/man_made=windmill,watermill,lighthouse,tower",
    "nwr/building=church,cathedral,chapel,basilica,abbey",
    "nwr/amenity=place_of_worship",
    "nwr/craft=brewery",
    "nwr/zoo=petting_zoo,farm",
]


def _named(t):
    return t.get("name") or t.get("name:fr") or t.get("name:nl") or t.get("name:de") or t.get("name:en")


def classify(t):
    """Catégorie Balado d'après les étiquettes OSM, ou None si l'objet n'est pas une activité retenue."""
    if t.get("access") in ("private", "no") or "disused" in " ".join(t.keys()):
        return None
    named = bool(_named(t))
    has_wd = bool(t.get("wikidata"))
    tour = t.get("tourism")
    hist = t.get("historic")
    leis = t.get("leisure")
    amen = t.get("amenity")
    nat = t.get("natural")
    mm = t.get("man_made")
    sport = t.get("sport", "")
    if t.get("zoo") in ("petting_zoo", "farm") and named:
        return "farm"
    if tour == "museum":
        return "museum" if named else None
    if tour == "gallery":
        return "gallery" if named else None
    if tour == "zoo":
        return "zoo" if named else None
    if tour == "aquarium":
        return "aquarium" if named else None
    if tour == "theme_park":
        return "theme_park" if named else None
    if tour == "viewpoint":
        # Les points de vue sans nom restent utiles (pépites), mais on exige au moins un nom ou un lien.
        return "viewpoint" if (named or has_wd) else None
    if amen == "planetarium":
        return "planetarium" if named else None
    if hist in ("castle", "palace", "manor", "fort"):
        return "castle" if named else None
    if hist in ("ruins", "archaeological_site"):
        return "ruins" if named else None
    if hist == "memorial":
        return "memorial" if (named and has_wd) else None
    if hist in ("monument", "city_gate", "citywalls", "tower"):
        return "heritage" if named else None
    if mm in ("windmill", "watermill"):
        return "mill" if named else None
    if mm == "lighthouse":
        return "tower" if named else None
    if mm == "tower" and t.get("tower:type") == "observation":
        return "tower" if named else None
    if nat == "waterfall" or t.get("waterway") == "waterfall":
        return "waterfall" if named else None
    if nat == "cave_entrance":
        return "cave" if named else None
    if nat == "beach" or leis == "beach_resort":
        return "beach" if named else None
    if nat == "peak":
        return "viewpoint" if has_wd else None
    if leis == "nature_reserve":
        return "nature" if named else None
    if leis == "park":
        return "park" if named else None
    if leis == "garden":
        return "garden" if (named and t.get("garden:type") not in ("residential", "private")) else None
    if leis == "water_park":
        return "water_park" if named else None
    if leis == "swimming_area":
        return "swim_outdoor" if named else None
    if leis == "swimming_pool" or (leis == "sports_centre" and "swimming" in sport):
        if leis == "swimming_pool" and t.get("access") not in (None, "yes", "public", "customers"):
            return None
        return "swimming" if (named and t.get("location") != "outdoor") else None
    if leis == "sports_centre" and "climbing" in sport:
        return "climbing" if named else None
    if leis == "miniature_golf":
        return "minigolf" if named else None
    if leis == "escape_game":
        return "escape_game" if named else None
    if leis == "bowling_alley":
        return "bowling" if named else None
    if leis == "trampoline_park":
        return "trampoline" if named else None
    if leis == "ice_rink":
        return "ice_rink" if (named and t.get("seasonal") != "yes") else None
    if leis == "horse_riding":
        return "riding" if named else None
    if leis == "playground":
        return "playground" if named else None
    if amen == "theatre":
        return "theatre" if named else None
    if amen == "cinema":
        return "cinema" if named else None
    if amen == "arts_centre":
        return "arts_centre" if named else None
    if amen == "marketplace":
        return "market" if named else None
    if t.get("craft") == "brewery":
        return "brewery" if named else None
    if amen == "place_of_worship" or t.get("building") in ("church", "cathedral", "chapel", "basilica", "abbey"):
        # Des milliers d'églises : on ne garde que celles décrites dans Wikidata (patrimoine notable).
        return "religious" if (named and has_wd) else None
    if tour == "artwork":
        return "artwork" if (named and (has_wd or t.get("artwork_type") in ("mural", "sculpture", "statue"))) else None
    if tour == "picnic_site":
        return "picnic" if named else None
    if tour == "attraction":
        return "attraction" if named else None
    return None


def _names(t):
    out = {}
    for lang in ("fr", "nl", "en", "de"):
        v = t.get("name:" + lang)
        if v:
            out[lang] = v
    if t.get("name"):
        out["_"] = t["name"]
    return out


def _centroid(geom):
    """Centre approximatif (moyenne des sommets) ; suffisant pour une épingle sur la carte."""
    typ = geom["type"]
    c = geom["coordinates"]
    if typ == "Point":
        return c[1], c[0]
    pts = []

    def walk(x):
        if isinstance(x[0], (int, float)):
            pts.append(x)
        else:
            for y in x:
                walk(y)

    walk(c)
    if not pts:
        return None
    lon = sum(p[0] for p in pts) / len(pts)
    lat = sum(p[1] for p in pts) / len(pts)
    return lat, lon


def _fee(t):
    v = t.get("fee")
    if v == "no":
        return False
    if v == "yes":
        return True
    return None


def download_extract(url, dest, fallbacks=(), log=print):
    """Extrait du pays : serveur principal, puis miroirs (config `osm_extract_fallback`) si le premier refuse la
    connexion (Geofabrik limite parfois les adresses des runners). Mêmes données OSM, même licence ODbL."""
    for i, u in enumerate([url] + list(fallbacks)):
        try:
            return _download_one(u, dest)
        except subprocess.CalledProcessError as e:
            if os.path.exists(dest):
                os.remove(dest)
            if i == len(fallbacks):
                raise
            log("  extrait indisponible sur %s (%s), essai du miroir suivant" % (u, e.returncode))


def merge_extras(pbf, extras, work_dir, log=print):
    """Télécharge les extraits complémentaires d'un pays (`osm_extra_extracts` : [{url, fallback}]) et les fusionne
    avec l'extrait principal (osmium merge, entrées triées comme celles de Geofabrik). Renvoie le chemin fusionné."""
    parts = [pbf]
    for i, ex in enumerate(extras):
        log("OSM : extrait complémentaire %s" % ex["url"])
        parts.append(download_extract(ex["url"], os.path.join(work_dir, "extra%d.osm.pbf" % i), ex.get("fallback", []),
                                      log=log))
    merged = os.path.join(work_dir, "merged.osm.pbf")
    subprocess.check_call(["osmium", "merge", "--overwrite", "-o", merged] + parts)
    for p in parts:
        os.remove(p)
    os.rename(merged, pbf)
    return pbf


def _download_one(url, dest):
    """Télécharge l'extrait du pays s'il n'est pas déjà là (curl : reprise et suivi des redirections).
    osmium tags-filter lit l'extrait en flux (mémoire faible) mais en deux passes (objets référencés par les chemins
    retenus) : l'extrait doit donc être sur disque, et il est supprimé dès le filtrage fait (build.py)."""
    if os.path.exists(dest) and os.path.getsize(dest) > 1000000:
        return dest
    subprocess.check_call(["curl", "-sSfL", "-A", USER_AGENT] + CURL_SAFE + ["-o", dest, url])
    return dest


def extract(pbf_path, work_dir):
    """Filtre le .pbf puis l'exporte en GeoJSON par lignes ; renvoie la liste de fiches brutes OSM."""
    os.makedirs(work_dir, exist_ok=True)
    filtered = os.path.join(work_dir, "filtered.osm.pbf")
    seq = os.path.join(work_dir, "filtered.geojsonseq")
    subprocess.check_call(["osmium", "tags-filter", "--overwrite", "-o", filtered, pbf_path] + OSMIUM_FILTERS)
    subprocess.check_call(["osmium", "export", "--overwrite", "-f", "geojsonseq", "-o", seq,
                           "--add-unique-id=type_id", "--geometry-types=point,linestring,polygon", filtered])
    os.remove(filtered)
    out = []
    with open(seq, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip().lstrip("\x1e")
            if not line:
                continue
            feat = json.loads(line)
            t = feat.get("properties") or {}
            cat = classify(t)
            if not cat:
                continue
            c = _centroid(feat["geometry"])
            if not c:
                continue
            oid = feat.get("id") or t.get("@id")
            rec = {
                "src": "osm",
                "sid": oid,
                "n": _names(t),
                "c": [cat],
                "lat": r5(c[0]),
                "lon": r5(c[1]),
            }
            if t.get("wikidata", "").startswith("Q"):
                rec["wd"] = t["wikidata"].split(";")[0].strip()
            if t.get("website") or t.get("contact:website"):
                rec["web"] = (t.get("website") or t.get("contact:website")).split(";")[0].strip()
            if t.get("opening_hours"):
                rec["oh"] = t["opening_hours"][:200]
            fee = _fee(t)
            if fee is not None:
                rec["fee"] = fee
            if t.get("wheelchair") in ("yes", "limited", "no"):
                rec["wc"] = t["wheelchair"]
            if t.get("indoor") == "yes" or t.get("covered") == "yes":
                rec["io"] = "i"
            if t.get("seasonal") and t.get("seasonal") not in ("no",):
                rec["season"] = t["seasonal"][:60]
            desc = clean_text(t.get("description"), 300)
            if desc:
                rec["d"] = {"_": desc}
            if t.get("wikipedia"):
                wp = t["wikipedia"]
                if ":" in wp:
                    lang, title = wp.split(":", 1)
                    if lang in ("fr", "nl", "en", "de", "it", "es"):
                        rec["wp"] = {lang: title}
            # Taille de l'objet : un grand parc ou un château pèsent plus qu'un banc (signal de popularité faible).
            rec["_area"] = 1 if feat["geometry"]["type"] != "Point" else 0
            rec["_tags"] = len(t)
            out.append(rec)
    os.remove(seq)
    # osmium exporte un chemin fermé deux fois : ligne (w<id>) et surface (a<2*id>). On garde la surface.
    areas = set(r["sid"] for r in out if r["sid"].startswith("a"))
    out = [r for r in out if not (r["sid"].startswith("w") and "a%d" % (2 * int(r["sid"][1:])) in areas)]
    return out
