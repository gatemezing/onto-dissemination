"""Tests of rules/ig02042/ and scripts/ig02042.py against IG02042 (v02, 11 October 2021).

    python3 -m unittest discover -s rcc-sncf-reseau/tests -v
"""
import json, pathlib, sys, unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import ig02042 as ig  # noqa: E402

R = ig.rules()
CASES = json.loads((ig.RULES / "examples.json").read_text(encoding="utf-8"))["cases"]
D4 = {"line_category": "D4", "max_speed_kmh": 160, "exception_km": []}
C4 = {**D4, "line_category": "C4"}
LGV = {**D4, "max_speed_kmh": 320}
BB = {"kind": "locomotive", "bogies": "BB", "pmax_mvd_t": 20, "a": 2.4, "b": 2.4, "c": 8, "max_speed_kmh": 160}
TGV = {"kind": "multiple unit", "bogies": "AB", "pmax_mnd_t": 17, "pmax_mxd_t": 18, "a": 3.0, "b": 2, "c": 15.7,
       "db": 6.8, "dc": 18.7, "max_speed_kmh": 320}


class Tables(unittest.TestCase):
    def test_every_row_cites_the_document(self):
        for r in R.levels:
            self.assertRegex(r["source"], r"§9\.\d\.\d p\.\d+")

    def test_levels_widen(self):
        """A vehicle that meets a level's load limits meets the next level's (§7.2 p.9)."""
        by = {}
        for r in R.levels:
            by.setdefault((r["vehicle_kind"], r["bogies"], r["variant"]), []).append(r)
        for rows in by.values():
            for lo, hi in zip(rows, rows[1:]):
                self.assertLess(int(lo["level"]), int(hi["level"]))
                for k in ("pmax_mvd_t", "pmax_mnd_t", "pmax_mxd_t"):
                    if lo[k]:
                        self.assertLessEqual(float(lo[k]), float(hi[k]))

    def test_every_level_has_conditions_never_looser_when_higher(self):
        for line in ("C4", "D4"):
            for cls in ("VOIT", "LOC", "AUTOM", "WAG"):
                for load in (("empty", "A", "B", "C", "D") if cls == "WAG" else ("",)):
                    v = [R.ceilings[cls, n, load, line]["ceiling_kmh"] for n in (1, 2, 3)]
                    v = [0 if x == "forbidden" else float(x) for x in v]
                    self.assertEqual(v, sorted(v, reverse=True), (cls, load, line))

    def test_no_level_1_for_loc_cc_and_autom_sa(self):
        have = {(r["class"], b, r["level"]) for r in R.levels for b in r["bogies"].split("|")}
        self.assertNotIn(("LOC", "CC", "1"), have)
        self.assertNotIn(("AUTOM", "SA", "1"), have)


class Examples(unittest.TestCase):
    def test_worked_examples(self):
        for e in CASES:
            cl = ig.classify(e["vehicle"])
            self.assertEqual(cl["label"], e["expected"]["label"], e["source"])
            if "load_category" in e["expected"]:
                self.assertEqual(cl["load_category"], e["expected"]["load_category"])
            for line in ("C4", "D4"):
                want = e["expected"][line]
                r = ig.evaluate(e["vehicle"], {"line_category": line, "max_speed_kmh": 160, "exception_km": [12.3]})
                if want == "forbidden":
                    self.assertEqual(r["verdict"], "not_compatible", e["source"])
                else:
                    self.assertEqual((r["ceiling_kmh"], r.get("exception_index")), (want["ceiling"], want["exception"]),
                                     (e["source"], line))


