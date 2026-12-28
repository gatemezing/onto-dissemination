"""Tests for the proposed D1 comparisons and their evaluator.

Run: python3 -m unittest discover -s rcc-sncf-reseau/tests
Needs rdflib; the SHACL test also needs pyshacl and is skipped without it.
"""
import json
import sys
import unittest
from pathlib import Path

import rdflib
from rdflib.namespace import RDF

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import d1_compare as d1  # noqa: E402

FOLDER = HERE.parent / "proposals" / "d1-comparisons"
RCC = rdflib.Namespace("http://data.europa.eu/dy6/def/rcc/")
G = "http://data.europa.eu/949/concepts/gaugings/"
T = "http://data.europa.eu/949/concepts/temperature-ranges/"
LC = "http://data.europa.eu/949/concepts/load-capability-line-categories/"
ERA = "http://data.europa.eu/949/"

RULES = d1.Rules()


def check(name, route, vehicle):
    c = next(c for c in RULES.comparisons if c["id"] == name)
    return d1.evaluate_one(RULES, c, route, vehicle)["result"]


class Files(unittest.TestCase):
    def test_turtle_parses(self):
        for f in ("vocabulary.ttl", "comparisons.ttl", "acceptance.ttl", "shapes.ttl", "ontology-annotations.ttl"):
            self.assertGreater(len(rdflib.Graph().parse(FOLDER / f)), 0, f)

    def test_shacl_conforms(self):
        try:
            import pyshacl
        except ImportError:
            self.skipTest("pyshacl not installed")
        data = rdflib.Graph()
        for f in ("vocabulary.ttl", "comparisons.ttl", "acceptance.ttl", "ontology-annotations.ttl"):
            data.parse(FOLDER / f)
        ok, _, text = pyshacl.validate(data, shacl_graph=rdflib.Graph().parse(FOLDER / "shapes.ttl"),
                                       inference="none", advanced=True)
        self.assertTrue(ok, text)

    def test_shacl_rejects_malformed_comparisons(self):
        """Each SHACL-SPARQL constraint fires on a comparison that breaks it."""
        try:
            import pyshacl
        except ImportError:
            self.skipTest("pyshacl not installed")
        bad = """
        @prefix rcc: <http://data.europa.eu/dy6/def/rcc/> .
        @prefix rccop: <http://data.europa.eu/dy6/id/concepts/rcc-comparison-operators/> .
        @prefix rccres: <http://data.europa.eu/dy6/id/concepts/rcc-results/> .
        @prefix era: <http://data.europa.eu/949/> .
        @prefix skos: <http://www.w3.org/2004/02/skos/core#> .
        @prefix ex: <http://example.org/> .
        ex:table-without-outcome a rcc:Comparison ; rcc:operator rccop:outcome-table .
        ex:outcome-without-table a rcc:Comparison ; rcc:operator rccop:lookup ;
            rcc:outcome [ rcc:routeValue era:x ; rcc:result rccres:compatible ] .
        ex:path-not-ending-at-parameter a rcc:Comparison ; rcc:operator rccop:vehicle-le-route ;
            rcc:routeParameter era:a ; rcc:routePath ( era:b era:c ) .
        ex:dimension-on-numbers a rcc:Comparison ; rcc:operator rccop:vehicle-le-route ; rcc:dimension ex:d .
        ex:d a skos:Collection .
        """
        data = rdflib.Graph().parse(data=bad, format="turtle")
        _, report, _ = pyshacl.validate(data, shacl_graph=rdflib.Graph().parse(FOLDER / "shapes.ttl"),
                                        inference="none", advanced=True)
        SH = rdflib.Namespace("http://www.w3.org/ns/shacl#")
        flagged = {(str(report.value(r, SH.focusNode)).rsplit("/", 1)[-1], str(report.value(r, SH.resultMessage)))
                   for r in report.subjects(SH.resultMessage, None)}
        for focus, words in (("table-without-outcome", "outcome-table"), ("outcome-without-table", "outcome-table"),
                             ("path-not-ending-at-parameter", "route path"), ("dimension-on-numbers", "dimension")):
            self.assertTrue(any(f == focus and words in m for f, m in flagged), f"{focus} is not flagged")

    def test_vocabulary_declares_what_it_reuses(self):
        """No owl:imports, and every external class or property a file uses is declared in that file. With the
        rcc: terms of vocabulary.ttl, each file is then in OWL 2 DL."""
        OWL = rdflib.OWL
        builtin = (str(RDF), str(rdflib.RDFS), str(OWL), str(rdflib.XSD))
        for name in ("vocabulary.ttl", "comparisons.ttl", "acceptance.ttl", "ontology-annotations.ttl"):
            g = rdflib.Graph().parse(FOLDER / name)
            self.assertFalse(list(g.objects(None, OWL.imports)), name)
            declared = {s for t in (OWL.Class, OWL.ObjectProperty, OWL.DatatypeProperty, OWL.AnnotationProperty)
                        for s in g.subjects(RDF.type, t)}
            used = {p for p in g.predicates()} | set(g.objects(None, RDF.type)) | \
                   {o for p in (rdflib.RDFS.domain, rdflib.RDFS.range) for o in g.objects(None, p)}
            missing = {str(x) for x in used if isinstance(x, rdflib.URIRef) and not str(x).startswith(builtin)
                       and not str(x).startswith(str(RCC)) and x not in declared}
            self.assertEqual(set(), missing, name)

    def test_annotations_match_comparisons(self):
        comp = rdflib.Graph().parse(FOLDER / "comparisons.ttl")
        ann = rdflib.Graph().parse(FOLDER / "ontology-annotations.ttl")
        expected = {(p, c) for c in comp.subjects(RDF.type, RCC.Comparison)
                    for p in list(comp.objects(c, RCC.routeParameter)) + list(comp.objects(c, RCC.vehicleParameter))}
        self.assertEqual(expected, set(ann.subject_objects(RCC.hasComparison)))

    def test_every_operator_is_implemented(self):
        used = {c["operator"] for c in RULES.comparisons}
        for c in RULES.comparisons:
            r = d1.evaluate_one(RULES, c, {c["route"]: ["x"]}, {c["vehicle"]: ["x"]})
            self.assertNotIn("not implemented", r["why"], c["id"])
        self.assertEqual(len(used), 12)


