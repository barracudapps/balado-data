"""Tests du pipeline (python3 -m unittest discover -s tools/tests)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from balado_data import dedup, publish, src_osm  # noqa: E402
from balado_data.common import name_similarity, norm_name  # noqa: E402
from balado_data.taxonomy import CATEGORIES, tier_for  # noqa: E402


def rec(src, sid, name, lat, lon, cat="museum", **kw):
    r = {"src": src, "sid": sid, "n": {"_": name}, "c": [cat], "lat": lat, "lon": lon}
    r.update(kw)
    return r


class NamesTest(unittest.TestCase):
    def test_norm(self):
        self.assertEqual(norm_name("Château de la Hulpe"), "chateau hulpe")
        self.assertEqual(norm_name("Kasteel van Gaasbeek"), "kasteel gaasbeek")

    def test_similarity(self):
        self.assertGreaterEqual(name_similarity("Citadelle de Namur", "Citadelle"), 0.8)
        self.assertGreaterEqual(name_similarity("Musée Hergé", "Musee Herge"), 0.99)
        self.assertLess(name_similarity("Parc de Bruxelles", "Parc du Cinquantenaire"), 0.6)


class DedupTest(unittest.TestCase):
    def test_wikidata_link(self):
        recs = [rec("osm", "n1", "Atomium", 50.89493, 4.34152, wd="Q48958"),
                rec("wd", "Q48958", "Atomium", 50.8950, 4.3415, wd="Q48958", _links=60)]
        groups, merges = dedup.group(recs)
        self.assertEqual(len(groups), 1)
        out = dedup.merge_group([recs[i] for i in groups[0]], "BE")
        self.assertEqual(out["id"], "be:wd:Q48958")
        self.assertEqual(out["lat"], 50.89493)  # coordonnées OSM prioritaires
        self.assertEqual(out["s"], ["osm", "wd"])

    def test_near_same_name(self):
        recs = [rec("osm", "w2", "Musée Hergé", 50.6676, 4.6113),
                rec("tvl", "u1", "Musee Herge", 50.6680, 4.6118)]
        groups, _ = dedup.group(recs)
        self.assertEqual(len(groups), 1)

    def test_far_same_name_not_merged(self):
        # Deux « Musée communal » dans deux villes différentes.
        recs = [rec("osm", "n3", "Musée communal", 50.40, 4.40),
                rec("tvl", "u2", "Musée communal", 50.50, 4.60)]
        groups, _ = dedup.group(recs)
        self.assertEqual(len(groups), 2)

    def test_near_different_names_not_merged(self):
        recs = [rec("osm", "n4", "Église Saint-Loup", 50.4610, 4.8650, cat="religious"),
                rec("osm", "n5", "Musée Félicien Rops", 50.4612, 4.8652)]
        groups, _ = dedup.group(recs)
        self.assertEqual(len(groups), 2)

    def test_osm_playground_in_park_kept_apart(self):
        recs = [rec("osm", "a1", "Stadpark Landen", 50.7530, 5.0820, cat="playground"),
                rec("osm", "a2", "stadpark landen", 50.7535, 5.0830, cat="park")]
        groups, _ = dedup.group(recs)
        self.assertEqual(len(groups), 2)

    def test_osm_node_and_area_same_name_merged(self):
        recs = [rec("osm", "n1", "De Speelberg", 51.0, 4.0, cat="playground"),
                rec("osm", "a2", "Jeugdsite De Speelberg", 51.0002, 4.0002, cat="playground")]
        groups, _ = dedup.group(recs)
        self.assertEqual(len(groups), 1)

    def test_numbered_caves_kept_apart(self):
        recs = [rec("osm", "n1", "Trou n°1 de l'Hermitage", 50.3, 5.5, cat="cave"),
                rec("osm", "n2", "Trou n°2 de l'Hermitage", 50.3004, 5.5, cat="cave")]
        groups, _ = dedup.group(recs)
        self.assertEqual(len(groups), 2)

    def test_single_word_far_not_merged(self):
        recs = [rec("osm", "n1", "Binche", 50.4110, 4.1650, cat="artwork"),
                rec("wd", "Q65065829", "Palais de Binche", 50.4100, 4.1620, cat="ruins", wd="Q65065829")]
        groups, _ = dedup.group(recs)
        self.assertEqual(len(groups), 2)

    def test_two_wikidata_ids_never_merge(self):
        recs = [rec("wd", "Q1", "Kasteel", 51.0, 4.0, cat="castle", wd="Q1"),
                rec("wd", "Q2", "Kasteel", 51.0001, 4.0001, cat="castle", wd="Q2"),
                rec("osm", "n6", "Kasteel", 51.0, 4.0, cat="castle")]
        groups, _ = dedup.group(recs)
        self.assertEqual(len(groups), 2)

    def test_enrich_only_alone_dropped(self):
        r = rec("vbx", "1", "Kaaitheater", 50.8588, 4.3475, cat="theatre", _enrich_only=True)
        self.assertIsNone(dedup.merge_group([r], "BE"))

    def test_popularity_bounds(self):
        hi = dedup.popularity([rec("wd", "Q", "x", 0, 0, _links=120, wp={"fr": "x"}, web="u"),
                               rec("tvl", "u", "x", 0, 0)])
        lo = dedup.popularity([rec("osm", "n", "x", 0, 0)])
        self.assertGreaterEqual(hi, 0.75)
        self.assertEqual(lo, 0.0)


class TaxonomyTest(unittest.TestCase):
    def test_categories_complete(self):
        for cid, c in CATEGORIES.items():
            for k in ("g", "io", "int", "age", "cost", "dur", "wx", "l"):
                self.assertIn(k, c, cid)
            self.assertEqual(set(c["l"]), {"fr", "nl", "en", "de"}, cid)
            self.assertIn(c["io"], ("i", "o", "m"))

    def test_tiers(self):
        self.assertEqual(tier_for(0.9, ["museum"]), "must")
        self.assertEqual(tier_for(0.5, ["museum"]), "popular")
        self.assertEqual(tier_for(0.0, ["viewpoint"]), "gem")
        self.assertEqual(tier_for(0.2, ["museum"]), "gem")
        self.assertEqual(tier_for(0.0, ["museum"]), "local")
        self.assertEqual(tier_for(0.2, ["bowling"]), "local")

    def test_osm_classify(self):
        self.assertEqual(src_osm.classify({"tourism": "museum", "name": "M"}), "museum")
        self.assertIsNone(src_osm.classify({"tourism": "museum"}))
        self.assertIsNone(src_osm.classify({"amenity": "place_of_worship", "name": "Église"}))
        self.assertEqual(src_osm.classify({"amenity": "place_of_worship", "name": "Église", "wikidata": "Q1"}),
                         "religious")
        self.assertIsNone(src_osm.classify({"leisure": "park", "name": "P", "access": "private"}))
        for t in ({"tourism": "museum", "name": "M"}, {"leisure": "playground", "name": "P"}):
            self.assertIn(src_osm.classify(t), CATEGORIES)


class ZoneTest(unittest.TestCase):
    def test_zone_roundtrip(self):
        z = publish.zone_id(50.8467, 4.3525, 0.25)
        self.assertEqual(z, "203_17")
        b = publish.zone_bbox(z, 0.25)
        self.assertTrue(b[0] <= 50.8467 < b[2] and b[1] <= 4.3525 < b[3])


if __name__ == "__main__":
    unittest.main()
