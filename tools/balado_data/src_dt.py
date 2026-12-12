"""Source DATAtourisme (France) : base nationale des données touristiques en open data, pilotée par ADN Tourisme.

- Licence Ouverte / Open Licence 2.0 (Etalab), lue sur data.gouv.fr (licence « fr-lo » du jeu) et dans le texte de la
  licence : réutilisation libre « y compris à des fins commerciales », à condition de mentionner la source (au moins
  le nom du concédant) et la date de dernière mise à jour. Compatible CC BY et ODC-BY (article « Compatibilité »).
- Exports CSV quotidiens sur data.gouv.fr, sans compte ni clé. L'URL d'un fichier change chaque jour : on la relit
  dans l'API du jeu (5b598be088ee387c0c353714) par le titre de la ressource.
- Ni téléphone ni e-mail ne sont copiés (colonne Contacts : seules les adresses web sont gardées). Les photos ne
  sont pas utilisées (droits propres à chaque image, hors licence ouverte).
"""
import csv
import datetime
import io
import os
import subprocess

import re

from .common import CURL_SAFE, USER_AGENT, clean_text, http_json, norm_name, r5

DATASET_API = "https://www.data.gouv.fr/api/1/datasets/5b598be088ee387c0c353714/"
ONTO = "https://www.datatourisme.fr/ontology/core#"

# Classe DATAtourisme -> catégorie Balado, dans l'ordre de priorité (la classe la plus précise d'abord).
PLACE_MAP = [
    ("ZooAnimalPark", "zoo"), ("VivariumAquarium", "aquarium"), ("ThemePark", "theme_park"),
    ("TeachingFarm", "farm"), ("Museum", "museum"), ("InterpretationCentre", "museum"),
    ("ArtGalleryOrExhibitionGallery", "gallery"), ("Waterfall", "waterfall"), ("CaveSinkholeOrAven", "cave"),
    ("PointOfView", "viewpoint"), ("Summit", "viewpoint"), ("Peak", "viewpoint"), ("Col", "viewpoint"),
    ("Mountain", "viewpoint"), ("Cliff", "viewpoint"),
    ("Cathedral", "religious"), ("Basilica", "religious"), ("Abbey", "religious"), ("Monastery", "religious"),
    ("Convent", "religious"), ("Collegiate", "religious"), ("Cloister", "religious"), ("Chartreuse", "religious"),
    ("Church", "religious"), ("Chapel", "religious"), ("Temple", "religious"), ("Mosque", "religious"),
    ("Synagogue", "religious"), ("BuddhistTemple", "religious"), ("ReligiousSite", "religious"),
    ("FortifiedCastle", "castle"), ("Castle", "castle"), ("CastleAndPrestigeMansion", "castle"),
    ("Palace", "castle"), ("Citadel", "castle"), ("Fort", "castle"), ("Dungeon", "castle"),
    ("FortifiedSet", "castle"),
    ("MegalithDolmenMenhir", "ruins"), ("ArcheologicalSite", "ruins"), ("Ruins", "ruins"),
    ("Aqueduct", "ruins"), ("RomanPath", "ruins"),
    ("MilitaryCemetery", "memorial"), ("RemembranceSite", "memorial"),
    ("Mill", "mill"), ("Lighthouse", "tower"), ("Tower", "tower"),
    ("Opera", "theatre"), ("Theater", "theatre"), ("Cinema", "cinema"),
    ("Brewery", "brewery"), ("Distillery", "brewery"),
    ("CoveredMarket", "market"), ("Market", "market"),
    ("IceSkatingRink", "ice_rink"), ("Trampoline", "trampoline"), ("ClimbingWall", "climbing"),
    ("ViaFerrata", "climbing"), ("BowlingAlley", "bowling"), ("MiniGolf", "minigolf"),
    ("EquestrianCenter", "riding"), ("SwimmingPool", "swimming"), ("PlayArea", "playground"),
    ("Beach", "beach"), ("PicnicArea", "picnic"), ("ParkAndGarden", "park"),
    ("NaturalPark", "nature"), ("Glacier", "nature"), ("Gorge", "nature"), ("Canyon", "nature"),
    ("Volcano", "nature"), ("NaturalCuriosity", "nature"), ("Cirque", "nature"), ("Lake", "nature"),
    ("Forest", "nature"), ("Swamp", "nature"), ("Dune", "nature"), ("NaturalHeritage", "nature"),
    ("AdventurePark", "attraction"), ("TourismCableCar", "attraction"), ("TouristTrain", "attraction"),
    ("SightseeingBoat", "attraction"), ("Mine", "attraction"),
    ("RemarkableBuilding", "heritage"), ("RemarkableHouse", "heritage"), ("CityHeritage", "heritage"),
    ("TechnicalHeritage", "heritage"), ("Bridge", "heritage"), ("Fountain", "heritage"),
    ("WashHouse", "heritage"), ("Calvary", "heritage"), ("IndustrialSite", "heritage"),
]
# Lieux qui ne sont pas des activités (hébergement, restauration, commerces) : jamais retenus, même si une
# classe de PLACE_MAP est aussi présente (ex. « château » qui est un hôtel).
PLACE_EXCLUDE = {"Accommodation", "FoodEstablishment", "Store", "MedicalPlace"}

