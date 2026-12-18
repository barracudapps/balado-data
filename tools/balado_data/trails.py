"""Itinéraires ouverts d'OpenStreetMap (ODbL) pour les « itinéraires découverte » : `trails.json.gz` par pays.

Sources, toutes dans l'extrait Geofabrik déjà téléchargé :

- relations `route=hiking|foot` (promenades balisées, GR) et `route=bicycle|mtb` (boucles et itinéraires vélo, VTT)
  **nommées**, hors réseaux de points-nœuds, dans une plage de longueur utile pour une sortie ;
- réseau cyclable à **points-nœuds** (`network:type=node_network`, `rcn`, Belgique et Pays-Bas surtout) : nœuds
  (`rcn_ref`) et tronçons entre deux nœuds, pour composer des boucles « suivez les nœuds 12 → 45 → 7 ».

Géométries simplifiées (Douglas-Peucker), coordonnées au 1e-5 degré codées en écarts. Python 3.9, osmium-tool.
"""
import gzip
import json
import math
import os
import subprocess

from .roads import Q, _dp, _hav, _parse_tags

KINDS = {"hiking": "w", "foot": "w", "bicycle": "b", "mtb": "m"}
# longueurs retenues (km) par type : une promenade, une sortie à vélo, une sortie VTT
LENGTHS = {"w": (2, 45), "b": (8, 150), "m": (5, 90)}
SIMPLIFY_M = 35
NODE_SIMPLIFY_M = 60


def read_opl(path):
    """(nœuds {id: (tags, lat, lon)}, chemins {id: (tags, [(lat, lon)], [node ids])}, relations [(id, tags, [(type, id, role)])])."""
    nodes, ways, rels = {}, {}, []
    with open(path, encoding="utf-8") as f:
        for line in f:
            parts = line.rstrip("\n").split(" ")
            if not parts or not parts[0]:
                continue
            kind, oid = parts[0][0], int(parts[0][1:])
            fields = {p[0]: p[1:] for p in parts[1:] if p}
            tags = _parse_tags(fields.get("T", ""))
            if kind == "n":
                if fields.get("x"):
                    nodes[oid] = (tags, float(fields["y"]), float(fields["x"]))
            elif kind == "w":
                pts, ids = [], []
                for r in fields.get("N", "").split(","):
                    nid, _, rest = r[1:].partition("x")
                    if not rest:
                        continue
                    x, _, y = rest.partition("y")
                    if not x or not y:  # nœud absent de l'extrait (--ignore-missing-nodes)
                        continue
                    pts.append((float(y), float(x)))
                    ids.append(int(nid))
                ways[oid] = (tags, pts, ids)
            elif kind == "r":
                mem = []
                for m in fields.get("M", "").split(","):
                    if not m:
                        continue
                    ref, _, role = m.partition("@")
                    mem.append((ref[0], int(ref[1:]), role))
                rels.append((oid, tags, mem))
    return nodes, ways, rels


def chain(lines):
    """Assemble des lignes bout à bout quand leurs extrémités se touchent (dans un sens ou l'autre)."""
    out = []
    for ln in lines:
        if len(ln) < 2:
            continue
        if out:
            cur = out[-1]
            if cur[-1] == ln[0]:
                cur.extend(ln[1:])
                continue
            if cur[-1] == ln[-1]:
                cur.extend(list(reversed(ln))[1:])
                continue
            if len(out[-1]) and cur[0] == ln[0] and len(out) == 1:
                out[-1] = list(reversed(cur)) + ln[1:]
                continue
            if cur[0] == ln[-1] and len(out) == 1:
                out[-1] = ln + cur[1:]
                continue
        out.append(list(ln))
    return out


def length_km(parts):
    return sum(_hav(p[k], p[k + 1]) for p in parts for k in range(len(p) - 1)) / 1000.0


def _enc_line(pts, ref=(0, 0)):
    out = []
    pa, pb = ref
    for lat, lon in pts:
        a, b = int(round(lat * Q)), int(round(lon * Q))
        out += [a - pa, b - pb]
        pa, pb = a, b
    return out


def named_routes(ways, rels):
    """Itinéraires nommés : [(id, kind, name, ref, network, km, roundtrip, parts)]."""
    out = []
    for oid, tags, mem in rels:
        k = KINDS.get(tags.get("route"))
        if not k or tags.get("network:type") == "node_network":
            continue
        name = tags.get("name") or tags.get("name:fr") or tags.get("name:nl") or tags.get("name:de") or tags.get("name:en")
        if not name:
            continue
        if tags.get("state") in ("proposed", "disused") or tags.get("disused") == "yes":
            continue
        lines = [ways[m[1]][1] for m in mem if m[0] == "w" and m[1] in ways and m[2] not in ("alternative", "excursion", "approach", "connection")]
        parts = chain(lines)
        if not parts:
            continue
        km = length_km(parts)
        lo, hi = LENGTHS[k]
        if km < lo or km > hi:
            continue
        # une relation trop morcelée (données incomplètes dans l'extrait) est écartée
        if len(parts) > max(3, km / 4):
            continue
        rt = tags.get("roundtrip") == "yes" or (_hav(parts[0][0], parts[-1][-1]) < 300)
        out.append((oid, k, name[:80], tags.get("ref", "")[:16], tags.get("network", ""), round(km, 1), rt,
                    [_dp(p, SIMPLIFY_M) for p in parts]))
    out.sort(key=lambda r: r[0])
    return out


