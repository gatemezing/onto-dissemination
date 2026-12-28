"""Tests of the IG02040 tables (rules/ig02040/) and of scripts/ig02040.py.

IG02040 has no worked examples, so the cases below follow its decision steps (Figures 2 to 5) and its sections.
Standard library only:

    python3 -m unittest discover -s rcc-sncf-reseau/tests -v
"""
import csv, json, pathlib, re, sys, unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import ig02040 as ig  # noqa: E402

RULES = HERE.parent / "rules" / "ig02040"
G = "http://data.europa.eu/949/concepts/gaugings/"


def rows(name):
    with open(RULES / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def item(vehicle, track, name="high_obstacles"):
    return ig.evaluate(vehicle, track, [name])["items"][name]


ROUTE = {"gauging_profiles": ["GB1", "FR-3.3", "GI2"], "check_locations": []}


class Tables(unittest.TestCase):
    def test_every_row_cites_its_source(self):
        for f in RULES.glob("*.csv"):
            for r in rows(f.name):
                self.assertTrue(r["source"].strip(), f"{f.name}: a row without a source")

    def test_source_matches_the_manifest(self):
        src = json.loads((RULES / "source.json").read_text(encoding="utf-8"))
        with open(HERE.parent / "manifest.csv", newline="", encoding="utf-8") as f:
            manifest = {r["document"]: r for r in csv.DictReader(f)}
        for d in src["rinf_documents"]:
            self.assertEqual(manifest[d["document"]]["sha256"], src["sha256"], d["document"])
            self.assertEqual(int(manifest[d["document"]]["bytes"]), src["bytes"])

    def test_four_items_with_their_margins(self):
        items = {r["item"]: r for r in rows("items.csv")}
        self.assertEqual(list(items), ["high_obstacles", "low_obstacles", "track_centres", "platforms"])
        self.assertEqual([items[i]["margin_mm"] for i in items], ["30", "30", "30", "10"])
        self.assertEqual([items[i]["figure"] for i in items], ["Figure 2", "Figure 3", "Figure 4", "Figure 5"])

    def test_flow_steps_lead_somewhere(self):
        flow = {r["step"]: r for r in rows("flow.csv")}
        for r in flow.values():
            for target in (r["if_yes"], r["if_no"]):
                self.assertTrue(not target or target in flow or target in ("accepted", "refused"), target)

    def test_annex_a_has_19_entries(self):
        a = rows("annex_a.csv")
        self.assertEqual(len(a), 19)
        self.assertEqual(len({r["entry"] for r in a}), 19)
        self.assertEqual(a[0]["family"], "AGC")
        self.assertEqual(a[-1]["family"], "BB 7200")
        # Z 8100 is listed twice, as MI 79 (Z 8100) and as Z 8100.
        self.assertEqual(sum("Z 8100" in r["series"].split("; ") for r in a), 2)

    def test_nesting_matches_the_d1_proposal(self):
        # acceptance.ttl lists rcc:accepts for the high-obstacle gauges closed under transitivity; it must be the
        # closure of §6's nesting.
        ttl = (HERE.parent / "proposals" / "d1-comparisons" / "acceptance.ttl").read_text(encoding="utf-8")
        listed = set()
        for outer, inner in re.findall(r"^g:(\d+)\s+rcc:accepts\s+([^.]+)\.", ttl, re.M):
            listed |= {(G + outer, G + i) for i in re.findall(r"g:(\d+)", inner)}
        closure = {(o, i) for o, inner in ig.rules().inside.items() for i in inner}
        self.assertEqual(listed, closure)


class Profiles(unittest.TestCase):
    def test_labels_codes_and_iris(self):
        for v in ("FR-3.3", "FR3.3", "120", G + "120"):
            self.assertEqual(ig.concept(v), G + "120")
        self.assertEqual(ig.concept("gi2"), G + "350")
        self.assertIsNone(ig.concept("G2"))

    def test_nesting_of_section_6(self):
        self.assertTrue(ig.accepts(G + "30", G + "40"))          # GC accepts G1, through GB1, GB and GA
        self.assertTrue(ig.accepts(G + "120", G + "40"))         # FR3.3 accepts G1
        self.assertFalse(ig.accepts(G + "40", G + "20"))         # G1 doesn't accept GB
        self.assertIsNone(ig.accepts(G + "120", G + "10"))       # FR3.3 and GA: no order given

    def test_low_gauges_of_section_7(self):
        self.assertTrue(ig.accepts(G + "350", G + "340"))        # Classique covers GI1 and GI2
        self.assertTrue(ig.accepts(G + "360", G + "360"))
        self.assertIsNone(ig.accepts(G + "350", G + "360"))      # Classique and GI3: no order given
        self.assertIsNone(ig.accepts(G + "350", G + "40"))       # a low gauge against a high one

    def test_profile_refused(self):
        r = item({"gauging_profiles": ["GB"], "exceeds_gmc": False}, {"gauging_profiles": ["G1", "GI2"]})
        self.assertEqual(r["verdict"], "not_compatible")

    def test_profile_not_ordered(self):
        r = item({"gauging_profiles": ["GA"], "exceeds_gmc": False}, {"gauging_profiles": ["FR-3.3"]})
        self.assertEqual(r["verdict"], "manual")
        self.assertIn("no order", r["notes"][0])

    def test_profile_missing(self):
        r = item({"gauging_profiles": ["G1"], "exceeds_gmc": False}, ROUTE, "low_obstacles")
        self.assertEqual((r["verdict"], r["missing"]), ("manual", ["the vehicle's low-obstacle profile"]))


class Cases(unittest.TestCase):
    def test_case_1_is_the_profile_comparison_only(self):
        res = ig.evaluate({"gauging_profiles": ["G1", "GI1"], "exceeds_gmc": False},
                          dict(ROUTE, check_locations=["12.345"]))
        self.assertEqual(res["verdict"], "compatible")
        self.assertEqual(len(res["items"]), 4)

    def test_whether_the_gmc_is_exceeded_is_needed(self):
        r = item({"gauging_profiles": ["G1"], "type_name": "TGV 2N2 3UH"}, ROUTE)
        self.assertEqual(r["verdict"], "manual")
        self.assertTrue(r["missing"][0].startswith("exceeds_gmc"))
        self.assertIn("the name matches Annex A's TGV: to confirm", r["notes"])

    def test_annex_a_vehicle_without_critical_points(self):
        r = item({"gauging_profiles": ["G1"], "annex_a": True}, ROUTE)
        self.assertEqual(r["verdict"], "compatible")
        self.assertIn("Annex A lists vehicles that exceed their GMC: taken as case 2", r["notes"])

    def test_study_at_the_critical_points(self):
        v, t = {"gauging_profiles": ["G1"], "annex_a": True}, dict(ROUTE, check_locations=["1.2", "3.4"])
        r = item(v, t, "platforms")
        self.assertEqual((r["verdict"], r["missing"]), ("manual", ["the specific study at the critical points (platforms)"]))
        self.assertIn("margin 10 mm", r["notes"][-1])
        self.assertEqual(item(v, dict(t, study={"platforms": "interference"}), "platforms")["verdict"], "not_compatible")
        self.assertEqual(item(v, dict(t, study={"platforms": "clearance"}), "platforms")["verdict"], "compatible")

    def test_vehicle_outside_annex_a_needs_the_gvl_study(self):
        r = item({"gauging_profiles": ["G1"], "exceeds_gmc": True, "annex_a": False}, ROUTE, "track_centres")
        self.assertEqual(r["verdict"], "manual")
        self.assertEqual(r["steps"][-1]["rule"], "point 2")

    def test_annex_a_by_name_decides_nothing(self):
        r = item({"gauging_profiles": ["G1"], "exceeds_gmc": True, "type_name": "AGC Batterie B81500-3CBE"}, ROUTE)
        self.assertEqual(r["verdict"], "manual")
        self.assertIn("AGC", r["missing"][0])

    def test_check_locations_needed_in_case_2(self):
        r = item({"gauging_profiles": ["G1"], "annex_a": True}, {"gauging_profiles": ["GB1"]})
        self.assertEqual(r["verdict"], "manual")
        self.assertTrue(r["missing"][0].startswith("check_locations"))


class AnnexA(unittest.TestCase):
    def test_name_patterns(self):
        # Names are free text: a TGV named by its series number only (TGV29700) isn't matched, since the entry
        # gives no series numbers; TGV M and Thalys aren't among the six variants the entry names.
        cases = {"AGC Batterie B81500-3CBE": ["AGC"], "B82500": ["AGC"], "Z8100 - MI79": ["MI 79", "Z 8100"],
                 "Z50000 7caisses": ["NAT or Francilien"], "TER 2N Ng - Z24500 - ERTMS": ["TER 2N NG"],
                 "TGV 2N2 3UH": ["TGV"], "TGV29700 HD ERTMS BL3 Cor": [], "TGV 29700 DASYE Baseline 3": ["TGV"],
                 "TGV39700– P Duplex – ERTMS BL3": ["TGV"], "TGV Réseau": ["TGV"],
                 "TGV M 934 – ERTMS V9.3A –FR – UM": [], "TGV Thalys PBKA RubY": [],
                 "Velaro D (UM)": ["Velaro D"], "Velaro Eurostar e320": [], "BB7200PV": ["BB 7200"],
                 "BB27000": [], "Z21500": ["Z TER"], "Automoteur de mesures et de validation ERTMS X72500": ["X TER"],
                 "B83500 - 4 vehicles": []}
        for name, families in cases.items():
            got = [f for f, h in ig.annex_a_types([{"type": "t", "name": name}]).items() if h]
            self.assertEqual(sorted(got), sorted(families), name)


if __name__ == "__main__":
    unittest.main()
