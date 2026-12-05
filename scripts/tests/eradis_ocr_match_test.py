#!/usr/bin/env python3
"""Tests of the link from ERADIS organisations to OCR codes (scripts/eradis_ocr_match.py): the rule on
made-up bodies, each case one way a link could go wrong, then the organisations of the shipped snapshot
(scripts/assets/era-eradis-snapshot.json.gz) that the rule was measured on, on 2026-12-05.

Run:  python3 scripts/tests/eradis_ocr_match_test.py
"""
import gzip, json, pathlib, sys, unittest

SCRIPTS = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRIPTS))
from eradis_ocr_match import OcrIndex, names_agree, norm_number, usable_number  # noqa: E402


def body(code, name, country, vat="", legal="", revoked="", nick=""):
    return {"code": code, "name": name, "nick": nick, "country": country, "vat": vat, "legal": legal, "revoked": revoked}


OCR = OcrIndex([
    body("ILBM", "PORR S.A.", "POL", legal="0000026184"),
    body("3329", "Siemens Mobilty GmbH", "DEU", legal="237219"),
    body("P0EL", "Siemens Mobility GmbH", "DEU", revoked="P0EL"),                  # its own code revoked
    body("1181", "ÖBB-Personenverkehr AG", "AUT", revoked="----"),                 # a code revoked, which one unknown
    body("5239", "ALSTOM Transportation Germany GmbH", "DEU", revoked="P0EF"),      # P0EF was its earlier code
    body("C22W", "AB LTG Infra", "LTU", legal="305202934"),                         # one company, two codes
    body("CAI5", "LTG Infra", "LTU", legal="305202934"),
    body("4215", "voestalpine Track Solutions Königsborn GmbH", "DEU", legal="HRB 47110"),
    body("G8OD", "Intersys Srl", "ITA"),
    body("JKH4", "railways", "ITA", legal="IT01234567890"),
    body("0080", "DB InfraGO Aktiengesellschaft", "DEU", vat="DE199861757"),
    body("1174", "SJ AB", "SWE", legal="5568908218"),
    body("0083", "Rete Ferroviaria Italiana", "ITA", legal="01585570581", nick="RFI"),
    body("7WME", "Molinari Rail AG", "AUT", legal="FN258664p"),
    body("AAAA", "Alpha Rail GmbH", "DEU", legal="HRB 99999"),
    body("BBBB", "Alpha Rail Service GmbH", "DEU", legal="HRB 12345"),
])


class Rule(unittest.TestCase):
    def test_recorded_current_code(self):
        self.assertEqual(OCR.match("Porr S.A.", "POL", [], ["ILBM"]), ("ILBM", "code"))

    def test_same_number(self):
        self.assertEqual(OCR.match("Porr S.A.", "POL", ["0000026184"], []), ("ILBM", "number"))

    def test_number_spelled_differently(self):
        self.assertEqual(OCR.match("Molinari Rail GmbH", "AUT", ["FN 258664 p"], []), ("7WME", "number"))

    def test_other_country(self):
        self.assertEqual(OCR.match("Porr S.A.", "AUT", ["0000026184"], ["ILBM"])[0], None)

    def test_no_country(self):
        self.assertEqual(OCR.match("Porr S.A.", "", ["0000026184"], ["ILBM"]), (None, "no country"))

    def test_number_shared_by_two_codes(self):
        self.assertEqual(OCR.match("AB LTG Infra", "LTU", ["305202934"], []), (None, "number shared by several OCR bodies"))

    def test_same_number_other_company(self):
        # register numbers are unique per court only: the names must agree
        self.assertEqual(OCR.match("Bustec Infosysteme GmbH", "DEU", ["HRB 47110"], []), (None, "name"))

    def test_renamed_company_gets_none(self):
        self.assertEqual(OCR.match("DB Netz AG, Köln", "DEU", ["DE199861757"], []), (None, "name"))

    def test_own_code_revoked(self):
        self.assertEqual(OCR.match("Siemens Mobility GmbH (Nürnberg)", "DEU", [], ["P0EL"]), (None, "code revoked"))

    def test_unrecorded_revocation(self):
        self.assertEqual(OCR.match("ÖBB-Personenverkehr AG", "AUT", [], ["1181"]), (None, "revocation of an unrecorded code"))

    def test_revoked_code_leads_to_current(self):
        self.assertEqual(OCR.match("Alstom Transportation Germany GmbH (Hennigsdorf)", "DEU", [], ["P0EF"]), ("5239", "revoked"))

    def test_recorded_code_wins_over_a_number_whose_name_differs(self):
        self.assertEqual(OCR.match("INTERSYS s.r.l.", "ITA", ["01234567890"], ["G8OD"]), ("G8OD", "code"))

    def test_conflicting_evidence(self):
        self.assertEqual(OCR.match("Alpha Rail GmbH", "DEU", ["HRB 12345"], ["AAAA"]), (None, "conflicting evidence"))

    def test_unknown_code_and_no_number(self):
        self.assertEqual(OCR.match("Bayerische Regiobahn GmbH", "DEU", [], ["QEQM"]), (None, "no evidence"))

    def test_short_identical_names(self):
        self.assertEqual(OCR.match("SJ AB", "SWE", ["556890-8218"], []), ("1174", "number"))

    def test_acronym(self):
        self.assertEqual(OCR.match("RFI S.p.A.", "ITA", ["01585570581"], []), ("0083", "number"))