class Acceptance(unittest.TestCase):
    def test_closed_under_transitivity(self):
        acc = RULES.accepts
        for a, b in acc:
            for c, d in acc:
                if b == c:
                    self.assertIn((a, d), acc, f"{a} accepts {b} accepts {d}")

    def test_no_cycle(self):
        for a, b in RULES.accepts:
            self.assertNotIn((b, a), RULES.accepts)

    def test_temperature_ranges_contain(self):
        ranges = {"10": (-25, 40), "20": (-40, 35), "30": (-25, 45), "40": (-40, 50)}
        for a, (alo, ahi) in ranges.items():
            for b, (blo, bhi) in ranges.items():
                if a != b:
                    self.assertEqual((T + a, T + b) in RULES.accepts, alo <= blo and ahi >= bhi, (a, b))

    def test_line_categories_dominate(self):
        cats = {"10": (16, 5.0), "20": (18, 5.0), "30": (18, 6.4), "40": (20, 6.4), "50": (20, 7.2),
                "60": (20, 8.0), "70": (22.5, 6.4), "80": (22.5, 7.2), "90": (22.5, 8.0),
                "110": (25, 8.0), "120": (25, 8.8)}
        for a, (aa, am) in cats.items():
            for b, (ba, bm) in cats.items():
                if a != b:
                    self.assertEqual((LC + a, LC + b) in RULES.accepts, aa >= ba and am >= bm, (a, b))


