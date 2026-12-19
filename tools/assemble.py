#!/usr/bin/env python3
"""Assemble le site publié à partir des sorties des jobs par pays (matrice GitHub Actions).

- Chaque job produit `<artefacts>/site-<CC>/v1/<CC>/…`.
- Un pays dont le job a échoué garde sa version en ligne : ses fichiers sont recopiés depuis le site publié, avec
  vérification des empreintes sha256 du manifeste (jamais de version partielle).
- Écrit v1/countries.json (tous les pays) et v1/categories.json, puis vérifie la taille totale du site
  (GitHub Pages : 1 Go au plus ; on refuse au-delà de --max-mb).

Usage :
  python3 tools/assemble.py --artifacts artifacts --out site --remote https://barracudapps.github.io/balado-data/
"""
import argparse
import hashlib
import json
import os
import shutil
import sys
import urllib.error

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from balado_data.common import http_get, write_json  # noqa: E402
from balado_data.publish import FORMAT_VERSION, countries_document  # noqa: E402
from balado_data.taxonomy import categories_document  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ORDER = ["BE", "FR", "LU", "DE", "NL", "CH", "AT", "IT", "ES", "PT", "GB", "DK", "IE"]


def log(msg):
    print(msg, flush=True)


def _get(url):
    # reprises sur 429/5xx et coupures réseau (common.http_get) ; sans cache disque
    return http_get(url, timeout=120, retries=5)


def mirror_remote(remote, cc, dest):
    """Recopie la version en ligne d'un pays (manifeste, sources, zones) en vérifiant chaque empreinte."""
    base = "%sv%d/%s/" % (remote, FORMAT_VERSION, cc)
    man_raw = _get(base + "manifest.json")
    man = json.loads(man_raw.decode("utf-8"))
    os.makedirs(dest, exist_ok=True)
    for z in man.get("zones", []):
        for kind, key in (("places", "p_sha256"), ("events", "e_sha256")):
            if not z.get(key):
                continue
            data = _get("%s%s/%s.json.gz" % (base, kind, z["id"]))
            if hashlib.sha256(data).hexdigest() != z[key]:
                raise SystemExit("empreinte fausse pour %s %s %s" % (cc, kind, z["id"]))
            os.makedirs(os.path.join(dest, kind), exist_ok=True)
            with open(os.path.join(dest, kind, z["id"] + ".json.gz"), "wb") as f:
                f.write(data)
    for name, x in sorted((man.get("extras") or {}).items()):
        data = _get(base + x["path"])
        if hashlib.sha256(data).hexdigest() != x["sha256"]:
            raise SystemExit("empreinte fausse pour %s %s" % (cc, name))
        with open(os.path.join(dest, x["path"]), "wb") as f:
            f.write(data)
    with open(os.path.join(dest, "sources.json"), "wb") as f:
        f.write(_get(base + "sources.json"))
    with open(os.path.join(dest, "manifest.json"), "wb") as f:
        f.write(man_raw)
    return man


def dir_size(path):
    total = 0
    for root, _, files in os.walk(path):
        for fn in files:
            total += os.path.getsize(os.path.join(root, fn))
    return total


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--artifacts", required=True, help="dossier contenant site-<CC>/ (sorties des jobs)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--remote", default="https://barracudapps.github.io/balado-data/")
    ap.add_argument("--countries", default=",".join(ORDER))
    ap.add_argument("--max-mb", type=int, default=900, help="garde-fou sous la limite de 1 Go de Pages")
    args = ap.parse_args(argv)
    ccs = [c for c in args.countries.split(",") if c]
    base = os.path.join(args.out, "v%d" % FORMAT_VERSION)
    os.makedirs(base, exist_ok=True)
    cfgs, manifests, report = [], {}, {}
    for cc in ccs:
        with open(os.path.join(HERE, "config", cc + ".json"), encoding="utf-8") as f:
            cfg = json.load(f)
        src = os.path.join(args.artifacts, "site-" + cc, "v%d" % FORMAT_VERSION, cc)
        dest = os.path.join(base, cc)
        if os.path.exists(dest):
            shutil.rmtree(dest)
        if os.path.exists(os.path.join(src, "manifest.json")):
            shutil.copytree(src, dest)
            with open(os.path.join(dest, "manifest.json"), encoding="utf-8") as f:
                manifests[cc] = json.load(f)
            report[cc] = "nouveau"
        else:
            try:
                manifests[cc] = mirror_remote(args.remote, cc, dest)
                report[cc] = "version en ligne conservée (%s)" % manifests[cc].get("version")
            except urllib.error.HTTPError as e:
                if e.code != 404:
                    raise SystemExit("%s : copie de la version en ligne impossible (%s) : publication annulée" % (cc, e))
                # pays jamais publié et job en échec : absent cette fois
                log("%s : ni sortie du job ni version en ligne, pays omis" % cc)
                if os.path.exists(dest):
                    shutil.rmtree(dest)
                report[cc] = "absent"
                continue
            except Exception as e:  # coupure réseau : ne jamais publier un site amputé d'un pays
                raise SystemExit("%s : copie de la version en ligne impossible (%s) : publication annulée" % (cc, e))
        cfgs.append(cfg)
    write_json(os.path.join(base, "countries.json"), countries_document(cfgs, manifests))
    write_json(os.path.join(base, "categories.json"), categories_document())
    shutil.copy(os.path.join(HERE, "site", "index.html"), os.path.join(args.out, "index.html"))
    open(os.path.join(args.out, ".nojekyll"), "w").close()
    size = dir_size(args.out)
    for cc in ccs:
        d = os.path.join(base, cc)
        log("%s : %s, %.1f Mo" % (cc, report.get(cc), dir_size(d) / 1e6 if os.path.exists(d) else 0))
    log("Site : %.1f Mo (limite GitHub Pages : 1 Go)" % (size / 1e6))
    if size > args.max_mb * 1e6:
        raise SystemExit("Site trop gros (%.0f Mo > %d Mo) : publication refusée" % (size / 1e6, args.max_mb))
    if not cfgs:
        raise SystemExit("Aucun pays à publier")


if __name__ == "__main__":
    main()