class Pieces(unittest.TestCase):
    def test_norm_number(self):
        self.assertEqual(norm_number("DE 244 904 697"), "244904697")
        self.assertEqual(norm_number("CHE-116.287.061"), "CHE116287061")
        self.assertEqual(norm_number("KRS 0000080749"), "KRS0000080749")

    def test_unusable_numbers(self):
        for n in ("0", "Tobeprovided", "000000", "N/A", "12345"):
            self.assertFalse(usable_number(norm_number(n)), n)

    def test_names(self):
        self.assertTrue(names_agree("T-CZ, a.s. (Pardubice)", ["T-CZ, a.s."]))
        self.assertTrue(names_agree("Ansaldo STS Sweden", ["Hitachi Rail STS Sweden AB"]))
        self.assertFalse(names_agree("France Rail Industry", ["Saarstahl Rail"]))
        self.assertFalse(names_agree("INTERSYS s.r.l.", ["railways"]))
        self.assertFalse(names_agree("Kelox Railway Switzerland GmbH", ["Satys Interiours Railway Switzerland GmbH"]))


class ShippedSnapshot(unittest.TestCase):
    """The organisations the rule was checked on, as the shipped snapshot links them. By URI key: the
    name the snapshot shows is one of the organisation's names, and may change from one build to the next."""

    @classmethod
    def setUpClass(cls):
        snap = json.loads(gzip.decompress((SCRIPTS / "assets" / "era-eradis-snapshot.json.gz").read_bytes()))
        cls.orgs = snap["orgs"]
        cls.by_key = {o[4]: o for o in cls.orgs}

    def ocr(self, key):
        o = self.by_key.get(key)
        self.assertIsNotNone(o, f"{key} is not in the snapshot")
        return o[5][0] if len(o) > 5 else None

    def test_linked(self):
        self.assertEqual(self.ocr("PL-org-2390"), "ILBM")         # Porr S.A.: code recorded in ERADIS
        self.assertEqual(self.ocr("AT-org-3614"), "5313")         # ÖBB-Produktion: number; its recorded LXQE is no OCR code
        self.assertEqual(self.ocr("IT-org-2018"), "G8OD")         # INTERSYS: code; the number leads to "railways"
        self.assertEqual(self.ocr("DE-org-5139"), "5255")         # Bayerische Regiobahn: its recorded QEQM was revoked

    def test_not_linked(self):
        self.assertIsNone(self.ocr("DE-org-1823"))                # DB Netz AG, Köln: renamed DB InfraGO
        self.assertIsNone(self.ocr("DE-doc-org-61883"))           # Siemens Mobility GmbH, Nürnberg: P0EL revoked
        self.assertIsNone(self.ocr("LT-org-4201"))                # AB LTG Infra: number of two codes
        self.assertIsNone(self.ocr("DE-org-3630"))                # Bustec Infosysteme: number of another company

    def test_shape(self):
        linked = [o for o in self.orgs if len(o) > 5]
        self.assertGreater(len(linked), 150)
        for o in linked:
            self.assertEqual(len(o), 6)
            code, name, basis = o[5]
            self.assertTrue(code and name)
            self.assertIn(basis, ("c", "r", "n"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
