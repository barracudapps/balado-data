"""Source Luxembourg for Tourism (LFT) : « Base de données nationale des attractions touristiques » sur
data.public.lu, licence CC BY 4.0 (lue dans les métadonnées du jeu), GeoPackage mis à jour chaque mois, sans clé.

- On garde les lieux de visite et de loisirs (art et culture, nature, sport, aires de jeux). Les itinéraires de
  randonnée et de vélo (lignes), les hébergements, restaurants, parkings et arrêts de bus sont ignorés.
- Ni téléphone ni e-mail ne sont copiés. Les photos (liens « media ») ne sont pas utilisées : leurs droits ne sont
  pas précisés.
"""
import os
import sqlite3
import subprocess

from .common import CURL_SAFE, USER_AGENT, clean_text, http_json, r5

DATASET_API = "https://data.public.lu/api/1/datasets/67d056bf170ef1d77ac71f90/"

# Sous-catégorie LFT -> catégorie Balado (None = ignorée).
SUB_MAP = {
    "museums": "museum", "Art galleries": "gallery", "churches": "religious", "cinemas": "cinema",
    "theaters&concerthalls": "theatre", "castlesandfortifications": "castle", "street_art": "artwork",
    "monuments&squares": "heritage", "architecture_public_spaces": "heritage", "culturalheritage": "heritage",
    "barbecue/picnic": "picnic", "bathing_place": "swim_outdoor", "educationalfarms": "farm", "geotop": "nature",
    "lakesandrivers": "nature", "naturalparks": "nature", "naturalsites": "nature", "parks&gardens": "park",
    "viewpoints": "viewpoint", "adventureandclimbing": "climbing", "swimmingpool": "swimming",
    "amusementhall": "playground",
}
# « various1 » mélange golf, minigolf, cinéma, ferme… : catégorie déduite du nom.
NAME_HINTS = [("minigolf", "minigolf"), ("ferme", "farm"), ("ciné", "cinema"), ("escalade", "climbing"),
              ("lac ", "nature"), ("piscine", "swimming"), ("bowling", "bowling"), ("musée", "museum")]
LANGS = ("fr", "de", "en", "nl")


def _download(dest):
    d = http_json(DATASET_API)
    res = [r for r in d.get("resources", []) if (r.get("format") or "").lower() == "gpkg"]
    if not res:
        raise RuntimeError("GeoPackage LFT introuvable")
    if not (os.path.exists(dest) and os.path.getsize(dest) > 1000):
        subprocess.check_call(["curl", "-sSfL", "-A", USER_AGENT] + CURL_SAFE + ["-o", dest, res[0]["url"]])
    return dest, (res[0].get("last_modified") or "")[:10]


def _cat(sub, title):
    sub = (sub or "").strip()
    if sub in SUB_MAP:
        return SUB_MAP[sub]
    if sub == "various1":
        low = (title or "").lower()
        for k, c in NAME_HINTS:
            if k in low:
                return c
    return None


def fetch(work, log=print):
    path, updated = _download(os.path.join(work, "lft.gpkg"))
    con = sqlite3.connect(path)
    out = {}
    tables = [t for (t,) in con.execute("select table_name from gpkg_contents")]
    for t in tables:
        cols = [r[1] for r in con.execute('pragma table_info("%s")' % t)]
        if "latitude" not in cols:
            continue
        for row in con.execute('select * from "%s"' % t):
            r = dict(zip(cols, row))
            names = {l: clean_text(r.get("title_" + l), 150) for l in LANGS}
            names = {l: v for l, v in names.items() if v}
            if not names:
                continue
            cat = _cat(r.get("sub_categoryplkey"), names.get("fr") or next(iter(names.values())))
            if not cat:
                continue
            try:
                lat, lon = float(r["latitude"]), float(r["longitude"])
            except (TypeError, ValueError):
                continue
            sid = str(r.get("id"))
            rec = {"src": "lft", "sid": sid, "n": names, "c": [cat], "lat": r5(lat), "lon": r5(lon)}
            desc = {}
            for l in LANGS:
                v = clean_text(r.get("shortdescription_" + l), 300)
                if v:
                    desc[l] = v
            if desc:
                rec["d"] = desc
            web = r.get("address_homepage_fr") or r.get("address_homepage_en") or r.get("address_homepage_de")
            if web and str(web).startswith("http"):
                rec["web"] = str(web)[:300]
            if r.get("address_city"):
                rec["city"] = clean_text(r["address_city"], 80)
            out[sid] = rec
    con.close()
    os.remove(path)
    log("  lft : %d lieux (export du %s)" % (len(out), updated))
    return out, updated
