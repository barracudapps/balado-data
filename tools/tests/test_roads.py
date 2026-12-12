"""Tests du graphe routier et des itinéraires OSM (python3 -m unittest discover -s tools/tests)."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from balado_data import roads, trails  # noqa: E402


def way(tags, pts):
    """Chemin au format de roads.read_opl : (tags, [(id, lat, lon)])."""
    return (tags, [(nid, lat, lon) for nid, lat, lon in pts])


def decode_nodes(flat):
    out, a, b = [], 0, 0
    for i in range(0, len(flat), 2):
        a += flat[i]
        b += flat[i + 1]
        out.append((a / roads.Q, b / roads.Q))
    return out


class RoadGraphTest(unittest.TestCase):
    def setUp(self):
        # deux chemins qui se suivent (fusion attendue), une bretelle à sens unique, un chemin isolé (écarté)
        self.ways = [
            way({"highway": "primary"}, [(1, 50.0, 4.0), (2, 50.0, 4.1), (3, 50.0, 4.2)]),
            way({"highway": "primary"}, [(3, 50.0, 4.2), (4, 50.0, 4.3)]),
            way({"highway": "motorway_link"}, [(2, 50.0, 4.1), (5, 50.05, 4.15), (4, 50.0, 4.3)]),
            way({"highway": "trunk"}, [(10, 51.0, 5.0), (11, 51.0, 5.01)]),
            way({"highway": "residential"}, [(1, 50.0, 4.0), (20, 50.1, 4.0)]),
        ]

    def test_build_merges_degree_two_and_keeps_oneway(self):
        nodes, edges = roads.build_graph(self.ways, min_component_km=5)
        # 1-2 (primaire), 2-4 primaire fusionné via 3, bretelle 2 -> 4 à sens unique ; le tronçon isolé est trop court
        self.assertEqual(len(nodes), 3)
        self.assertEqual(len(edges), 3)
        ow = [e for e in edges if e[4]]
        self.assertEqual(len(ow), 1)
        merged = [e for e in edges if not e[4] and e[3] > 10000]
        self.assertEqual(len(merged), 1)  # 2 -> 3 -> 4 en une arête
        for a, b, sec, m, _, _ in edges:
            self.assertGreater(sec, 0)
            self.assertGreater(m, 0)

    def test_merge_keeps_three_way_junctions(self):
        # X : entrée de bretelle (1 → X), sortie (X → 5) et arrivée d'une autre route (6 → X) ; la fusion de la
        # sortie avec son prolongement ne doit jamais faire disparaître le carrefour X
        ways = [
            way({"highway": "primary", "oneway": "yes"}, [(1, 50.0, 4.0), (2, 50.0, 4.05), (3, 50.0, 4.1)]),
            way({"highway": "primary", "oneway": "yes"}, [(3, 50.0, 4.1), (4, 50.0, 4.15), (5, 50.0, 4.2)]),
            way({"highway": "primary", "oneway": "yes"}, [(5, 50.0, 4.2), (7, 50.0, 4.3)]),
            way({"highway": "primary", "oneway": "yes"}, [(6, 50.05, 4.1), (3, 50.0, 4.1)]),
            way({"highway": "primary", "oneway": "yes"}, [(7, 50.0, 4.3), (8, 50.0, 4.4)]),
        ]
        nodes, edges = roads.build_graph(ways, min_component_km=1)
        out = {i: 0 for i in range(len(nodes))}
        inn = dict(out)
        for a, b, sec, m, ow, g in edges:
            out[a] += 1
            inn[b] += 1
        x = nodes.index((50.0, 4.1))
        self.assertEqual((inn[x], out[x]), (2, 1))
        # aucune impasse à sens unique à l'intérieur : seul le bout de la route (8) n'a pas de sortie
        sinks = [nodes[i] for i in out if inn[i] and not out[i]]
        self.assertEqual(sinks, [(50.0, 4.4)])

    def test_maxspeed_caps_class_speed(self):
        slow = [way({"highway": "motorway", "maxspeed": "50"}, [(1, 50.0, 4.0), (2, 50.0, 4.5)])]
        fast = [way({"highway": "motorway"}, [(1, 50.0, 4.0), (2, 50.0, 4.5)])]
        s = roads.build_graph(slow, min_component_km=1)[1][0][2]
        f = roads.build_graph(fast, min_component_km=1)[1][0][2]
        self.assertGreater(s, f * 1.8)

    def test_encode_roundtrip_and_zorder(self):
        nodes, edges = roads.build_graph(self.ways, min_component_km=5)
        doc = roads.encode("BE", nodes, edges, [(50.01, 4.05, "services", "Aire")], "2026-12-12")
        self.assertEqual(doc["v"], 1)
        self.assertEqual(doc["licence"], "ODbL-1.0")
        dec = decode_nodes(doc["nodes"])
        self.assertEqual(sorted(dec), sorted(nodes))
        self.assertEqual(len(doc["edges"]), 3 * len(edges))
        self.assertEqual(sum(1 for i in range(2, len(doc["edges"]), 3) if doc["edges"][i] < 0), 1)
        self.assertEqual(doc["areas"], [[50.01, 4.05, 1, "Aire"]])

    def test_rest_areas_dedup(self):
        ways = [way({"highway": "services", "name": "A"}, [(1, 50.0, 4.0), (2, 50.001, 4.001)])]
        nodes = {3: ({"highway": "services"}, 50.0005, 4.0005), 4: ({"highway": "rest_area"}, 50.2, 4.2)}
        out = roads.rest_areas(ways, nodes)
        self.assertEqual(len(out), 2)

    def test_opl_reader(self):
        opl = ("n7 v1 dV c1 t i0 u Thighway=services,name=Aire%20%X x4.1 y50.1\n"
               "w1 v1 dV c1 t i0 u Thighway=primary,name=Rue%2c%A Nn1x4.0y50.0,n2x4.1y50.0\n")
        with tempfile.NamedTemporaryFile("w", suffix=".opl", delete=False) as f:
            f.write(opl)
        try:
            ways, nodes = roads.read_opl(f.name)
        finally:
            os.remove(f.name)
        self.assertEqual(ways[0][0]["name"], "Rue,A")
        self.assertEqual(ways[0][1], [(1, 50.0, 4.0), (2, 50.0, 4.1)])
        self.assertEqual(nodes[7][0]["name"], "Aire X")


class TrailsTest(unittest.TestCase):
    def test_chain_reverses_and_joins(self):
        a = [(0, 0), (0, 1)]
        b = [(0, 2), (0, 1)]  # à l'envers
        c = [(5, 5), (5, 6)]  # disjoint
        out = trails.chain([a, b, c])
        self.assertEqual(out[0], [(0, 0), (0, 1), (0, 2)])
        self.assertEqual(len(out), 2)

    def test_named_routes_filters(self):
        # ≈ 7,2 km par 0,1° de longitude à 50° N : 0,07° ≈ 5 km
        line = [(50.0, 4.0 + i * 0.001) for i in range(71)]
        ways = {1: ({}, line[:36], list(range(36))), 2: ({}, line[35:], list(range(35, 71)))}
        rels = [
            (100, {"route": "hiking", "name": "Promenade des crêtes"}, [("w", 1, ""), ("w", 2, "")]),
            (101, {"route": "hiking"}, [("w", 1, "")]),  # sans nom
            (102, {"route": "bicycle", "name": "Trop court"}, [("w", 1, "")]),  # 2,5 km < 8 km
            (103, {"route": "foot", "name": "Nœud", "network:type": "node_network"}, [("w", 1, "")]),
        ]
        out = trails.named_routes(ways, rels)
        self.assertEqual([r[0] for r in out], [100])
        self.assertEqual(out[0][1], "w")
        self.assertAlmostEqual(out[0][5], 5.0, delta=0.3)
        self.assertEqual(len(out[0][7]), 1)  # une seule partie après assemblage

    def test_node_network(self):
        nodes = {1: ({"rcn_ref": "12"}, 50.0, 4.0), 3: ({"rcn_ref": "45"}, 50.0, 4.1)}
        ways = {10: ({}, [(50.0, 4.0), (50.01, 4.05), (50.0, 4.1)], [1, 2, 3])}
        rels = [(200, {"network": "rcn", "network:type": "node_network", "route": "bicycle"}, [("w", 10, "")])]
        pts, edges = trails.node_network(nodes, ways, rels)
        self.assertEqual(sorted(p[2] for p in pts), ["12", "45"])
        self.assertEqual(len(edges), 1)
        self.assertGreater(edges[0][2], 7000)
        doc = trails.encode("BE", [], pts, edges, "2026-12-12")
        self.assertEqual(len(doc["rcn"]["edges"]), 1)
        self.assertEqual(doc["rcn"]["refs"], [p[2] for p in pts])


if __name__ == "__main__":
    unittest.main()
