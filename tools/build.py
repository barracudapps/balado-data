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
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from balado_data import dedup, publish, src_ods, src_osm, src_tvl, src_wikidata  # noqa: E402
from balado_data.sources import SOURCES  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def log(msg):
    print(msg, flush=True)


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
    ap.add_argument("--min-places", type=int, default=0, help="échoue si moins de fiches (garde-fou CI)")
    args = ap.parse_args(argv)
    cfg = load_config(args.country)
    skip = set(s for s in args.skip.split(",") if s)
    for s in cfg["sources"]:
        if s not in SOURCES:
            raise SystemExit("source %s absente du registre sources.py" % s)
    os.makedirs(args.work, exist_ok=True)
    t0 = time.time()
    raw = []
    if "osm" not in skip:
        log("OSM : extrait %s" % cfg["osm_extract"])
        pbf = args.pbf or src_osm.download_extract(cfg["osm_extract"], os.path.join(args.work, "country.osm.pbf"))
        osm = src_osm.extract(pbf, os.path.join(args.work, "osm"))
        log("  osm : %d objets retenus" % len(osm))
        raw.extend(osm)
    if "wd" not in skip:
        log("Wikidata")
        wd = src_wikidata.fetch(cfg["wikidata"], cfg["bbox"], log=log)
        raw.extend(wd.values())
        linked = src_wikidata.fetch_linked([r for r in raw if r["src"] == "osm"], wd, log=log)
        log("  wikidata liés depuis OSM : %d" % len(linked))
        raw.extend(linked.values())
    if "tvl" not in skip and "tvl" in cfg["sources"]:
        log("Toerisme Vlaanderen")
        raw.extend(src_tvl.fetch(log=log).values())
    if "vbx" not in skip and "vbx" in cfg["sources"]:
        log("visit.brussels")
        raw.extend(src_ods.fetch_visitbrussels(log=log).values())
    events_raw = []
    if "adeps" not in skip and "adeps" in cfg["sources"]:
        log("Points Verts ADEPS")
        events_raw.extend(src_ods.fetch_points_verts(log=log))

    # Fiches hors du pays (bbox) écartées : la bbox déborde, le filtre fin est fait par la source.
    bbox = cfg["bbox"]
    raw = [r for r in raw if bbox[0] <= r["lat"] <= bbox[2] and bbox[1] <= r["lon"] <= bbox[3]]
    raw_by_source = collections.Counter(r["src"] for r in raw)
    log("Déduplication de %d fiches brutes %s" % (len(raw), dict(raw_by_source)))
    groups, merges = dedup.group(raw)
    places = []
    for g in groups:
        rec = dedup.merge_group([raw[i] for i in g], cfg["country"])
        if rec:
            places.append(publish.finalize_place(rec))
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
        ev = {k: v for k, v in e.items() if k not in ("src", "sid")}
        ev["id"] = "%s:%s:%s" % (cfg["country"].lower(), e["src"], e["sid"])
        ev["s"] = [e["src"]]
        events.append(ev)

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
    manifest = publish.publish(cfg, places, events, args.out, stats)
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
    if len(places) < args.min_places:
        raise SystemExit("Trop peu de fiches (%d < %d) : publication refusée" % (len(places), args.min_places))


if __name__ == "__main__":
    main()