class Operators(unittest.TestCase):
    def test_gauging_nests(self):
        self.assertEqual(check("gauging", {ERA + "gaugingProfile": [G + "70"]}, {ERA + "gaugingProfile": [G + "40"]}), "compatible")
        self.assertEqual(check("gauging", {ERA + "gaugingProfile": [G + "40"]}, {ERA + "gaugingProfile": [G + "30"]}), "not_compatible")

    def test_gauging_unknown_order_is_manual(self):
        de1 = G + "190"
        self.assertEqual(check("gauging", {ERA + "gaugingProfile": [de1]}, {ERA + "gaugingProfile": [de1 + "x"]}), "manual")

    def test_gauging_dimensions_apart(self):
        # A route profile for low obstacles does not clear a high-obstacle profile.
        self.assertEqual(check("gauging", {ERA + "gaugingProfile": [G + "350"]}, {ERA + "gaugingProfile": [G + "40"]}), "manual")

    def test_numbers(self):
        r = ERA + "minimumHorizontalRadius"
        self.assertEqual(check("minimum-horizontal-radius", {r: [150.0]}, {r: [96.0]}), "compatible")
        self.assertEqual(check("minimum-horizontal-radius", {r: [80.0]}, {r: [96.0]}), "not_compatible")
        h = ERA + "maximumContactWireHeight"
        self.assertEqual(check("maximum-contact-wire-height", {h: [6.2]}, {h: [6.0]}), "not_compatible")

    def test_mapping_axle_counters(self):
        p = ERA + "trainDetectionSystemType"
        tds = ERA + "concepts/train-detection/"
        self.assertEqual(check("train-detection-system-type", {p: [tds + "20"]}, {p: [tds + "eratv/axle-counters"]}), "compatible")

    def test_vehicle_exemption(self):
        p = ERA + "energySupplySystem"
        ess = ERA + "concepts/energy-supply-systems/"
        self.assertEqual(check("energy-supply-system", {p: [ess + "DC30"]}, {p: [ess + "AC10"]}), "not_compatible")
        self.assertEqual(check("energy-supply-system", {p: [ess + "DC30"]}, {p: [ess + "eratv/autonomous"]}), "compatible")

    def test_booleans_and_tables(self):
        g5 = ERA + "usesGroup555"
        self.assertEqual(check("gsmr-group-555", {g5: [True]}, {g5: [False]}), "not_compatible")
        self.assertEqual(check("gsmr-group-555", {g5: [False]}, {g5: [False]}), "not_applicable")
        ecb, has = ERA + "eddyCurrentBraking", ERA + "hasEddyCurrentBrake"
        c = ERA + "concepts/eddy-current-braking/"
        self.assertEqual(check("eddy-current-brake", {ecb: [c + "50"]}, {has: [True]}), "not_compatible")
        self.assertEqual(check("eddy-current-brake", {ecb: [c + "20"]}, {has: [True]}), "compatible_with_conditions")
        self.assertEqual(check("eddy-current-brake", {ecb: [c + "50"]}, {has: [False]}), "not_applicable")

    def test_fire_category(self):
        rf, vf = ERA + "rollingStockFireCategory", ERA + "fireSafetyCategory"
        f = ERA + "concepts/rolling-stock-fire/"
        self.assertEqual(check("fire-category", {rf: [f + "10"]}, {vf: [f + "eratv/B"]}), "compatible")
        self.assertEqual(check("fire-category", {rf: [f + "20"]}, {vf: [f + "eratv/A"]}), "not_compatible")
        self.assertEqual(check("fire-category", {rf: [f + "30"]}, {vf: [f + "eratv/A"]}), "not_applicable")


class WorkedExample(unittest.TestCase):
    def test_regiolis_on_le_quesnoy(self):
        doc = json.loads((FOLDER / "worked-example.json").read_text(encoding="utf-8"))
        _, values = d1.configuration(doc["vehicle"], doc["set"])
        result = d1.evaluate(RULES, doc["track"]["values"], values)
        by = {c["comparison"]: c["result"] for c in result["checks"]}
        self.assertEqual(result["verdict"], "not_compatible")
        self.assertEqual([k for k, v in by.items() if v == "not_compatible"], ["train-detection-system-type"])
        for name in ("gauging", "energy-supply-system", "temperature-range", "contact-strip-material",
                     "maximum-contact-wire-height", "minimum-contact-wire-height", "minimum-horizontal-radius",
                     "nominal-track-gauge", "protection-legacy-system", "rail-inclination"):
            self.assertEqual(by[name], "compatible", name)
        self.assertEqual(by["maximum-speed"], "limit")


if __name__ == "__main__":
    unittest.main()
