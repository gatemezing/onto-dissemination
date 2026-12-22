"""Tests of rules/ig02037/ and scripts/ig02037.py against IG02037 (v02, 1 February 2022).

    python3 -m unittest discover -s rcc-sncf-reseau/tests -v
"""
import json, pathlib, sys, unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import ig02037 as ig  # noqa: E402

R = ig.rules()
EX = json.loads((ig.RULES / "examples.json").read_text(encoding="utf-8"))


def verdict(vehicle, track, check):
    return {c["check"]: c for c in ig.evaluate(vehicle, track)["checks"]}[check]


class Tables(unittest.TestCase):
    def test_five_checks_each_cited(self):
        self.assertEqual(list(R.checks), ["5.1", "6.1", "6.2", "7.1", "7.2"])
        for c in R.checks.values():
            self.assertRegex(c["source"], r"§\d")
            self.assertTrue(c["remedy"])

    def test_route_values_are_rinf_concepts(self):
        for r in R.route_values:
            self.assertIn(r["check"], R.checks)
            if r["check"] != "5.1":
                self.assertTrue(r["value"].startswith("http://data.europa.eu/949/concepts/"), r["value"])
        self.assertEqual(R.check_concept["6.2"], ig.SPECIFIC + "FR_TC_100")
        self.assertEqual(R.check_concept["6.1"], ig.SPECIFIC + "FR_TC_140")
        self.assertEqual(R.check_concept["7.1"], ig.SPECIFIC + "FR_AC_110")
        self.assertEqual({v.rsplit("/", 1)[-1] for v in R.eddy_meaning}, {"10", "20", "30", "40", "50"})

    def test_parameters(self):
        self.assertEqual(R.impedance_limit, 0.3)
        self.assertEqual(R.presumed_after, 2004)
        self.assertEqual(R.design["coils"]["min"], "8")
        self.assertEqual((R.design["coil_current"]["min"], R.design["coil_current"]["max"]), ("20", "95"))
        for name in R.params:
            self.assertTrue(name.isascii(), name)

    def test_source(self):
        self.assertEqual(R.source["version_date"], "2022-02-01")
        self.assertEqual(len(R.source["sha256"]), 64)


class Examples(unittest.TestCase):
    def test_rfn_express(self):
        out = ig.evaluate(EX["rfn_express"]["vehicle"], EX["study_line"]["track"])
        by = {c["check"]: c for c in out["checks"]}
        for e in EX["expected"]:
            self.assertEqual(by[e["check"]]["verdict"], e["verdict"], e)

    def test_train_impedance(self):
        imp = EX["impedance"]
        self.assertAlmostEqual(ig.train_impedance(imp["units_ohm"]), imp["train_ohm"], places=3)
        r = verdict({"impedance_50hz_ohm": imp["units_ohm"]}, {"specific_checks": ["FR_TC_100"]}, "6.2")
        self.assertEqual(r["verdict"], imp["verdict_on_50hz_track_circuits"])


class Impedance(unittest.TestCase):
    def test_eratv_formats(self):
        cases = {"0,98 for 50HZ": (0.98, 50), "000000.980000 Ohm per 000050.000000 Hz": (0.98, 50),
                 "0.628": (0.628, None), "1,25 Ohm for 50Hz": (1.25, 50), "1.3 Ohm for 75 Hz": (1.3, 75),
                 "3,6 Ohms for 50Hz": (3.6, 50), "0,6 ohm per 50 Hz": (0.6, 50), 2.5: (2.5, None)}
        for text, want in cases.items():
            self.assertEqual(ig.parse_impedance(text), want, text)

    def test_placeholders_are_unusable(self):
        for text in ("0.0", "000000.000000 Ohm per 000000.000000 Hz", "No information", "Not applicable",
                     "no panthograph", None, 0):
            self.assertIsNone(ig.parse_impedance(text), text)

    def test_four_units_below_limit(self):
        # four units of 0.9 Ω are each above the limit, but the train is 0.225 Ω
        r = verdict({"impedance_50hz_ohm": [0.9] * 4}, {"specific_checks": ["FR_TC_100"]}, "6.2")
        self.assertEqual(r["verdict"], "not_compatible")

    def test_other_frequency_is_manual(self):
        r = verdict({"impedance_50hz_ohm": "1.3 Ohm for 75 Hz"}, {"specific_checks": ["FR_TC_100"]}, "6.2")
        self.assertEqual(r["verdict"], "manual")

    def test_presumption_after_2004(self):
        self.assertEqual(verdict({"first_authorised_year": 2005}, {"specific_checks": ["FR_TC_100"]}, "6.2")["verdict"],
                         "compatible")
        self.assertEqual(verdict({"first_authorised_year": 2004}, {"specific_checks": ["FR_TC_100"]}, "6.2")["verdict"],
                         "manual")
        # the presumption is for one vehicle, not a train of several units
        self.assertEqual(verdict({"first_authorised_year": 2010, "units": 3}, {"specific_checks": ["FR_TC_100"]},
                                 "6.2")["verdict"], "manual")