def node_network(nodes, ways, rels, key="rcn_ref", net="rcn"):
    """Réseau à points-nœuds : (nœuds [(lat, lon, ref)], tronçons [(i, j, m, géométrie)])."""
    idx, pts = {}, []
    for nid, (tags, lat, lon) in nodes.items():
        if tags.get(key) and tags.get("network:type", "node_network") == "node_network":
            idx[nid] = len(pts)
            pts.append((round(lat, 5), round(lon, 5), tags[key][:6]))
    edges = []
    seen = set()
    for oid, tags, mem in rels:
        if tags.get("network:type") != "node_network" or tags.get("network") != net:
            continue
        lines = [ways[m[1]] for m in mem if m[0] == "w" and m[1] in ways]
        if not lines:
            continue
        ends = [n for _, _, ids in lines for n in (ids[0], ids[-1]) if n in idx]
        inner = [n for _, _, ids in lines for n in ids if n in idx]
        cand = sorted(set(ends or inner), key=lambda n: (n not in ends, n))
        if len(set(inner)) < 2:
            continue
        a, b = sorted(set(inner))[:2] if len(set(ends)) < 2 else sorted(set(ends))[:2]
        key2 = (min(idx[a], idx[b]), max(idx[a], idx[b]))
        if key2 in seen or key2[0] == key2[1]:
            continue
        seen.add(key2)
        parts = chain([w[1] for w in lines])
        m = int(round(length_km(parts) * 1000))
        geom = _dp(max(parts, key=len), NODE_SIMPLIFY_M)
        # orienter la géométrie de a vers b
        pa = (nodes[a][1], nodes[a][2])
        if _hav(geom[0], pa) > _hav(geom[-1], pa):
            geom = list(reversed(geom))
        edges.append((idx[a], idx[b], m, geom[1:-1]))
        del cand
    # nœuds isolés retirés
    used = sorted({e[0] for e in edges} | {e[1] for e in edges})
    remap = {old: k for k, old in enumerate(used)}
    return [pts[i] for i in used], [(remap[a], remap[b], m, g) for a, b, m, g in edges]


def encode(cc, routes, net_nodes, net_edges, generated):
    rows = []
    for oid, k, name, ref, network, km, rt, parts in routes:
        start = (int(round(parts[0][0][0] * Q)), int(round(parts[0][0][1] * Q)))
        enc = [list(start)]
        prev = (0, 0)
        for p in parts:
            enc.append(_enc_line(p, prev))
            prev = (int(round(p[-1][0] * Q)), int(round(p[-1][1] * Q)))
        rows.append([oid, k, name, ref, network, km, 1 if rt else 0, enc[1:]])
    nn = []
    pa = pb = 0
    for lat, lon, ref in net_nodes:
        a, b = int(round(lat * Q)), int(round(lon * Q))
        nn += [a - pa, b - pb]
        pa, pb = a, b
    ne = []
    for a, b, m, g in net_edges:
        base = (int(round(net_nodes[a][0] * Q)), int(round(net_nodes[a][1] * Q)))
        ne.append([a, b, m] + ([_enc_line(g, base)] if g else []))
    return {
        "v": 1, "country": cc, "generated": generated, "q": Q,
        "licence": "ODbL-1.0", "attribution": "© OpenStreetMap contributors",
        "routes": rows,
        "rcn": {"nodes": nn, "refs": [r for _, _, r in net_nodes], "edges": ne},
    }


def extract(pbf, work_dir):
    os.makedirs(work_dir, exist_ok=True)
    filt = os.path.join(work_dir, "trails.osm.pbf")
    opl = os.path.join(work_dir, "trails.opl")
    subprocess.check_call(["osmium", "tags-filter", "--overwrite", "-o", filt, pbf,
                           "r/route=hiking,foot,bicycle,mtb", "n/rcn_ref"])
    # --ignore-missing-nodes : les extraits du miroir OpenStreetMap France (secours) ne sont pas complets aux
    # frontières (chemins coupés) ; sans cette option, osmium échoue (Espagne et Royaume-Uni, run du 2026-12-18)
    subprocess.check_call(["osmium", "add-locations-to-ways", "--ignore-missing-nodes", "--overwrite", "-f", "opl",
                           "-o", opl, filt])
    os.remove(filt)
    return opl


def build(cc, pbf, out_dir, work_dir, generated):
    opl = extract(pbf, work_dir)
    nodes, ways, rels = read_opl(opl)
    os.remove(opl)
    routes = named_routes(ways, rels)
    nn, ne = node_network(nodes, ways, rels)
    data = encode(cc, routes, nn, ne, generated)
    raw = json.dumps(data, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "trails.json.gz")
    with open(path, "wb") as f:
        with gzip.GzipFile(fileobj=f, mode="wb", compresslevel=9, mtime=0) as gz:
            gz.write(raw)
    kinds = {}
    for r in routes:
        kinds[r[1]] = kinds.get(r[1], 0) + 1
    return {"bytes": os.path.getsize(path), "routes": len(routes), "kinds": kinds, "rcn_nodes": len(nn), "rcn_edges": len(ne)}


if __name__ == "__main__":
    import argparse
    import datetime
    ap = argparse.ArgumentParser()
    ap.add_argument("--country", required=True)
    ap.add_argument("--pbf", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--work", required=True)
    a = ap.parse_args()
    print(json.dumps(build(a.country, a.pbf, a.out, a.work, datetime.date.today().isoformat())))
