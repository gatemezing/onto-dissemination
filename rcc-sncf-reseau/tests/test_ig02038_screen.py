"""Tests of scripts/ig02038_screen.py on canned SPARQL rows: no network. Standard library only:

    python3 -m unittest discover -s rcc-sncf-reseau/tests -v
"""
import collections, pathlib, sys, unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import ig02038_screen as sc  # noqa: E402

ERA = "http://data.europa.eu/949/"
VT = ERA + "concepts/vehicle-types/"
CAT = ERA + "concepts/load-capability-line-categories/"


def row(t, p, o, s=""):
    r = {"type": ERA + "vehicleType/" + t, "p": ERA + p, "o": str(o)}
    if s:
        r["set"] = ERA + "vehicleType/parameterSet/" + s
    return r


VEHICLES = [
    # A locomotive with its axle load in working order only, and the cant deficiency of 4.6.1 only.
    row("loco", "vehicleSubCategory", VT + "Locomotive"), row("loco", "maximumDesignSpeed", 140),
    row("loco", "staticAxleLoadWorkingOrder", 22000), row("loco", "assessedCantDeficiency", 150),
    # A wagon whose two parameter sets give two masses: the heavier is kept. 0 mm is "not given".
    row("wagon", "vehicleSubCategory", VT + "FreightWagon"), row("wagon", "maximumDesignSpeed", 100),
    row("wagon", "staticAxleLoadNormalPayload", 20000, "ps-1"), row("wagon", "staticAxleLoadNormalPayload", 22500, "ps-2"),
    row("wagon", "vehicleTypeMaximumCantDeficiency", 0, "ps-1"),
    # A multiple unit, 4.6.4 on a set preferred to 4.6.1 on the type; a speed of 1 km/h is not plausible.
    row("mu", "vehicleSubCategory", VT + "PassengerTrainset"), row("mu", "maximumDesignSpeed", 320),
    row("mu", "maximumDesignSpeed", 1, "ps-1"), row("mu", "staticAxleLoadNormalPayload", 17.5),
    row("mu", "staticAxleLoadExceptionalPayload", 21000), row("mu", "assessedCantDeficiency", 130),
    row("mu", "vehicleTypeMaximumCantDeficiency", 180, "ps-1"),
    # Not covered by IG02038, and a subcategory the mapping doesn't know.
    row("tram", "vehicleSubCategory", VT + "OtherTractionVehicles"),
    row("odd", "vehicleSubCategory", VT + "SomethingNew"),
]

TRACKS = [
    {"track": "t1", "demaux": "5", "lineCategory": CAT + "90", "maxSpeed": "160", "cantDeficiency": "150"},
    {"track": "t2", "demaux": "2", "lineCategory": CAT + "60", "maxSpeed": "100"},
    {"track": "t3", "demaux": "voie locale", "lineCategory": CAT + "90", "maxSpeed": "60"},
    {"track": "t4", "lineCategory": CAT + "90", "maxSpeed": "300", "cantDeficiency": "0"},
    {"track": "t5", "demaux": "4+|5", "lineCategory": CAT + "60 " + CAT + "90", "maxSpeed": "140"},
    {"track": "t6", "demaux": "5", "lineCategory": CAT + "90", "maxSpeed": "200"},
]
LABELS = {CAT + "90": "D4", CAT + "60": "C4"}


def key(name):
    return ERA + "vehicleType/" + name


