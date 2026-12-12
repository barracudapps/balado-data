"""Publication : JSON statiques compressés (gzip), découpés en zones de taille fixe, + manifeste.

Arborescence publiée (GitHub Pages du dépôt balado-data) :
  v1/countries.json                     pays disponibles
  v1/categories.json                    catégories, groupes, paliers (taxonomy.py)
  v1/<CC>/manifest.json                 version, zones (bbox, nombre, octets, sha256), comptes
  v1/<CC>/sources.json                  licences et attributions (écran « Sources »)
  v1/<CC>/places/<zone>.json.gz         fiches lieux d'une zone
  v1/<CC>/events/<zone>.json.gz         événements d'une zone (horizon glissant)
Une zone = carré de zone_size_deg degrés ; identifiant « <lat_idx>_<lon_idx> » avec idx = floor(coord / taille).
"""
import datetime
import math
import os

from .common import sha256_file, write_json
from .sources import sources_document
from .taxonomy import categories_document, tier_for

FORMAT_VERSION = 1


def zone_id(lat, lon, size):
    return "%d_%d" % (int(math.floor(lat / size)), int(math.floor(lon / size)))


def zone_bbox(zid, size):
    a, b = zid.split("_")
    la, lo = int(a) * size, int(b) * size
    return [round(la, 4), round(lo, 4), round(la + size, 4), round(lo + size, 4)]


def finalize_place(rec):
    """Ajoute le palier et retire les champs internes."""
    rec["t"] = tier_for(rec.get("pop", 0), rec["c"])
    return {k: v for k, v in rec.items() if not k.startswith("_")}


def publish(country_cfg, places, events, out_dir, stats):
    cc = country_cfg["country"]
    size = country_cfg["zone_size_deg"]
    base = os.path.join(out_dir, "v%d" % FORMAT_VERSION)
    cdir = os.path.join(base, cc)
    zones = {}
    for p in places:
        zones.setdefault(zone_id(p["lat"], p["lon"], size), {"places": [], "events": []})["places"].append(p)
    for e in events:
        zones.setdefault(zone_id(e["lat"], e["lon"], size), {"places": [], "events": []})["events"].append(e)
    zlist = []
    for zid in sorted(zones):
        z = zones[zid]
        entry = {"id": zid, "bbox": zone_bbox(zid, size), "places": len(z["places"]), "events": len(z["events"])}
        # Tri stable (par identifiant) : un même contenu donne le même fichier et la même empreinte.
        if z["places"]:
            path = os.path.join(cdir, "places", zid + ".json.gz")
            write_json(path, {"v": FORMAT_VERSION, "zone": zid,
                              "items": sorted(z["places"], key=lambda r: r["id"])}, gz=True)
            entry["p_bytes"] = os.path.getsize(path)
            entry["p_sha256"] = sha256_file(path)
        if z["events"]:
            path = os.path.join(cdir, "events", zid + ".json.gz")
            write_json(path, {"v": FORMAT_VERSION, "zone": zid,
                              "items": sorted(z["events"], key=lambda r: (r["start"], r["id"]))}, gz=True)
            entry["e_bytes"] = os.path.getsize(path)
            entry["e_sha256"] = sha256_file(path)
        zlist.append(entry)
    now = datetime.datetime.utcnow().replace(microsecond=0)
    manifest = {
        "v": FORMAT_VERSION,
        "country": cc,
        "generated": now.isoformat() + "Z",
        "version": now.strftime("%Y%m%d"),
        "zone_size_deg": size,
        "bbox": country_cfg["bbox"],
        "counts": stats,
        "zones": zlist,
    }
    write_json(os.path.join(cdir, "manifest.json"), manifest)
    write_json(os.path.join(cdir, "sources.json"), sources_document(stats.get("records_by_source", {})))
    write_json(os.path.join(base, "categories.json"), categories_document())
    countries_path = os.path.join(base, "countries.json")
    write_json(countries_path, {"v": FORMAT_VERSION, "countries": [
        {"id": cc, "name": country_cfg["name"], "bbox": country_cfg["bbox"], "center": country_cfg["center"],
         "manifest": "%s/manifest.json" % cc}]})
    return manifest
