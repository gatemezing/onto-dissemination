"""Tests of the IG02038 tables (rules/ig02038/) and of scripts/ig02038.py.

The tables are checked for completeness and consistency; the engine is checked against every worked example the
document gives (§6.3, §6.4, §11). Standard library only:

    python3 -m unittest discover -s rcc-sncf-reseau/tests -v
"""
import csv, json, pathlib, sys, unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import ig02038 as ig  # noqa: E402

RULES = HERE.parent / "rules" / "ig02038"


def rows(name):
    with open(RULES / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


EXAMPLES = json.loads((RULES / "examples.json").read_text(encoding="utf-8"))


class Tables(unittest.TestCase):
    def test_every_row_cites_its_source(self):
        for f in RULES.glob("*.csv"):
            for r in rows(f.name):
                if "source" in r:
                    self.assertTrue(r["source"].strip(), f"{f.name}: a row without a source")

    def test_demaux_groups_are_contiguous(self):
        g = rows("demaux_groups.csv")
        for a, b in zip(g, g[1:]):
            self.assertEqual(int(a["ratio_max_mm2"]) + 1, int(b["ratio_min_mm2"]), (a["group"], b["group"]))
        self.assertEqual([r["rinf_value"] for r in g], ["1", "2", "3-", "3+", "4-", "4+", "5"])

    def test_demaux_tables_are_complete(self):
        classes = {r["class"]: r for r in rows("loco_classes.csv")}
        cells = rows("loco_conditions.csv")
        for table, aggr, rail in (("Table 7", "low", "vignole"), ("Table 8", "low", "dc"),
                                  ("Table 9", "high", "vignole"), ("Table 10", "high", "dc")):
            mine = [c for c in cells if c["table"] == table]
            self.assertTrue(all(c["aggressivity"] == aggr and c["rail_type"] == rail for c in mine), table)
            want = {k for k, v in classes.items() if v["aggressivity"] == aggr}
            for group in ("1", "2", "3b", "3h", "4b"):
                got = [c["loco_class"] for c in mine if c["demaux_group"] == group]
                self.assertEqual(sorted(got), sorted(want), f"{table}, group {group}")
        for c in cells:
            if c["outcome"] == "limits":
                self.assertTrue(c["max_speed_kmh"] or c["max_cant_deficiency_mm"], c)
            if c["outcome"] in ("vmax", "forbidden", "see_table_36", "see_table_37"):
                self.assertFalse(c["max_speed_kmh"] or c["max_cant_deficiency_mm"], c)

    def test_low_aggressivity_classes_agree_with_section_6_5(self):
        for c in rows("loco_classes.csv"):
            low = float(c["bqst_ref_130_kN"]) <= 156 and float(c["bqst_ref_150_kN"]) <= 162
            self.assertEqual(low, c["aggressivity"] == "low", c["class"])
            self.assertEqual(low, float(c["axle_mass_mno_t"]) <= 20, c["class"])

    def test_bqst_references_rise_with_the_class(self):
        for axles in ("4", "6"):
            cs = sorted((c for c in rows("loco_classes.csv") if c["axles"] == axles), key=lambda c: float(c["axle_mass_mno_t"]))
            for col in ("bqst_ref_130_kN", "bqst_ref_150_kN"):
                vals = [float(c[col]) for c in cs]
                self.assertEqual(vals, sorted(vals), (axles, col))

    def test_complementary_rows_are_ranked(self):
        for table in ("Table 36", "Table 37"):
            ranks = [int(r["rank"]) for r in rows("complementary_conditions.csv") if r["table"] == table]
            self.assertEqual(ranks, list(range(1, len(ranks) + 1)), table)

    def test_lgv_axle_mass_falls_as_the_speed_rises(self):
        m = [float(r["max_axle_mass_mnd_t"]) for r in rows("lgv_axle_mass.csv")]
        self.assertEqual(m, sorted(m, reverse=True))

    def test_rail_profiles(self):
        r = rows("rail_profiles.csv")
        self.assertEqual((sum(x["rail_type"] == "vignole" for x in r), sum(x["rail_type"] == "dc" for x in r)), (49, 12))
        aliases = [a.strip().lower() for x in r for a in x["aliases"].split("|")]
        self.assertEqual(len(aliases), len(set(aliases)))
        for name in ("30 kg Est", "50E6", "60E1", "36E2", "Midi 38", "30 kg Etat"):  # the profiles of §11
            self.assertIsNotNone(ig.profile(name), name)

    def test_composition_codes(self):
        by = {}
        for r in rows("composition_codes.csv"):
            by.setdefault(r["category"], []).append(r["code"])
        self.assertEqual({k: len(v) for k, v in by.items()}, {"I": 6, "II": 16, "III": 11})


class Examples(unittest.TestCase):
    def test_running_categories(self):
        for e in EXAMPLES["categories"]:
            self.assertEqual(ig.running_category(e["iadm_mm"]), e["category"], e["source"])

    def test_locomotive_classes(self):
        for e in EXAMPLES["loco_classes"]:
            cls, _, how = ig.loco_class(e["axles"], e["axle_mass_t"], e.get("bqst_kN"), e.get("bqst_at_mm"))
            self.assertEqual(cls, e["loco_class"], f"{e['source']}: {how}")

    def test_sleeper_spacing_of_example_1(self):
        self.assertAlmostEqual(ig.sleeper_spacing("BN-JC", 1200, 18), 0.874, places=3)  # "0,87 m"

    def test_worked_examples(self):
        for c in EXAMPLES["cases"]:
            with self.subTest(c["source"]):
                r = ig.evaluate(c["vehicle"], c["track"])
                for k, v in c["expected"].items():
                    self.assertEqual(r.get(k), v, f"{c['source']}: {k}; steps: {r['steps']}")


class Edges(unittest.TestCase):
    loco = {"type": "locomotive", "axles": 4, "axle_mass_t": 18, "max_speed_kmh": 160, "iadm_mm": 150}

    def test_bqst_above_every_class(self):
        self.assertEqual(ig.loco_class(4, 21, 181, 150)[0], None)

    def test_axle_mass_above_the_limit(self):
        self.assertEqual(ig.loco_class(4, 23)[0], None)
        self.assertEqual(ig.loco_class(6, 21.5)[0], None)
        self.assertEqual(ig.loco_class(4, 22.3)[0], "LOC4_22.5")

    def test_ratio_below_the_rows_of_tables_7_to_10(self):
        # 30 kg Etat (113.8 cm3) at 1000 sleepers/km in long welded rail: 114 mm2, Demaux group 1 by Table 2,
        # below the 120-140 mm2 of Tables 7 to 10.
        r = ig.evaluate(self.loco, {"profile": "30 kg Etat", "laying": "LRS", "sleepers_per_km": 1000, "radius_m": 0})
        self.assertEqual((r["demaux_group"], r["ratio_mm2"], r["verdict"]), ("1", 114, "manual"))

    def test_missing_tonnage_takes_the_lower_row(self):
        t = dict(EXAMPLES["cases"][0]["track"]); del t["monthly_freight_tonnage_t"]
        r = ig.evaluate(self.loco, t)
        self.assertEqual((r["verdict"], r["speed_kmh"]), ("compatible_with_restrictions", 40))

    def test_low_tonnage_takes_the_upper_row(self):
        t = dict(EXAMPLES["cases"][0]["track"], monthly_freight_tonnage_t=4000)
        self.assertEqual(ig.evaluate(self.loco, t)["speed_kmh"], 50)

    def test_load_d_needs_the_line_load(self):
        r = ig.evaluate({"type": "wagon", "axle_mass_t": 22, "max_speed_kmh": 100, "iadm_mm": 130},
                        {"rinf_group": "5", "radius_m": 0})
        self.assertEqual((r["verdict"], r["missing"]), ("manual", ["rinf_line_load"]))

    def test_small_radius_rule_of_table_9(self):
        v = {"type": "locomotive", "axles": 4, "axle_mass_t": 22, "max_speed_kmh": 120, "iadm_mm": 150}
        t = {"rinf_group": "3-", "rail_type": "vignole", "radius_m": 250, "prescribed_cant_mm": 100,
             "rinf_cant_deficiency_mm": 150}
        self.assertEqual(ig.evaluate(v, t)["speed_kmh"], 30)

    def test_lgv_axle_mass_over_the_table(self):
        r = ig.evaluate({"type": "multiple unit", "axle_mass_t": 20.5, "max_speed_kmh": 300, "iadm_mm": 165},
                        {"lgv": True, "radius_m": 0})
        self.assertEqual((r["verdict"], r["speed_kmh"]), ("compatible_with_restrictions", 220))
        self.assertTrue(any("SNCF Réseau may set specific conditions (§10)" in n for n in r["notes"]))

    def test_lgv_without_the_design_speed(self):
        r = ig.evaluate({"type": "coach", "axle_mass_t": 16, "iadm_mm": 150}, {"lgv": True, "radius_m": 0})
        self.assertEqual((r["verdict"], r["speed_kmh"]), ("compatible_with_restrictions", 220))
        self.assertIn("max_speed_kmh", r["missing"])

    def test_rail_type_not_needed_where_both_tables_agree(self):
        # Group 3 bas, low aggressivity: Tables 7 and 8 both give Vmax with I max 120 mm.
        r = ig.evaluate(self.loco, {"rinf_group": "3-", "radius_m": None})
        self.assertEqual((r["verdict"], r["max_cant_deficiency_mm"]), ("compatible_with_restrictions", 120))
        self.assertIn("Table 7 (p. 15) and Table 8 (p. 15)", [s["source"] for s in r["steps"]])
        # Group 4 bas, LOC6_21 (high aggressivity): Tables 9 and 10 both give 60 km/h, I max 120 mm.
        v = {"type": "locomotive", "axles": 6, "axle_mass_t": 20.5, "max_speed_kmh": 100, "iadm_mm": 150}
        self.assertEqual(ig.evaluate(v, {"rinf_group": "4-", "radius_m": None})["speed_kmh"], 60)

    def test_rail_type_needed_where_the_tables_differ(self):
        # Group 2, LOC4_20: Vmax and I max 110 mm on Vignole rail (Table 7), forbidden on DC rail (Table 8).
        v = dict(self.loco, axle_mass_t=20)
        r = ig.evaluate(v, {"rinf_group": "2", "radius_m": None})
        self.assertEqual((r["verdict"], r["missing"]), ("manual", ["rail type (from the profile)"]))
        # Group 1, LOC4_17: Tables 7 and 8 both send to Table 36, but Table 36 reads the rail mass, which only the
        # profile gives, so the cell doesn't count as the same.
        r = ig.evaluate(dict(self.loco, axle_mass_t=17), {"rinf_group": "1", "radius_m": None})
        self.assertEqual(r["verdict"], "manual")
        self.assertEqual(ig.evaluate(v, {"rinf_group": "2", "rail_type": "dc", "radius_m": None})["verdict"],
                         "not_compatible")


if __name__ == "__main__":
    unittest.main()