# Classe d'événement -> catégorie Balado (ordre de priorité). Les événements professionnels sont écartés.
EVENT_MAP = [
    ("ChildrensEvent", "ev_kids"), ("Concert", "ev_concert"), ("Rambling", "ev_walk"),
    ("SportsCompetition", "ev_sport"), ("Rally", "ev_sport"), ("SportsEvent", "ev_sport"),
    ("Exhibition", "ev_expo"), ("VisualArtsEvent", "ev_expo"),
    ("BricABrac", "ev_market"), ("GarageSale", "ev_market"), ("FairOrShow", "ev_market"),
    ("Market", "ev_market"), ("SaleEvent", "ev_market"),
    ("TheaterEvent", "ev_show"), ("Opera", "ev_show"), ("CircusPlace", "ev_show"), ("ShowEvent", "ev_show"),
    ("ScreeningEvent", "ev_show"), ("Cinema", "ev_show"),
    ("Carnival", "ev_festival"), ("Parade", "ev_festival"), ("TraditionalCelebration", "ev_festival"),
    ("Festival", "ev_festival"), ("LocalAnimation", "ev_festival"), ("SocialEvent", "ev_festival"),
    ("Visit", "ev_other"), ("CulturalEvent", "ev_other"), ("Game", "ev_other"),
]
EVENT_EXCLUDE = {"BusinessEvent", "Conference", "Congress", "Traineeship", "Practice", "IntroductionCourse"}

# Une « période » plus longue que ceci n'est pas un événement mais une offre permanente (sauf expositions).
MAX_SPAN_DAYS = 45
MAX_SPAN_EXPO = 200
MAX_OCCURRENCES = 3


def _resource_url(title):
    """URL du jour d'une ressource du jeu DATAtourisme sur data.gouv.fr (son URL change à chaque mise à jour)."""
    d = http_json(DATASET_API)
    for r in d.get("resources", []):
        if r.get("title") == title:
            return r["url"], (r.get("last_modified") or "")[:10]
    raise RuntimeError("ressource DATAtourisme introuvable : %s" % title)


def _download(title, dest):
    url, updated = _resource_url(title)
    if not (os.path.exists(dest) and os.path.getsize(dest) > 1000):
        subprocess.check_call(["curl", "-sSfL", "-A", USER_AGENT] + CURL_SAFE + ["-o", dest, url])
    return dest, updated


def _classes(row):
    return set(x.rsplit("#", 1)[1] for x in (row.get("Categories_de_POI") or "").split("|") if x.startswith(ONTO))


def _first(mapping, classes):
    for cls, cat in mapping:
        if cls in classes:
            return cat
    return None


_VILLAGE = re.compile(r"^(commune|village|ville|bourg|cité) d[eu']", re.I)


def is_village_entry(name, city):
    """Fiche qui décrit une commune entière (« Eclaron », « Commune de Saint-Privat ») : pas un lieu de visite."""
    n, c = norm_name(name), norm_name(city or "")
    # « Andelot » dans la commune « Andelot-Blancheville » : nom de village seul
    return bool(_VILLAGE.match(name.strip())) or bool(c and (n == c or (" " not in n and c.startswith(n + " "))))


def _name(s):
    """Nom lisible : les noms TOUT EN MAJUSCULES passent en casse de phrase (« MUSÉE DE … » -> « Musée de … »)."""
    s = clean_text(s, 150)
    if s and s.upper() == s and sum(c.isalpha() for c in s) > 3:
        s = s[0] + s[1:].lower()
    return s


def _web(contacts):
    for obj in (contacts or "").split("|"):
        for prop in obj.split("#"):
            for v in prop.split("<>"):
                v = v.strip()
                if v.startswith("http://") or v.startswith("https://"):
                    return v[:300]
    return None