class Classification(unittest.TestCase):
    def test_tolerance_is_3_percent(self):
        self.assertEqual(ig.classify({**BB, "pmax_mvd_t": 20.6})["label"], "LOC_1")
        self.assertEqual(ig.classify({**BB, "pmax_mvd_t": 20.61})["label"], "LOC_2")
        self.assertEqual(ig.classify({**BB, "pmax_mvd_t": 23.2})["status"], "not_classable")

    def test_every_value_counts(self):
        self.assertEqual(ig.classify({**BB, "a": [2.4, 3.1]})["status"], "not_classable")

    def test_second_geometry_of_loc_bb(self):
        self.assertEqual(ig.classify({**BB, "a": 3.0, "b": 1.9, "c": 5.9})["label"], "LOC_1")
        self.assertEqual(ig.classify({**BB, "a": 3.0, "b": 1.9, "c": 5.0})["status"], "not_classable")

    def test_missing_inputs(self):
        r = ig.classify({k: v for k, v in BB.items() if k != "c"})
        self.assertEqual((r["status"], r["missing"]), ("manual", ["c"]))
        r = ig.classify({"kind": "locomotive", "bogies": "BB", "pmax_mvd_t": 25})   # no level fits whatever a, b, c are
        self.assertEqual(r["status"], "not_classable")

    def test_unknown_bogies_lists_the_possible_classes(self):
        r = ig.classify({k: v for k, v in BB.items() if k != "bogies"})
        self.assertEqual((r["status"], r["possible"]), ("manual", {"SA": "LOC_1", "BB": "LOC_1"}))

    def test_special_vehicles(self):
        self.assertEqual([ig.special_load_category(p) for p in (16.48, 16.5, 20.7, 22.6, 22.65)], ["A", "B", "D", "D", None])

    def test_autom_dimensions(self):
        end, mid = {"a": 2.6, "b": 2.0, "c": 14}, {"a": 2.6, "b": 2.2, "c": 14}
        db, dc = ig.autom_dimensions("BB", [end, mid, mid, end])
        self.assertEqual([round(x, 3) for x in db], [6.8, 7.0, 6.8])
        self.assertEqual([round(x, 3) for x in dc], [23.6, 23.6])
        db, dc = ig.autom_dimensions("AB", [end, mid, mid, end])
        self.assertEqual(([round(x, 3) for x in db], [round(x, 3) for x in dc]), ([6.8], [20.1, 16.6]))
        db, dc = ig.autom_dimensions("SA", [end, mid, mid, end])
        self.assertEqual(([round(x, 3) for x in db], [round(x, 3) for x in dc]), ([5.5], [16.2, 14]))


class Conditions(unittest.TestCase):
    def test_line_speed_only_for_autom_1_on_lgv(self):
        self.assertEqual(ig.evaluate(TGV, LGV)["speed_kmh"], 320)
        self.assertEqual(ig.evaluate(TGV, {**LGV, "max_speed_kmh": 220})["speed_kmh"], 200)
        self.assertEqual(ig.evaluate({**TGV, "a": 2.7}, LGV)["speed_kmh"], 200)

    def test_exceptions(self):
        self.assertEqual(ig.evaluate(BB, D4)["verdict"], "compatible")
        r = ig.evaluate(BB, {**D4, "exception_km": [4.5, 1.2]})
        self.assertEqual((r["verdict"], r["exception_index"], r["exception_km"]), ("compatible_with_conditions", "ME120", [1.2, 4.5]))
        self.assertEqual(ig.evaluate(BB, {"line_category": "D4", "max_speed_kmh": 160})["missing"], ["exception_km"])

    def test_loc_3_not_on_c4(self):
        heavy = {**BB, "pmax_mvd_t": 22.5}
        self.assertEqual(ig.evaluate(heavy, C4)["verdict"], "not_compatible")
        self.assertEqual(ig.evaluate(heavy, D4)["verdict"], "compatible")

    def test_line_category(self):
        iri = "http://data.europa.eu/949/concepts/load-capability-line-categories/90"
        self.assertEqual(ig.evaluate(BB, {**D4, "line_category": iri})["verdict"], "compatible")
        self.assertEqual(ig.evaluate(BB, {**D4, "line_category": "E5"})["verdict"], "manual")
        self.assertEqual(ig.evaluate(BB, {**D4, "line_category": None})["missing"], ["line_category"])

    def test_en15528_fallback(self):
        odd = {**BB, "a": 3.5}
        self.assertEqual(ig.evaluate(odd, D4)["missing"], ["en15528_category"])
        r = ig.evaluate({**odd, "en15528_category": "D2"}, D4)
        self.assertEqual((r["verdict"], r["speed_kmh"], r["composition_index"]), ("compatible_with_conditions", 80, "MA80"))
        self.assertEqual(ig.evaluate({**odd, "en15528_category": "D2"}, C4)["verdict"], "not_compatible")
        self.assertEqual(ig.evaluate({**odd, "en15528_category": "E5"}, D4)["verdict"], "not_compatible")

    def test_train_takes_the_strictest(self):
        """§7.3.2's own example: LOC_1 with VOIT_1 runs as ME120."""
        coach = {"kind": "coach", "bogies": "BB", "pmax_mnd_t": 12, "pmax_mxd_t": 14, "a": 2.5, "b": 2, "c": 19,
                 "max_speed_kmh": 200}
        r = ig.evaluate_train([BB, coach, coach], {**D4, "exception_km": [1]})
        self.assertEqual((r["exception_index"], r["speed_kmh"]), ("ME120", 160))
        self.assertEqual(ig.evaluate_train([{**BB, "pmax_mvd_t": 22.5}, coach], C4)["verdict"], "not_compatible")


if __name__ == "__main__":
    unittest.main()
