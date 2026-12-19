"""Outils communs du pipeline Balado : HTTP poli, géométrie, normalisation de noms.

Compatible Python 3.9 (Python système du Mac et des runners GitHub).
"""
import gzip
import http.client
import hashlib
import json
import math
import os
import re
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

# User-Agent identifiant le projet, avec une URL de contact GitHub (jamais d'adresse e-mail personnelle).
USER_AGENT = "BaladoDataBot/1.0 (+https://github.com/barracudapps/balado-data)"

# Téléchargements par curl : reprises, et abandon d'un transfert bloqué (moins de 10 ko/s pendant 2 min) plutôt
# qu'une attente jusqu'à la limite de 6 h du job.
CURL_SAFE = ["--retry", "5", "--retry-delay", "60", "--retry-connrefused", "--connect-timeout", "60",
             "--speed-limit", "10000", "--speed-time", "120"]

# Cache disque facultatif (développement local) : BALADO_HTTP_CACHE=/chemin
_CACHE_DIR = os.environ.get("BALADO_HTTP_CACHE")


def http_get(url, params=None, headers=None, timeout=180, retries=4, data=None):
    """GET (ou POST si data) avec User-Agent, reprise sur 429/5xx en respectant Retry-After."""
    if params:
        url = url + ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    hdrs = {"User-Agent": USER_AGENT, "Accept-Encoding": "gzip"}
    if headers:
        hdrs.update(headers)
    cache_path = None
    if _CACHE_DIR:
        key = hashlib.sha256((url + json.dumps(hdrs, sort_keys=True) + json.dumps(data, sort_keys=True))
                             .encode()).hexdigest()
        cache_path = os.path.join(_CACHE_DIR, key)
        if os.path.exists(cache_path):
            with open(cache_path, "rb") as f:
                return f.read()
    body = None
    if data is not None:
        body = urllib.parse.urlencode(data).encode()
        hdrs.setdefault("Content-Type", "application/x-www-form-urlencoded")
    delay = 5
    for attempt in range(retries + 1):
        req = urllib.request.Request(url, data=body, headers=hdrs)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
                if resp.headers.get("Content-Encoding") == "gzip":
                    raw = gzip.decompress(raw)
            break
        except urllib.error.HTTPError as e:
            # 403 = refus explicite : on ne contourne jamais un blocage.
            if e.code in (429, 500, 502, 503, 504) and attempt < retries:
                wait = e.headers.get("Retry-After")
                time.sleep(int(wait) if wait and wait.isdigit() else delay)
                delay *= 2
                continue
            raise
        except (urllib.error.URLError, OSError, http.client.HTTPException):
            # coupure réseau, délai dépassé (socket.timeout n'hérite pas de TimeoutError en Python 3.9)…
            if attempt < retries:
                time.sleep(delay)
                delay *= 2
                continue
            raise
    if cache_path:
        os.makedirs(_CACHE_DIR, exist_ok=True)
        with open(cache_path, "wb") as f:
            f.write(raw)
    return raw


def http_json(url, params=None, headers=None, **kw):
    h = {"Accept": "application/json"}
    if headers:
        h.update(headers)
    return json.loads(http_get(url, params=params, headers=h, **kw).decode("utf-8"))


EARTH_R = 6371008.8


def haversine_m(lat1, lon1, lat2, lon2):
    """Distance orthodromique en mètres."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_R * math.asin(math.sqrt(a))


# Mots vides retirés avant comparaison de noms (FR, NL, EN, DE, IT, ES, PT, DA).
_STOP = set(
    """le la les l de du des d et a au aux en sur sous un une
    de het een van der den en op te in t
    the of and at on
    der die das dem den des und am im zum zur von
    il lo gli i di del della dei delle degli e al ai alla nel nella da
    el los las y o del al
    os as do da dos das e no na
    og af til ved""".split()
)


def strip_accents(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def norm_name(s):
    """Nom normalisé : minuscules, sans accents ni ponctuation, mots vides retirés."""
    if not s:
        return ""
    s = strip_accents(s.lower())
    s = re.sub(r"[^a-z0-9]+", " ", s)
    toks = [t for t in s.split() if t not in _STOP]
    return " ".join(toks)


def name_tokens(s):
    return set(norm_name(s).split())


def name_similarity(a, b):
    """Similarité 0..1 entre deux noms : max(Jaccard de jetons, inclusion forte, ressemblance de caractères)."""
    na, nb = norm_name(a), norm_name(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    ta, tb = set(na.split()), set(nb.split())
    inter = len(ta & tb)
    jac = inter / float(len(ta | tb))
    # Inclusion : « Citadelle » contre « Citadelle de Namur » ; exige au moins un jeton de 4 lettres en commun.
    small = ta if len(ta) <= len(tb) else tb
    incl = 0.0
    if small and small <= (ta & tb) and any(len(t) >= 4 for t in small):
        incl = 0.85
    import difflib

    ratio = difflib.SequenceMatcher(None, na.replace(" ", ""), nb.replace(" ", "")).ratio()
    return max(jac, incl, ratio if ratio >= 0.88 else 0.0)


def write_json(path, obj, gz=False):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":"), sort_keys=False).encode("utf-8")
    if gz:
        # mtime=0 : sortie reproductible (même contenu = même empreinte).
        with open(path, "wb") as f:
            with gzip.GzipFile(fileobj=f, mode="wb", compresslevel=9, mtime=0) as g:
                g.write(raw)
    else:
        with open(path, "wb") as f:
            f.write(raw)
    return raw


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def boxes_of(cfg):
    """Emprises d'un pays : `bbox` (continent) plus `bbox_extra` (îles éloignées : Canaries, Madère, Açores, 1.6.0)."""
    return [cfg["bbox"]] + [list(b) for b in cfg.get("bbox_extra", [])]


def in_boxes(lat, lon, boxes):
    return any(b[0] <= lat <= b[2] and b[1] <= lon <= b[3] for b in boxes)


def union_box(boxes):
    return [min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)]


def r5(x):
    """Coordonnée arrondie à 5 décimales (~1 m)."""
    return round(float(x), 5)


def clean_text(s, limit=None):
    if not s:
        return None
    s = re.sub(r"<[^>]+>", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    if limit and len(s) > limit:
        cut = s[:limit].rsplit(" ", 1)[0]
        s = cut + "…"
    return s or None