class Read(unittest.TestCase):
    def test_normalise(self):
        self.assertEqual(sc.normalise("axle_mass_t", "22500"), 22.5)
        self.assertEqual(sc.normalise("axle_mass_t", "17.5"), 17.5)
        self.assertIsNone(sc.normalise("axle_mass_t", "45000"))
        self.assertIsNone(sc.normalise("iadm_mm", "0"))
        self.assertEqual(sc.normalise("iadm_mm", "150"), 150)        # mm, never divided
        self.assertIsNone(sc.normalise("max_speed_kmh", "1"))

    def test_read_types(self):
        types, dropped, conflicts = sc.read_types(VEHICLES)
        loco, wagon, mu = types[key("loco")], types[key("wagon")], types[key("mu")]
        self.assertEqual((loco["type"], loco["axle_mass_t"], loco["axle_mass_from"]), ("locomotive", 22, "working order"))
        self.assertEqual((loco["iadm_mm"], loco["iadm_from"]), (150, "4.6.1"))
        self.assertEqual((wagon["type"], wagon["axle_mass_t"]), ("wagon", 22.5))
        self.assertNotIn("iadm_mm", wagon)
        self.assertEqual((mu["max_speed_kmh"], mu["iadm_mm"], mu["axle_mass_mxd_t"]), (320, 180, 21))
        self.assertNotIn("iadm_from", mu)
        self.assertNotIn("runs_in_mxd", mu)                              # §10's MXD limit is not applied
        self.assertIsNone(types[key("tram")]["type"])
        self.assertEqual(types[key("odd")]["type"], "unmapped")
        self.assertEqual((dict(dropped), conflicts), ({"iadm_mm": 1, "max_speed_kmh": 1}, []))

    def test_read_tracks(self):
        t1, t2, t3, t4, t5, t6 = sc.read_tracks(TRACKS, LABELS)
        self.assertEqual((t1["rinf_group"], t1["rinf_line_load"], t1["lgv"]), ("5", "D4", False))
        self.assertEqual((t2["rinf_group"], t2["rinf_line_load"]), ("2", "C4"))
        self.assertEqual((t3["rinf_demaux"], t3["rinf_group"]), ("voie locale", None))
        self.assertEqual((t4["rinf_group"], t4["lgv"]), (None, True))
        self.assertEqual((t5["rinf_group"], t5["rinf_line_load"]), (None, None))     # several values: not used
        self.assertIsNone(t1["radius_m"])
        self.assertEqual(sc.track_key(t1), sc.track_key(t6))


class Screen(unittest.TestCase):
    def setUp(self):
        self.types = sc.read_types(VEHICLES)[0]
        self.tracks = sc.read_tracks(TRACKS, LABELS)
        self.results = sc.screen(self.types, self.tracks)

    def test_every_track_counted_once(self):
        for t, (counts, _) in self.results.items():
            if self.types[t]["type"] in (None, "unmapped"):
                self.assertEqual(sum(counts.values()), 0)
            else:
                self.assertEqual(sum(counts.values()), len(self.tracks), t)

    def test_locomotive_depends_on_the_axle_count(self):
        # 22 t: LOC4_22 with 4 axles, outside the classes with 6 (§6.7.2: 21 t at most).
        counts, why = self.results[key("loco")]
        self.assertEqual(counts["depends"], 3)                         # t1, t6 (group 5) and t4 (LGV)
        self.assertEqual(why["axle count: compatible / manual"], 3)
        v = sc.verdict(self.types[key("loco")], self.tracks[1])
        self.assertEqual(v[0], "manual")                              # group 2: needs the rail type with 4 axles
        self.assertIn("4 axles: manual (missing: rail type (from the profile))", sc.describe(v[1]))

    def test_wagon_in_load_d(self):
        counts, why = self.results[key("wagon")]
        # Load D: compatible on the D4 tracks with a group and on the LGV (100 km/h), not on C4 (Table 6).
        self.assertEqual(counts, collections.Counter(compatible=3, not_compatible=1, manual=2))
        self.assertEqual(why["missing: iadm_mm, rinf_line_load"], 1)  # t5, two line categories

    def test_fast_multiple_unit_reads_mnd(self):
        counts, _ = self.results[key("mu")]
        r = sc.verdict(self.types[key("mu")], self.tracks[3])[1][0]
        self.assertEqual((r["verdict"], r["speed_kmh"]), ("compatible", 320))
        self.assertEqual(counts["compatible"], 4)                      # groups 5 and 2 (§8, §9), and the LGV

    def test_classification(self):
        self.assertEqual(sc.classification(self.types[key("loco")]),
                         {"category": "II", "class_4_axles": "LOC4_22 high", "class_6_axles": "None"})
        self.assertEqual(sc.classification(self.types[key("wagon")]), {"category": None, "load": "D"})


if __name__ == "__main__":
    unittest.main()