def _city(cp):
    parts = (cp or "").split("#")
    return parts[1].strip() if len(parts) > 1 and parts[1].strip() else None


def _sid(uri):
    return (uri or "").rstrip("/").rsplit("/", 1)[-1]


def _rows(path):
    csv.field_size_limit(1 << 26)
    with io.open(path, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            yield row


def _coords(row):
    try:
        lat, lon = float(row["Latitude"]), float(row["Longitude"])
    except (TypeError, ValueError):
        return None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180) or (lat == 0 and lon == 0):
        return None
    return lat, lon


def fetch_places(work, log=print):
    """Lieux de visite et de loisirs (hors hébergement et restauration). Renvoie {sid: fiche brute}."""
    path, updated = _download("datatourisme-place.csv", os.path.join(work, "dt-place.csv"))
    out = {}
    seen = 0
    for row in _rows(path):
        seen += 1
        cls = _classes(row)
        if cls & PLACE_EXCLUDE:
            continue
        cat = _first(PLACE_MAP, cls)
        if not cat:
            continue
        pt = _coords(row)
        name = _name(row.get("Nom_du_POI"))
        if not pt or not name:
            continue
        if is_village_entry(name, _city(row.get("Code_postal_et_commune"))):
            continue
        if cat == "park" and any(w in name.lower() for w in ("jardin", "garden", "arboretum")):
            cat = "garden"
        sid = _sid(row.get("URI_ID_du_POI"))
        rec = {"src": "dt", "sid": sid, "n": {"fr": name}, "c": [cat], "lat": r5(pt[0]), "lon": r5(pt[1])}
        desc = clean_text(row.get("Description"), 300)
        if desc:
            rec["d"] = {"fr": desc}
        web = _web(row.get("Contacts_du_POI"))
        if web:
            rec["web"] = web
        city = _city(row.get("Code_postal_et_commune"))
        if city:
            rec["city"] = city
        out[sid] = rec
    os.remove(path)
    log("  datatourisme : %d lieux retenus sur %d (export du %s)" % (len(out), seen, updated))
    return out, updated


def _periods(s):
    out = []
    for p in (s or "").split("|"):
        if "<->" not in p:
            continue
        a, b = [x.strip()[:10] for x in p.split("<->", 1)]
        try:
            da = datetime.date.fromisoformat(a)
            db = datetime.date.fromisoformat(b or a)
        except ValueError:
            continue
        if db < da:
            da, db = db, da
        out.append((da, db))
    return sorted(set(out))


def fetch_events(work, today=None, horizon_days=120, log=print):
    """Fêtes et manifestations à venir (horizon glissant). Une fiche par occurrence (au plus 3 par événement)."""
    today = today or datetime.date.today()
    limit = today + datetime.timedelta(days=horizon_days)
    path, updated = _download("datatourisme-fma.csv", os.path.join(work, "dt-fma.csv"))
    out = []
    for row in _rows(path):
        cls = _classes(row)
        if cls & EVENT_EXCLUDE:
            continue
        cat = _first(EVENT_MAP, cls) or "ev_other"
        pt = _coords(row)
        name = _name(row.get("Nom_du_POI"))
        if not pt or not name:
            continue
        span_max = MAX_SPAN_EXPO if cat == "ev_expo" else MAX_SPAN_DAYS
        occ = [(a, b) for a, b in _periods(row.get("Periodes_regroupees"))
               if b >= today and a <= limit and (b - a).days <= span_max]
        if not occ:
            continue
        sid = _sid(row.get("URI_ID_du_POI"))
        web = _web(row.get("Contacts_du_POI"))
        desc = clean_text(row.get("Description"), 300)
        city = _city(row.get("Code_postal_et_commune"))
        venue = clean_text(row.get("Adresse_postale"), 120)
        for a, b in occ[:MAX_OCCURRENCES]:
            ev = {"src": "dt", "sid": "%s-%s" % (sid, a.isoformat()), "n": {"fr": name}, "c": [cat],
                  "lat": r5(pt[0]), "lon": r5(pt[1]),
                  # Dates seulement : la source ne donne pas d'heure (journée entière, champ « allday »).
                  "start": max(a, today).isoformat() + "T00:00", "end": b.isoformat() + "T23:59", "allday": True}
            if desc:
                ev["d"] = {"fr": desc}
            if web:
                ev["web"] = web
            if city:
                ev["city"] = city
            if venue:
                ev["venue"] = venue
            out.append(ev)
    os.remove(path)
    log("  datatourisme : %d occurrences d'événements (export du %s)" % (len(out), updated))
    return out, updated
