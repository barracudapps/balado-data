"""Tests du pipeline (python3 -m unittest discover -s tools/tests)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from balado_data import borders, dedup, publish, src_dt, src_lft, src_osm, src_wikidata  # noqa: E402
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


class CountryDedupTest(unittest.TestCase):
    """Cas réels relevés dans les runs FR, DE, NL et LU (docs/DEDUP_AUDIT.md)."""

    def test_fr_datatourisme_and_osm_merge(self):
        recs = [rec("osm", "w1", "Château de Chambord", 47.6161, 1.5170, cat="castle"),
                rec("dt", "u1", "Château de Chambord", 47.6157, 1.5172, cat="castle")]
        groups, _ = dedup.group(recs)
        self.assertEqual(len(groups), 1)
        out = dedup.merge_group(recs, "FR")
        self.assertEqual(out["s"], ["osm", "dt"])

    def test_fr_two_datatourisme_offices_same_place(self):
        # Deux offices de tourisme décrivent le même musée.
        recs = [rec("dt", "u1", "Musée de la Mine", 50.4, 3.5), rec("dt", "u2", "Musée de la mine", 50.4002, 3.5001)]
        self.assertEqual(len(dedup.group(recs)[0]), 1)

    def test_fr_church_and_calvary_kept_apart(self):
        recs = [rec("dt", "u1", "Église Saint-Martin", 48.0, 2.0, cat="religious"),
                rec("dt", "u2", "Calvaire Saint-Martin", 48.0003, 2.0003, cat="heritage")]
        self.assertEqual(len(dedup.group(recs)[0]), 2)

    def test_de_schloss_names(self):
        recs = [rec("osm", "w1", "Schloss Neuschwanstein", 47.5576, 10.7498, cat="castle"),
                rec("wd", "Q4176", "Schloss Neuschwanstein", 47.5575, 10.7498, cat="castle", wd="Q4176")]
        self.assertEqual(len(dedup.group(recs)[0]), 1)

    def test_de_numbered_bunkers_apart(self):
        recs = [rec("osm", "n1", "Bunker 1", 51.0, 7.0, cat="memorial"), rec("osm", "n2", "Bunker 2", 51.0003, 7.0, cat="memorial")]
        self.assertEqual(len(dedup.group(recs)[0]), 2)

    def test_nl_mill_with_and_without_prefix(self):
        recs = [rec("osm", "n1", "De Adriaan", 52.3846, 4.6420, cat="mill"),
                rec("rce", "2011", "Molen De Adriaan", 52.3847, 4.6421)]
        # Musée (RCE) et moulin (OSM) : catégories voisines (patrimoine/culture), nom inclus, 10 m -> même lieu.
        self.assertEqual(len(dedup.group(recs)[0]), 1)

    def test_nl_rce_never_merges_with_itself(self):
        recs = [rec("rce", "a", "Museum Het Valkhof", 51.85, 5.87), rec("rce", "b", "Museum Het Valkhof", 51.8501, 5.87)]
        self.assertEqual(len(dedup.group(recs)[0]), 2)

    def test_lu_multilingual_names(self):
        recs = [rec("lft", "6012", "Musée de la Draperie", 49.9071, 5.9311),
                rec("osm", "w9", "Tuchwebermuseum", 49.9072, 5.9312)]
        recs[0]["n"]["de"] = "Tuchwebermuseum"
        self.assertEqual(len(dedup.group(recs)[0]), 1)

    def test_lu_zone_letters_apart(self):
        recs = [rec("osm", "a1", "Fensterdall Zone A", 49.80, 6.30, cat="nature"),
                rec("osm", "a2", "Fensterdall Zone B", 49.8016, 6.30, cat="nature")]
        self.assertEqual(len(dedup.group(recs)[0]), 2)

    def test_fr_cardinal_suffixes_apart(self):
        recs = [rec("osm", "a1", "Casemate de Jalaumont Est", 49.5, 5.4, cat="ruins"),
                rec("osm", "a2", "Casemate de Jalaumont Ouest", 49.5028, 5.4, cat="ruins")]
        self.assertEqual(len(dedup.group(recs)[0]), 2)

    def test_lu_viewpoint_inside_reserve_apart(self):
        recs = [rec("osm", "n1", "Giele Botter", 49.53, 5.93, cat="viewpoint"),
                rec("lft", "7860", "Réserve naturelle Prënzebierg - Giele Botter", 49.5342, 5.93, cat="nature")]
        self.assertEqual(len(dedup.group(recs)[0]), 2)

    def test_fr_village_entry_not_merged_with_church(self):
        recs = [rec("wd", "Q3582264", "église Saint-Laurent d'Éclaron", 48.58, 4.87, cat="religious", wd="Q3582264"),
                rec("dt", "u9", "Eclaron", 48.581, 4.87, cat="heritage")]
        self.assertEqual(len(dedup.group(recs)[0]), 2)
        self.assertTrue(src_dt.is_village_entry("Eclaron", "Eclaron"))
        self.assertTrue(src_dt.is_village_entry("Commune de Saint-Privat-la-Montagne", "Saint-Privat-la-Montagne"))
        self.assertFalse(src_dt.is_village_entry("Lavoir de Treix", "Treix"))
        self.assertTrue(src_dt.is_village_entry("Andelot", "Andelot-Blancheville"))

    def test_fr_generic_names_apart(self):
        recs = [rec("dt", "u1", "Aire de jeux", 48.0, 2.0, cat="playground"),
                rec("dt", "u2", "Aire de jeux", 48.0017, 2.0, cat="playground")]
        self.assertEqual(len(dedup.group(recs)[0]), 2)
        recs = [rec("osm", "a1", "Ouvrage", 49.3, 6.2, cat="castle"), rec("osm", "a2", "Ouvrage", 49.3037, 6.2, cat="castle")]
        self.assertEqual(len(dedup.group(recs)[0]), 2)

    def test_fr_place_and_fountain_apart(self):
        # « Châtenois » (la commune, 16 m) : écarté à la lecture de DATAtourisme, avant la fusion
        self.assertTrue(src_dt.is_village_entry("Châtenois", "Châtenois"))
        recs = [rec("dt", "u1", "Treix", 48.10, 5.10, cat="heritage"),
                rec("dt", "u2", "Lavoir de Treix", 48.1005, 5.1003, cat="heritage")]
        self.assertEqual(len(dedup.group(recs)[0]), 2)  # 65 m : nom d'un seul mot trop loin

    def test_de_playground_named_after_park_apart(self):
        recs = [rec("osm", "n1", "Schillerpark", 49.23, 7.0, cat="playground"),
                rec("wd", "Q97011953", "Schillerpark", 49.2303, 7.0, cat="park", wd="Q97011953")]
        self.assertEqual(len(dedup.group(recs)[0]), 2)
        recs = [rec("osm", "n2", "Hollerburg", 49.5, 6.6, cat="picnic"),
                rec("wd", "Q1624805", "Hollerburg", 49.5019, 6.6, cat="castle", wd="Q1624805")]
        self.assertEqual(len(dedup.group(recs)[0]), 2)

    def test_de_parish_garden_and_church_apart(self):
        recs = [rec("osm", "a1", "Pfarrgarten St. Peter", 49.44, 6.64, cat="garden"),
                rec("wd", "Q1765764", "St. Peter", 49.4403, 6.64, cat="religious", wd="Q1765764")]
        self.assertEqual(len(dedup.group(recs)[0]), 2)

    def test_de_artwork_series_apart(self):
        recs = [rec("osm", "n1", "Steine an der Grenze", 49.2, 7.0, cat="artwork"),
                rec("osm", "n2", "Steine an der Grenze", 49.2006, 7.0, cat="artwork")]
        self.assertEqual(len(dedup.group(recs)[0]), 2)

    def test_roman_numerals_apart(self):
        recs = [rec("osm", "n1", "Karinhöhle XIII", 47.7, 15.0, cat="cave"),
                rec("osm", "n2", "Karinhöhle XVIII", 47.7008, 15.0, cat="cave")]
        self.assertEqual(len(dedup.group(recs)[0]), 2)

    def test_official_sources_raise_popularity(self):
        for src in ("tvl", "dt", "lft", "rce"):
            self.assertGreater(dedup.popularity([rec(src, "x", "x", 0, 0)]), 0.0, src)


class BordersTest(unittest.TestCase):
    def test_capitals(self):
        for (lat, lon), cc in [((50.85, 4.35), "BE"), ((48.85, 2.35), "FR"), ((52.37, 4.90), "NL"),
                               ((49.61, 6.13), "LU"), ((52.52, 13.40), "DE")]:
            self.assertEqual(borders.country_at(lat, lon), cc)

    def test_new_countries_1_5(self):
        # 1.5.0 : Vatican et Saint-Marin publiés avec l'Italie, Irlande du Nord avec le Royaume-Uni, Gibraltar et
        # l'Irlande écartés (non couverts).
        for (lat, lon), cc in [((46.95, 7.45), "CH"), ((48.21, 16.37), "AT"), ((41.89, 12.49), "IT"),
                               ((41.9029, 12.4534), "IT"), ((43.94, 12.45), "IT"), ((40.42, -3.70), "ES"),
                               ((39.57, 2.65), "ES"), ((38.72, -9.14), "PT"), ((51.50, -0.12), "GB"),
                               ((54.60, -5.93), "GB"), ((55.68, 12.57), "DK"), ((36.14, -5.35), "GI"),
                               ((53.35, -6.26), "IE")]:
            self.assertEqual(borders.country_at(lat, lon), cc, (lat, lon))

    def test_new_zones_1_6(self):
        # 1.6.0 : Canaries (Espagne), Madère et Açores (Portugal), Irlande ; l'Irlande du Nord reste au Royaume-Uni.
        for (lat, lon), cc in [((28.46, -16.25), "ES"), ((28.12, -15.43), "ES"), ((29.05, -13.6), "ES"),
                               ((32.65, -16.91), "PT"), ((37.74, -25.67), "PT"), ((39.45, -31.13), "PT"),
                               ((53.35, -6.26), "IE"), ((51.90, -8.47), "IE"), ((55.24, -7.0), "IE"),
                               ((54.60, -5.93), "GB"), ((54.99, -7.32), "GB"), ((54.35, -7.64), "GB")]:
            self.assertEqual(borders.country_at(lat, lon), cc, (lat, lon))

    def test_island_boxes(self):
        import json
        from balado_data.common import boxes_of, in_boxes, union_box
        here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config")
        es = json.load(open(os.path.join(here, "ES.json"), encoding="utf-8"))
        pt = json.load(open(os.path.join(here, "PT.json"), encoding="utf-8"))
        self.assertTrue(in_boxes(28.46, -16.25, boxes_of(es)))  # Santa Cruz de Tenerife
        self.assertFalse(in_boxes(28.46, -16.25, [es["bbox"]]))
        self.assertTrue(in_boxes(32.65, -16.91, boxes_of(pt)))  # Funchal
        self.assertTrue(in_boxes(37.74, -25.67, boxes_of(pt)))  # Ponta Delgada
        self.assertFalse(in_boxes(30.0, -20.0, boxes_of(pt)))  # en mer
        self.assertEqual(union_box(boxes_of(pt))[1], -31.4)
        # Wikidata : tuiles sur chaque emprise, pas sur l'océan entre elles
        tiles = [t for b in src_wikidata._boxes(boxes_of(pt)) for t in src_wikidata._tiles(b, 2.0)]
        self.assertLess(len(tiles), 20)
        self.assertEqual(src_wikidata._boxes([1, 2, 3, 4]), [[1, 2, 3, 4]])

    def test_every_config_is_valid(self):
        import json
        import os
        here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config")
        from balado_data.sources import SOURCES
        for fn in sorted(os.listdir(here)):
            if fn == "borders.json":
                continue
            cfg = json.load(open(os.path.join(here, fn), encoding="utf-8"))
            self.assertEqual(fn, cfg["country"] + ".json")
            self.assertEqual(set(cfg["name"]), {"fr", "nl", "en", "de", "it", "es"}, fn)
            for s in cfg["sources"]:
                self.assertIn(s, SOURCES, fn)
            la, lo = cfg["center"]
            self.assertEqual(borders.country_at(la, lo), cfg["country"], fn)
            for b in cfg.get("bbox_extra", []):  # îles : leur centre appartient au pays
                self.assertEqual(borders.country_at((b[0] + b[2]) / 2, (b[1] + b[3]) / 2, max_km=200), cfg["country"], fn)
            for z in cfg.get("tz_islands", []):
                self.assertIn(z["bbox"], cfg.get("bbox_extra", []), fn)

    def test_coast_snaps_to_nearest(self):
        self.assertEqual(borders.country_at(51.23, 2.90), "BE")  # digue d'Ostende
        self.assertIsNone(borders.country_at(51.6, 2.0))  # mer du Nord

    def test_partition_is_exclusive(self):
        # Un point frontalier n'appartient qu'à un seul pays : pas de doublon entre deux jobs.
        for lat, lon in [(51.44, 4.93), (50.76, 6.02), (49.55, 5.80), (50.31, 6.40), (49.47, 6.37)]:
            self.assertIn(borders.country_at(lat, lon), ("BE", "NL", "DE", "LU", "FR"))


class SourceParsingTest(unittest.TestCase):
    def test_dt_classes(self):
        row = {"Categories_de_POI": "https://www.datatourisme.fr/ontology/core#Museum|"
                                    "https://www.datatourisme.fr/ontology/core#CulturalSite|http://schema.org/Place"}
        self.assertEqual(src_dt._first(src_dt.PLACE_MAP, src_dt._classes(row)), "museum")

    def test_dt_name_and_web(self):
        self.assertEqual(src_dt._name("MUSÉE DE LA MINE"), "Musée de la mine")
        self.assertEqual(src_dt._name("Musée Hergé"), "Musée Hergé")
        self.assertEqual(src_dt._web("Office#0102030405|#mailto:a@b.fr<>https://x.fr/"), "https://x.fr/")
        self.assertIsNone(src_dt._web("Jean Dupont#jean@exemple.fr#0601020304"))

    def test_dt_long_period_is_not_an_event(self):
        import datetime
        ps = src_dt._periods("2026-01-02<->2026-12-31|2026-12-20<->2026-12-20")
        self.assertEqual(len(ps), 2)
        self.assertTrue(any((b - a).days > src_dt.MAX_SPAN_DAYS for a, b in ps))
        self.assertEqual(ps[1][0], datetime.date(2026, 12, 20))

    def test_lft_categories(self):
        self.assertEqual(src_lft._cat("museums", "x"), "museum")
        self.assertEqual(src_lft._cat("various1", "Minigolf Clervaux"), "minigolf")
        self.assertIsNone(src_lft._cat("hotel", "x"))
        self.assertIsNone(src_lft._cat("hiking", "x"))


class WikidataCacheTest(unittest.TestCase):
    def test_budget_over_uses_previous_run(self):
        items = {"Q1": {"src": "wd", "sid": "Q1", "wd": "Q1", "n": {}, "c": ["castle"], "lat": 50.0, "lon": 4.0}}
        cache = {"entities": {"Q1": {"links": 12, "n": {"fr": "Château", "nl": "Kasteel"}, "d": {"fr": "château fort"},
                                     "wp": {"fr": "Château"}, "img": "x.jpg", "web": None}}}
        src_wikidata._enrich(items, lambda m: None, budget=src_wikidata.Budget(-1), cache=cache)
        r = items["Q1"]
        self.assertEqual(r["n"]["nl"], "Kasteel")
        self.assertEqual(r["_links"], 12)
        self.assertEqual(r["img"], "x.jpg")

    def test_uncached_entities_first(self):
        items = {q: {"src": "wd", "sid": q, "wd": q, "n": {}, "c": ["castle"], "lat": 50.0, "lon": 4.0}
                 for q in ("Q1", "Q2", "Q3")}
        cache = {"entities": {"Q1": {"links": 1, "n": {"fr": "A"}}, "Q2": {"links": 1, "n": {"fr": "B"}}}}
        seen = []
        orig = src_wikidata.http_json
        src_wikidata.http_json = lambda url, params=None, **kw: seen.append(params["ids"]) or {"entities": {}}
        try:
            src_wikidata._enrich(items, lambda m: None, cache=cache)
        finally:
            src_wikidata.http_json = orig
        self.assertTrue(seen[0].startswith("Q3"))

    def test_class_failure_uses_previous_run(self):
        cache = {"classes": {cls: [] for cls, _ in src_wikidata.CLASSES}, "entities": {}}
        cache["classes"]["Q33506"] = [{"item": {"value": "http://www.wikidata.org/entity/Q9"},
                                       "coord": {"value": "Point(4.35 50.85)"}, "links": {"value": "3"}}]
        out = src_wikidata.fetch("Q31", [49.5, 2.5, 51.5, 6.4], log=lambda m: None,
                                 budget=src_wikidata.Budget(-1), cache=cache)
        self.assertIn("Q9", out)
        self.assertEqual(out["Q9"]["c"], ["museum"])


class TaxonomyTest(unittest.TestCase):
    def test_categories_complete(self):
        for cid, c in CATEGORIES.items():
            for k in ("g", "io", "int", "age", "cost", "dur", "wx", "l"):
                self.assertIn(k, c, cid)
            self.assertEqual(set(c["l"]), {"fr", "nl", "en", "de", "it", "es"}, cid)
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
