"""Attribution d'une fiche à un seul pays (frontières Natural Earth 1:10m simplifiées, tools/config/borders.json).

Les extraits Geofabrik et les requêtes Wikidata débordent un peu sur les voisins. Tous les jobs du pipeline utilisent
la même fonction et les mêmes polygones : chaque point appartient à un seul pays, sans doublon entre pays ni trou.
- point dans un polygone : ce pays (le premier dans l'ordre du fichier si deux polygones simplifiés se chevauchent) ;
- point dans aucun (côte, estuaire, imprécision du tracé) : pays du polygone le plus proche.
"""
import json
import math
import os

_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config", "borders.json")
_DATA = None


def _load():
    global _DATA
    if _DATA is None:
        with open(_PATH, encoding="utf-8") as f:
            raw = json.load(f)["countries"]
        data = []
        for cc, rings in raw.items():
            for r in rings:
                xs = [p[0] for p in r]
                ys = [p[1] for p in r]
                data.append((cc, r, (min(ys), min(xs), max(ys), max(xs))))
        _DATA = data
    return _DATA


def in_ring(x, y, ring):
    inside = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i]
        xj, yj = ring[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def _seg_dist2(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    dd = dx * dx + dy * dy
    t = 0.0 if dd == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / dd))
    qx, qy = ax + t * dx - px, ay + t * dy - py
    return qx * qx + qy * qy


def country_at(lat, lon, max_km=30.0):
    """Code ISO du pays d'un point, ou None s'il est à plus de `max_km` de tout pays connu (en mer)."""
    data = _load()
    for cc, ring, b in data:
        if b[0] <= lat <= b[2] and b[1] <= lon <= b[3] and in_ring(lon, lat, ring):
            return cc
    k = math.cos(math.radians(lat))
    best, best_cc = None, None
    margin = max_km / 111.0
    for cc, ring, b in data:
        if lat < b[0] - margin or lat > b[2] + margin or lon < b[1] - margin / k or lon > b[3] + margin / k:
            continue
        for i in range(len(ring) - 1):
            ax, ay = ring[i]
            bx, by = ring[i + 1]
            d = _seg_dist2(lon * k, lat, ax * k, ay, bx * k, by)
            if best is None or d < best:
                best, best_cc = d, cc
    if best is None or math.sqrt(best) * 111.0 > max_km:
        return None
    return best_cc