class Checks(unittest.TestCase):
    def test_5_1(self):
        y = {"detection_limitation": True}
        self.assertEqual(verdict({"series_family": "AGC"}, y, "5.1")["verdict"], "not_compatible")
        self.assertEqual(verdict({"series_family": "AGC"}, {"detection_limitation": False}, "5.1")["verdict"], "compatible")
        self.assertEqual(verdict({"series_family": ""}, y, "5.1")["verdict"], "compatible")
        self.assertEqual(verdict({"type_name": "X73500 ATER"}, y, "5.1")["verdict"], "not_compatible")
        self.assertEqual(verdict({"type_name": "AGC Batterie B82500-BE"}, y, "5.1")["verdict"], "not_compatible")
        self.assertEqual(verdict({"type_name": "Z50000 7caisses"}, y, "5.1")["verdict"], "compatible")
        self.assertEqual(verdict({}, y, "5.1")["verdict"], "manual")
        self.assertIn("confirm", verdict({"type_name": "REGIOLIS"}, y, "5.1")["reason"])

    def test_6_1(self):
        dc = {"specific_checks": [ig.SPECIFIC + "FR_TC_140"]}
        self.assertEqual(verdict({"powered_train_line": True}, dc, "6.1")["verdict"], "compatible_with_conditions")
        self.assertEqual(verdict({"powered_train_line": False}, dc, "6.1")["verdict"], "compatible")
        self.assertEqual(verdict({}, dc, "6.1")["verdict"], "manual")
        self.assertEqual(verdict({}, {"specific_checks": []}, "6.1")["verdict"], "compatible")

    def test_7_1(self):
        zp = {"specific_checks": ["FR_AC_110"]}
        no = {"zp30_compatible_by_authorisation": False, "conforms_era_ertms_033281_v2": False,
              "non_electric_traction": False}
        self.assertEqual(verdict(no, zp, "7.1")["verdict"], "not_compatible")
        self.assertEqual(verdict({**no, "conforms_era_ertms_033281_v2": True}, zp, "7.1")["verdict"], "compatible")
        self.assertEqual(verdict({**no, "non_electric_traction": True, "wheels_to_era_ertms_033281": True}, zp,
                                 "7.1")["verdict"], "compatible")
        self.assertEqual(verdict({"zp30_compatible_by_authorisation": False}, zp, "7.1")["verdict"], "manual")

    def test_7_2(self):
        good = {"coils": 8, "coil_spacing": 180, "brake_length": 1508, "coil_width": 130, "coil_current": [20, 95]}
        v = {"eddy_current_brake": True, "eddy_current_brake_design": good}
        self.assertEqual(verdict(v, {"eddy_current_braking": "50"}, "7.2")["verdict"], "not_compatible")
        self.assertEqual(verdict(v, {"eddy_current_braking": "20"}, "7.2")["verdict"], "compatible_with_conditions")
        other = {**v, "eddy_current_brake_design": {**good, "coils": 6}}
        self.assertEqual(verdict(other, {"eddy_current_braking": "20"}, "7.2")["verdict"], "manual")
        self.assertEqual(verdict({"eddy_current_brake": True}, {"eddy_current_braking": "20"}, "7.2")["verdict"], "manual")
        self.assertEqual(verdict(v, {"lgv": False}, "7.2")["verdict"], "not_compatible")
        self.assertEqual(verdict(v, {"eddy_current_braking": "10"}, "7.2")["verdict"], "manual")
        self.assertEqual(verdict({"eddy_current_brake": False}, {"eddy_current_braking": "50"}, "7.2")["verdict"],
                         "compatible")

    def test_other_specific_checks_are_manual(self):
        out = ig.evaluate({}, {"specific_checks": ["FR_TC_120"]})
        self.assertEqual([c["verdict"] for c in out["checks"] if c["check"] == "other"], ["manual"])

    def test_worst_verdict(self):
        out = ig.evaluate({"series_family": "AGC", "eddy_current_brake": False, "powered_train_line": False},
                          {"detection_limitation": True, "specific_checks": []})
        self.assertEqual(out["verdict"], "not_compatible")


if __name__ == "__main__":
    unittest.main()
