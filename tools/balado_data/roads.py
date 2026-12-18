"""Graphe routier allégé (ODbL, dérivé d'OSM) pour « Sur la route » : calcul d'itinéraire sur l'appareil, sans service.

Aucun service de calcul d'itinéraire public ne convient à une app avec pubs (voir docs/DATA_SOURCES.md § 12). On publie
donc, par pays, le squelette du réseau principal (autoroutes, voies rapides, routes principales et secondaires) tiré de
l'extrait Geofabrik déjà téléchargé par le pipeline :

1. osmium tags-filter (classes retenues, plus les aires `highway=services|rest_area`), puis add-locations-to-ways en OPL ;
2. découpage des chemins aux carrefours, fusion des tronçons de degré 2, sens unique gardé ;
3. plus grande composante (et celles de plus de `MIN_COMPONENT_KM`), géométrie simplifiée (Douglas-Peucker) ;
4. sortie compacte `roads.json.gz` : nœuds au 1e-5 degré, codés en écarts ; arêtes `[a, b, secondes, mètres, sens, géométrie]`.

Les nœuds de deux pays voisins se recollent dans l'app par leurs coordonnées exactes (mêmes nœuds OSM aux frontières,
les extraits Geofabrik débordant un peu).

Python 3.9, aucune dépendance hors osmium-tool.
"""
import gzip
import json
import math
import os
import subprocess

CLASSES = {
    # classe OSM : (vitesse moyenne km/h, rang)
    "motorway": (105, 0), "motorway_link": (50, 0),
    "trunk": (80, 1), "trunk_link": (45, 1),
    "primary": (60, 2), "primary_link": (40, 2),
    "secondary": (50, 3), "secondary_link": (35, 3),
}
DEFAULT_CLASSES = ("motorway", "motorway_link", "trunk", "trunk_link", "primary", "primary_link")
Q = 100000  # 1e-5 degré
SIMPLIFY_M = 80
MIN_COMPONENT_KM = 30


def _hav(a, b):
    """Distance en mètres entre (lat, lon)."""
    r = 6371008.8
    la1, la2 = math.radians(a[0]), math.radians(b[0])
    dla, dlo = la2 - la1, math.radians(b[1] - a[1])
    h = math.sin(dla / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin(dlo / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(h)))


def _dp(points, tol_m):
    """Douglas-Peucker en repère local (mètres)."""
    if len(points) < 3:
        return points
    k = math.cos(math.radians(points[0][0])) * 111320.0
    xy = [(p[1] * k, p[0] * 110540.0) for p in points]
    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        i, j = stack.pop()
        ax, ay = xy[i]
        bx, by = xy[j]
        dx, dy = bx - ax, by - ay
        L = math.hypot(dx, dy) or 1e-9
        best, bi = -1.0, -1
        for m in range(i + 1, j):
            px, py = xy[m]
            d = abs(dy * (px - ax) - dx * (py - ay)) / L
            if d > best:
                best, bi = d, m
        if best > tol_m:
            keep[bi] = True
            stack.append((i, bi))
            stack.append((bi, j))
    return [p for p, k2 in zip(points, keep) if k2]


def _speed(cls, tags):
    v = CLASSES[cls][0]
    ms = tags.get("maxspeed", "")
    if ms.isdigit():
        v = min(v, int(ms) * 0.9)
    return max(15.0, v)


def _parse_tags(s):
    out = {}
    if not s:
        return out
    for kv in s.split(","):
        if "=" in kv:
            k, v = kv.split("=", 1)
            out[k] = v.replace("%20%", " ").replace("%2c%", ",").replace("%3d%", "=")
    return out


