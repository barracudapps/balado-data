#!/usr/bin/env python3
"""Pipeline de données Balado : récupère les sources ouvertes d'un pays, normalise, déduplique, publie.

Usage :
  python3 tools/build.py --country BE --out site --work /tmp/balado-work
  python3 tools/build.py --country BE --out site --skip osm        # pour tester sans l'extrait OSM
  python3 tools/build.py --country BE --out site --audit audit.json # journal des fusions (vérification)

Python 3.9 compatible. Dépendance externe : osmium-tool (brew install osmium-tool / apt install osmium-tool).
"""
import argparse
import collections
import gzip
import datetime
import json
import os
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from balado_data import borders, dedup, publish, roads, trails, src_dt, src_lft, src_ods, src_osm, src_rce, src_tvl, src_wikidata  # noqa: E402
from balado_data.sources import SOURCES  # noqa: E402
from balado_data.common import boxes_of, in_boxes  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def log(msg):
    print(msg, flush=True)


def optional(name, fn, deadline_s=1800, default=None):
    """Source officielle facultative : une erreur ou un serveur qui ne répond plus (réponse au goutte-à-goutte, que le
    délai des sockets ne détecte pas) ne bloque pas le job jusqu'à sa limite de 6 h. Le pays est publié sans elle."""
    box = {}

    def run():
        try:
            box["v"] = fn()
        except Exception as e:  # noqa: BLE001
            box["e"] = e

    t = threading.Thread(target=run, daemon=True)
    t.start()
    t.join(deadline_s)
    if t.is_alive():
        log("  %s : pas de réponse en %d min, source ignorée pour ce run" % (name, deadline_s // 60))
        return default
    if "e" in box:
        log("  %s : échec (%s), source ignorée pour ce run" % (name, box["e"]))
        return default
    return box["v"]


def load_cache(path):
    """Cache Wikidata du run précédent (JSON gzip, restauré par actions/cache), ou vide."""
    if path and os.path.exists(path):
        try:
            with gzip.open(path, "rt", encoding="utf-8") as f:
                c = json.load(f)
            log("  cache Wikidata : %d classes, %d entités" % (len(c.get("classes", {})), len(c.get("entities", {}))))
            return c
        except (OSError, ValueError) as e:
            log("  cache Wikidata illisible (%s)" % e)
    return {"classes": {}, "entities": {}}


def save_cache(path, cache):
    if path:
        with gzip.open(path, "wt", encoding="utf-8") as f:
            json.dump(cache, f, separators=(",", ":"))


def load_config(cc):
    with open(os.path.join(HERE, "config", cc + ".json"), encoding="utf-8") as f:
        return json.load(f)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--country", default="BE")
    ap.add_argument("--out", required=True, help="dossier publié (racine GitHub Pages)")
    ap.add_argument("--work", default="work", help="dossier de travail (extrait OSM, fichiers bruts)")
    ap.add_argument("--skip", default="", help="sources à ignorer, séparées par des virgules")
    ap.add_argument("--pbf", help="extrait .osm.pbf déjà téléchargé")
    ap.add_argument("--audit", help="écrit le journal des fusions (JSON) pour vérification manuelle")
    ap.add_argument("--min-places", type=int, default=None, help="échoue si moins de fiches (garde-fou CI ; "
                    "par défaut min_places du fichier de config)")
    ap.add_argument("--wd-cache", help="cache Wikidata d'un run à l'autre (.json.gz, lu puis réécrit)")
    ap.add_argument("--bbox", help="minLat,minLon,maxLat,maxLon : échantillon régional (test local, avec --pbf)")
    ap.add_argument("--keep-pbf", action="store_true", help="garde l'extrait OSM téléchargé (tests locaux)")
    args = ap.parse_args(argv)
    cfg = load_config(args.country)
    skip = set(s for s in args.skip.split(",") if s)
    if args.bbox:
        cfg["bbox"] = [float(x) for x in args.bbox.split(",")]
        cfg.pop("bbox_extra", None)
        cfg["min_places"] = 0
    for s in cfg["sources"]:
        if s not in SOURCES:
            raise SystemExit("source %s absente du registre sources.py" % s)
    os.makedirs(args.work, exist_ok=True)
    t0 = time.time()
    timings = {}
    updated = {}
    today = datetime.date.today().isoformat()

    def step(name, t):
        timings[name] = round(time.time() - t, 1)
        log("  [%s : %.0f s]" % (name, timings[name]))

    raw = []
    extras = {}
    if "osm" not in skip:
        t = time.time()
        log("OSM : extrait %s" % cfg["osm_extract"])
        pbf = args.pbf or src_osm.download_extract(cfg["osm_extract"], os.path.join(args.work, "country.osm.pbf"),
                                                   cfg.get("osm_extract_fallback", []), log=log)
        # extraits complémentaires (1.6.0 : les Canaries, absentes de l'extrait Geofabrik de l'Espagne), fusionnés
        # avec osmium merge : lieux, graphe routier et itinéraires en sortent comme pour le continent
        if not args.pbf and cfg.get("osm_extra_extracts"):
            pbf = src_osm.merge_extras(pbf, cfg["osm_extra_extracts"], args.work, log=log)
        step("osm_download", t)
        t = time.time()
        osm = src_osm.extract(pbf, os.path.join(args.work, "osm"))
        step("osm_filter", t)
        # graphe routier et itinéraires balisés (« Sur la route », « Itinéraires découverte »), depuis le même extrait ;
        # un échec ici n'empêche jamais la publication des lieux
        if "extras" not in skip:
            extras_dir = os.path.join(args.out, "v%d" % publish.FORMAT_VERSION, args.country)
            for name, mod in (("roads", roads), ("trails", trails)):
                t = time.time()
                try:
                    info = mod.build(args.country, pbf, extras_dir, os.path.join(args.work, name), today)
                    extras[name] = info
                    log("  %s : %s" % (name, json.dumps(info)))
                except Exception as e:  # noqa: BLE001
                    log("  %s : échec (%s), publié sans" % (name, e))
                step(name, t)
            t = time.time()
        if not args.pbf and not args.keep_pbf:
            os.remove(pbf)  # disque des runners limité : l'extrait (jusqu'à 5 Go) part dès qu'il est filtré
        log("  osm : %d objets retenus" % len(osm))
        raw.extend(osm)
        updated["osm"] = today
    if "wd" not in skip:
        t = time.time()
        log("Wikidata")
        budget = src_wikidata.Budget(cfg.get("wd_budget_min", 120) * 60)
        src_wikidata.LOCAL_LANGS = tuple(cfg.get("wd_local_langs", []))
        wd_cache = load_cache(args.wd_cache)
        wd = src_wikidata.fetch(cfg["wikidata"], boxes_of(cfg), log=log, tiled_classes=cfg.get("wd_tiled", []),
                                budget=budget, cache=wd_cache)
        raw.extend(wd.values())
        linked = src_wikidata.fetch_linked([r for r in raw if r["src"] == "osm"], wd, log=log, budget=budget,
                                           cache=wd_cache)
        save_cache(args.wd_cache, wd_cache)
        log("  wikidata liés depuis OSM : %d" % len(linked))
        raw.extend(linked.values())
        updated["wd"] = today
        step("wikidata", t)
    if "tvl" not in skip and "tvl" in cfg["sources"]:
        log("Toerisme Vlaanderen")
        raw.extend(optional("tvl", lambda: src_tvl.fetch(log=log), default={}).values())
        updated["tvl"] = today
    if "vbx" not in skip and "vbx" in cfg["sources"]:
        log("visit.brussels")
        raw.extend(optional("vbx", lambda: src_ods.fetch_visitbrussels(log=log), default={}).values())
        updated["vbx"] = today
    events_raw = []
    if "adeps" not in skip and "adeps" in cfg["sources"]:
        log("Points Verts ADEPS")
        events_raw.extend(optional("adeps", lambda: src_ods.fetch_points_verts(log=log), default=[]))
        updated["adeps"] = today
    if "dt" not in skip and "dt" in cfg["sources"]:
        t = time.time()
        log("DATAtourisme")
        places_dt, updated["dt"] = optional("dt", lambda: src_dt.fetch_places(args.work, log=log), default=({}, None))
        raw.extend(places_dt.values())
        evs, _ = optional("dt-fma", lambda: src_dt.fetch_events(args.work, horizon_days=cfg.get("events_horizon_days", 120),
                                                               log=log), default=([], None))
        events_raw.extend(evs)
        step("datatourisme", t)
    if "lft" not in skip and "lft" in cfg["sources"]:
        log("Luxembourg for Tourism")
        places_lft, updated["lft"] = optional("lft", lambda: src_lft.fetch(args.work, log=log), default=({}, None))
        raw.extend(places_lft.values())
    if "rce" not in skip and "rce" in cfg["sources"]:
        log("RCE – Musea in Nederland")
        places_rce, updated["rce"] = optional("rce", lambda: src_rce.fetch(log=log), default=({}, None))
        raw.extend(places_rce.values())

    # Fiches hors de la bbox écartées ; l'attribution fine à un seul pays se fait après la fusion (borders.py), pour
    # que les doublons de part et d'autre d'une frontière soient d'abord fusionnés.
    boxes = boxes_of(cfg)
    raw = [r for r in raw if in_boxes(r["lat"], r["lon"], boxes)]
    raw_by_source = collections.Counter(r["src"] for r in raw)
    log("Déduplication de %d fiches brutes %s" % (len(raw), dict(raw_by_source)))
    t = time.time()
    groups, merges = dedup.group(raw)
    step("dedup", t)
    t = time.time()
    places = []
    outside = 0
    for g in groups:
        rec = dedup.merge_group([raw[i] for i in g], cfg["country"])
        if not rec:
            continue
        if borders.country_at(rec["lat"], rec["lon"]) != cfg["country"]:
            outside += 1  # publiée par le pays voisin
            continue
        places.append(publish.finalize_place(rec))
    log("  %d fiches attribuées à un pays voisin" % outside)
    # Identifiants uniques (garde-fou) : un doublon d'id trahirait une fusion manquée sur le même objet Wikidata.
    seen = {}
    uniq = []
    for p in places:
        if p["id"] in seen:
            continue
        seen[p["id"]] = 1
        uniq.append(p)
    places = uniq
    events = []
    for e in events_raw:
        if borders.country_at(e["lat"], e["lon"]) != cfg["country"]:
            continue
        ev = {k: v for k, v in e.items() if k not in ("src", "sid")}
        ev["id"] = "%s:%s:%s" % (cfg["country"].lower(), e["src"], e["sid"])
        ev["s"] = [e["src"]]
        events.append(ev)
    step("merge_assign", t)

    by_source = collections.Counter(s for p in places for s in p["s"])
    by_source.update(e["s"][0] for e in events)
    stats = {
        "places": len(places),
        "events": len(events),
        "raw_by_source": dict(raw_by_source),
        "records_by_source": dict(by_source),
        "places_by_category": dict(collections.Counter(p["c"][0] for p in places).most_common()),
        "places_by_tier": dict(collections.Counter(p["t"] for p in places)),
        "events_by_category": dict(collections.Counter(e["c"][0] for e in events)),
        "merges": {"wikidata": sum(1 for m in merges if m[2] == "wikidata"),
                   "near": sum(1 for m in merges if m[2] == "near")},
    }
    stats["timings_s"] = timings
    manifest = publish.publish(cfg, places, events, args.out, stats, updated, extras)
    if args.audit:
        audit = []
        for i, j, kind, d, s in merges:
            a, b = raw[i], raw[j]
            audit.append({"kind": kind, "dist_m": round(d, 1) if d is not None else None,
                          "sim": round(s, 3) if s is not None else None,
                          "a": {"src": a["src"], "sid": a["sid"], "n": a["n"], "c": a["c"]},
                          "b": {"src": b["src"], "sid": b["sid"], "n": b["n"], "c": b["c"]}})
        with open(args.audit, "w", encoding="utf-8") as f:
            json.dump(audit, f, ensure_ascii=False, indent=1)
    log(json.dumps(stats, ensure_ascii=False, indent=1))
    log("Zones : %d, durée %.0f s" % (len(manifest["zones"]), time.time() - t0))
    min_places = args.min_places if args.min_places is not None else cfg.get("min_places", 0)
    if len(places) < min_places:
        raise SystemExit("Trop peu de fiches (%d < %d) : publication refusée" % (len(places), min_places))


if __name__ == "__main__":
    main()