def read_opl(path):
    """Chemins et nœuds d'un fichier OPL avec positions : ([(tags, [(id, lat, lon)])], {id: (tags, lat, lon)})."""
    ways, nodes = [], {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            parts = line.rstrip("\n").split(" ")
            if not parts or not parts[0]:
                continue
            kind = parts[0][0]
            fields = {p[0]: p[1:] for p in parts[1:] if p}
            tags = _parse_tags(fields.get("T", ""))
            if kind == "n":
                if "x" in fields and fields["x"]:
                    nodes[int(parts[0][1:])] = (tags, float(fields["y"]), float(fields["x"]))
            elif kind == "w":
                refs = []
                for r in fields.get("N", "").split(","):
                    if not r:
                        continue
                    nid, _, rest = r[1:].partition("x")
                    if not rest:
                        continue
                    x, _, y = rest.partition("y")
                    if not x or not y:  # nœud absent de l'extrait (--ignore-missing-nodes)
                        continue
                    refs.append((int(nid), float(y), float(x)))
                ways.append((tags, refs))
    return ways, nodes


def build_graph(ways, simplify_m=SIMPLIFY_M, min_component_km=MIN_COMPONENT_KM, classes=DEFAULT_CLASSES):
    """Graphe compact à partir des chemins OSM : (nœuds [(lat, lon)], arêtes [(a, b, sec, m, oneway, geom)])."""
    roads = []
    for tags, refs in ways:
        cls = tags.get("highway")
        if cls not in classes or len(refs) < 2:
            continue
        if tags.get("access") in ("no", "private") or tags.get("area") == "yes":
            continue
        ow = tags.get("oneway", "")
        oneway = 1 if ow in ("yes", "1", "true") or (cls in ("motorway", "motorway_link") and ow != "no") else (-1 if ow == "-1" else 0)
        if tags.get("junction") == "roundabout" and ow != "no":
            oneway = 1
        if oneway == -1:
            refs = list(reversed(refs))
            oneway = 1
        roads.append((cls, _speed(cls, tags), oneway, refs))
    use = {}
    for _, _, _, refs in roads:
        for i, (nid, _, _) in enumerate(refs):
            use[nid] = use.get(nid, 0) + (2 if i in (0, len(refs) - 1) else 1)
    # tronçons entre carrefours
    segs = []
    for cls, kmh, oneway, refs in roads:
        cur = [refs[0]]
        for r in refs[1:]:
            cur.append(r)
            if use[r[0]] >= 2:
                segs.append([cur[0][0], cur[-1][0], [(p[1], p[2]) for p in cur], kmh, oneway])
                cur = [r]
    # fusion des nœuds de degré 2 (même sens unique, continuité de direction)
    inc = {}
    for i, s in enumerate(segs):
        inc.setdefault(s[0], []).append(i)
        inc.setdefault(s[1], []).append(i)
    alive = [True] * len(segs)
    # liste lue à jour à chaque nœud : une fusion précédente a pu y remplacer un tronçon (sinon un carrefour à 3
    # branches passerait pour un nœud de degré 2 et une branche serait perdue)
    for nid in list(inc.keys()):
        lst = [i for i in inc[nid] if alive[i]]
        if len(lst) != 2 or lst[0] == lst[1]:
            continue
        a, b = segs[lst[0]], segs[lst[1]]
        if a[4] != b[4]:
            continue
        # orienter a → nid → b
        if a[1] != nid:
            if a[4]:
                continue
            a = [a[1], a[0], list(reversed(a[2])), a[3], a[4]]
        if b[0] != nid:
            if b[4]:
                continue
            b = [b[1], b[0], list(reversed(b[2])), b[3], b[4]]
        if a[0] == b[1]:
            continue  # boucle
        la = sum(_hav(a[2][k], a[2][k + 1]) for k in range(len(a[2]) - 1))
        lb = sum(_hav(b[2][k], b[2][k + 1]) for k in range(len(b[2]) - 1))
        kmh = (la + lb) / max(1e-6, la / a[3] + lb / b[3])
        merged = [a[0], b[1], a[2] + b[2][1:], kmh, a[4]]
        alive[lst[1]] = False
        segs[lst[0]] = merged
        for end in (b[1],):
            inc[end] = [lst[0] if i == lst[1] else i for i in inc.get(end, [])]
        inc[nid] = []
    segs = [s for s, ok in zip(segs, alive) if ok and s[0] != s[1]]
    # composantes (non orientées)
    parent = {}

    def find(x):
        while parent.get(x, x) != x:
            parent[x] = parent.get(parent[x], parent[x])
            x = parent[x]
        return x

    for s in segs:
        ra, rb = find(s[0]), find(s[1])
        if ra != rb:
            parent[ra] = rb
    comp_km = {}
    for s in segs:
        r = find(s[0])
        comp_km[r] = comp_km.get(r, 0) + sum(_hav(s[2][k], s[2][k + 1]) for k in range(len(s[2]) - 1)) / 1000
    biggest = max(comp_km.values()) if comp_km else 0
    keep_root = {r for r, km in comp_km.items() if km >= min_component_km or km == biggest}
    segs = [s for s in segs if find(s[0]) in keep_root]
    # sortie
    ids = {}
    nodes = []
    edges = []
    for s in segs:
        for end, pt in ((s[0], s[2][0]), (s[1], s[2][-1])):
            if end not in ids:
                ids[end] = len(nodes)
                nodes.append((round(pt[0] * Q) / Q, round(pt[1] * Q) / Q))
        m = sum(_hav(s[2][k], s[2][k + 1]) for k in range(len(s[2]) - 1))
        geom = _dp(s[2], simplify_m)[1:-1]
        edges.append((ids[s[0]], ids[s[1]], int(round(m / (s[3] / 3.6))), int(round(m)), s[4], geom))
    return nodes, edges


def rest_areas(ways, nodes):
    """Aires d'autoroute (`highway=services|rest_area`) : [(lat, lon, kind, name)]."""
    out = []
    for tags, refs in ways:
        h = tags.get("highway")
        if h in ("services", "rest_area") and refs:
            lat = sum(r[1] for r in refs) / len(refs)
            lon = sum(r[2] for r in refs) / len(refs)
            out.append((round(lat, 5), round(lon, 5), h, tags.get("name", "")))
    for tags, lat, lon in nodes.values():
        h = tags.get("highway")
        if h in ("services", "rest_area"):
            out.append((round(lat, 5), round(lon, 5), h, tags.get("name", "")))
    # dédoublonnage grossier (≈ 300 m)
    seen, uniq = set(), []
    for a in out:
        k = (round(a[0] * 300), round(a[1] * 200), a[2])
        if k in seen:
            continue
        seen.add(k)
        uniq.append(a)
    return uniq


def _zkey(a, b):
    """Ordre de Morton (z-order) d'un point quantifié : des nœuds voisins ont des numéros proches."""
    x, y = (b + 18000000) >> 6, (a + 9000000) >> 6
    r = 0
    for k in range(24):
        r |= ((x >> k) & 1) << (2 * k) | ((y >> k) & 1) << (2 * k + 1)
    return r


def encode(cc, nodes, edges, areas, generated):
    """JSON compact (format v1, lu par app/js/core/roadgraph.js) :

    - `nodes` : [dlat, dlon, …] écarts d'entiers au 1e-5 degré, nœuds rangés en z-order ;
    - `edges` : [da, db, s, …] triplets ; `da` écart avec le `a` précédent (arêtes triées), `db = b - a`, `s` secondes
      de parcours, négatives pour un sens unique a → b ;
    - `geom` : [[di, dlat, dlon, …], …] points intermédiaires d'une arête (`di` écart d'indice d'arête), en écarts depuis
      le nœud `a` ;
    - `areas` : aires d'autoroute [lat, lon, 1 = services | 0 = repos, nom].
    """
    q = [(int(round(lat * Q)), int(round(lon * Q))) for lat, lon in nodes]
    order = sorted(range(len(q)), key=lambda i: (_zkey(*q[i]), q[i]))
    new_id = {old: k for k, old in enumerate(order)}
    flat = []
    pa = pb = 0
    for old in order:
        flat += [q[old][0] - pa, q[old][1] - pb]
        pa, pb = q[old]
    rows = sorted((new_id[a], new_id[b], max(1, sec), ow, geom, a) for a, b, sec, m, ow, geom in edges)
    enc, geoms = [], []
    prev_a = prev_i = 0
    for i, (a, b, sec, ow, geom, old_a) in enumerate(rows):
        enc += [a - prev_a, b - a, -sec if ow else sec]
        prev_a = a
        if geom:
            g = [i - prev_i]
            prev_i = i
            x0, y0 = q[old_a]
            for lat, lon in geom:
                x, y = int(round(lat * Q)), int(round(lon * Q))
                g += [x - x0, y - y0]
                x0, y0 = x, y
            geoms.append(g)
    return {
        "v": 1, "country": cc, "generated": generated, "q": Q,
        "licence": "ODbL-1.0", "attribution": "© OpenStreetMap contributors",
        "nodes": flat, "edges": enc, "geom": geoms,
        "areas": sorted([a[0], a[1], 1 if a[2] == "services" else 0, a[3]] for a in areas),
    }


def extract(pbf, work_dir, classes=DEFAULT_CLASSES):
    """osmium : classes retenues et aires, positions des nœuds ajoutées, OPL. Renvoie le chemin OPL."""
    os.makedirs(work_dir, exist_ok=True)
    filt = os.path.join(work_dir, "roads.osm.pbf")
    opl = os.path.join(work_dir, "roads.opl")
    subprocess.check_call(["osmium", "tags-filter", "--overwrite", "-o", filt, pbf,
                           "w/highway=" + ",".join(classes), "nw/highway=services,rest_area"])
    # --ignore-missing-nodes : les extraits du miroir OpenStreetMap France (secours) ne sont pas complets aux
    # frontières (chemins coupés) ; sans cette option, osmium échoue (Espagne et Royaume-Uni, run du 2026-12-18)
    subprocess.check_call(["osmium", "add-locations-to-ways", "--ignore-missing-nodes", "--overwrite", "-f", "opl",
                           "-o", opl, filt])
    os.remove(filt)
    return opl


def build(cc, pbf, out_dir, work_dir, generated, classes=DEFAULT_CLASSES):
    """Écrit `<out_dir>/roads.json.gz` ; renvoie {bytes, nodes, edges, areas}."""
    opl = extract(pbf, work_dir, classes)
    ways, nodes_opl = read_opl(opl)
    os.remove(opl)
    nodes, edges = build_graph(ways, classes=classes)
    areas = rest_areas(ways, nodes_opl)
    data = encode(cc, nodes, edges, areas, generated)
    raw = json.dumps(data, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "roads.json.gz")
    with open(path, "wb") as f:
        with gzip.GzipFile(fileobj=f, mode="wb", compresslevel=9, mtime=0) as gz:
            gz.write(raw)
    return {"bytes": os.path.getsize(path), "nodes": len(nodes), "edges": len(edges), "areas": len(areas)}


if __name__ == "__main__":
    import argparse
    import datetime
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--country", required=True)
    ap.add_argument("--pbf", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--secondary", action="store_true", help="ajoute les routes secondaires")
    a = ap.parse_args()
    cl = DEFAULT_CLASSES + (("secondary", "secondary_link") if a.secondary else ())
    print(json.dumps(build(a.country, a.pbf, a.out, a.work, datetime.date.today().isoformat(), cl)))
