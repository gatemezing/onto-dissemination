"""Link ERADIS organisations to their current code in ERA's Organisation Codes Register (OCR-KG),
only where there is no doubt. Used by build-eradis-snapshot.py; tested by
scripts/tests/eradis_ocr_match_test.py.

ERADIS-KG and OCR-KG mint different IRIs for the same company and share no link between them, so
the link is made from evidence. An ERADIS organisation gets an OCR code when ALL of the following hold:

1. Evidence. Either:
   a. ERADIS-KG records an organisation code on the organisation (era:organisationCode), and OCR-KG
      holds it as the current code of a body, or as a code revoked from exactly one body (whose current
      code is then the one shown); or
   b. one of the organisation's national registration or VAT numbers (gr:legalNumber, gr:vatID),
      normalised, is a registration or VAT number of exactly one OCR body in the same country. A number
      two OCR bodies share (one company with two codes) links neither. Numbers with fewer than six
      characters, fewer than five digits, or of one or two repeated characters are ignored.
   Either way the body's code must be current: OCR-KG keeps a revoked code as the body's
   era:organisationCode when the body has no other (6 bodies on 2026-12-05, e.g. P0EL), and records
   some revocations as "----" without the code; a body with either gets no link.
2. Same country: the organisation's site country (ERADIS) is the body's address country (OCR).
3. The names agree: after legal forms (GmbH, S.A., sp. z o.o., …) and an ERADIS site qualifier in
   brackets are removed, one name's words contain the other's, or they share a distinctive word (three
   letters or more, not a generic railway, business or country word). Every name the ERADIS
   organisation carries, and the OCR name and acronym, are tried.
   This rejects shared numbers that are not the same company (German register numbers, for one, are
   only unique per court).
4. One answer: all the evidence that passes 2 and 3 points at the same code. Recorded code (a) and
   shared number (b) pointing at two different bodies link neither.

A company renamed since (DB Netz AG, now DB InfraGO AG) fails rule 3 and gets no code: rather none
than a wrong one.
"""
import re, unicodedata

LEGAL_FORMS = set("""
ab ad ag akciova akcyjna anonima anonyme aps as asbl bv bvba co company corp cv dd doo ead eood estatal
ev ek felelossegu gmbh inc kft kg kgaa korlatolt limitada limited llc lda ltd ltda mbh mercantil
mukodo nv nyrt odpowiedzialnoscia ograniczona ohg oy oyj plc reszvenytarsasag rt sa sae sarl sas sau
se sl slu snc societe sociedad spa spol spolecnost spolka sprl srl sro tarsasag ug uab vzw zartkoruen
zrt zoo
the of and und et y e di de des du la le les el der die das van von a o s r l p u z d k i n v b c
""".split())
GENERIC = set("""
rail rails railway railways bahn bahnen train trains transport transports transportes trasporti
transportation services service systems system group holding international europe european technik
technology technologies engineering ingenieria construction constructions construcciones
cargo infra infrastructure maintenance mantenimiento solutions industries
industry industri
kolej koleje kolejowe kolejowa zeleznice zeleznicni zeleznicna zeleznicka ferrovie ferroviaria
ferroviarie ferrovia ferroviario ferrocarril ferrocarriles ferroviaire chemins fer spoorwegen spoor
jernbane jernbanen jarnvag jarnvagar rautatie rautatiet vasut vasuti dzelzcels gelezinkelis caile ferate
eisenbahn eisenbahnen verkehr verkehrs personenverkehr guterverkehr kozlekedesi port ports porto puerto
hafen ministry ministerium miniszterium ministere ministerio
austria osterreich belgie belgium belgique bulgaria croatia hrvatska cyprus czech czechia ceska cesko
denmark danmark estonia eesti finland suomi france germany deutschland greece hellas hellenic hungary
magyar ireland italia italy latvia latvija lithuania lietuva luxembourg malta netherlands nederland
holland norway norge poland polska polski portugal romania slovakia slovensko slovenia slovenija spain
espana sweden sverige switzerland schweiz suisse svizzera swiss united kingdom britain british iberica
scandinavia nordic baltic
""".split())


def _ascii(s):
    return unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()


def name_words(name):
    """The words of a name that say which company it is: no legal form, no site in brackets."""
    s = re.sub(r"\([^)]*\)", " ", _ascii(name))
    return {w for w in re.split(r"[^a-z0-9]+", s) if w and w not in LEGAL_FORMS}


def names_agree(eradis_names, ocr_names):
    """True when one of the ERADIS names (a name or a list of them) agrees with one of the OCR names."""
    if isinstance(eradis_names, str):
        eradis_names = [eradis_names]
    return any(_agree(n, ocr_names) for n in eradis_names)


def _agree(eradis_name, ocr_names):
    a = name_words(eradis_name)
    if not a:
        return False
    distinctive = {w for w in a if len(w) >= 3 and w not in GENERIC and not w.isdigit()}
    for n in ocr_names:
        b = name_words(n)
        if not b:
            continue
        if a <= b or b <= a:
            return True
        if distinctive & {w for w in b if len(w) >= 3 and w not in GENERIC and not w.isdigit()}:
            return True
    return False


def norm_number(s):
    """A registration or VAT number without spaces, punctuation or its VAT country prefix."""
    s = re.sub(r"[^A-Z0-9]", "", _ascii(s).upper())
    return s[2:] if re.match(r"^[A-Z]{2}\d", s) else s


def usable_number(n):
    return len(n) >= 6 and sum(c.isdigit() for c in n) >= 5 and len(set(n)) > 2


def split(v):
    return [x for x in (v or "").split("|") if x.strip()]


class OcrIndex:
    """OCR-KG bodies, by current code, by revoked code and by (country, normalised number).
    `bodies`: dicts with code, name, nick, country (ISO alpha-3), vat, legal, revoked ('|'-joined)."""

    def __init__(self, bodies):
        self.by_code = {b["code"]: b for b in bodies}
        self.revoked, self.by_number = {}, {}
        for b in bodies:
            for r in split(b.get("revoked")):
                if not re.fullmatch(r"-+", r):
                    self.revoked.setdefault(r, set()).add(b["code"])
            for v in split(b.get("vat")) + split(b.get("legal")):
                n = norm_number(v)
                if usable_number(n):
                    self.by_number.setdefault((b.get("country") or "", n), set()).add(b["code"])

    def status(self, code):
        """'current', or why the body's code may not be: OCR-KG lists it as revoked from the body
        itself, or records a revocation without saying which code ("----")."""
        revs = split(self.by_code[code].get("revoked"))
        if code in revs:
            return "code revoked"
        if any(re.fullmatch(r"-+", r) for r in revs):
            return "revocation of an unrecorded code"
        return "current"

    def match(self, names, country, numbers, codes):
        """(code, basis) for one ERADIS organisation, or (None, reason). `names`: its name, or all its
        names. basis: 'code' (ERADIS records it), 'revoked' (ERADIS records a code OCR has revoked from
        this body), 'number' (same number)."""
        if not country:
            return None, "no country"
        found = {}                                   # code -> basis, evidence that passes rules 2 and 3
        rejected = []
        def consider(code, basis):
            b = self.by_code[code]
            status = self.status(code)
            if status != "current":
                rejected.append(status)
            elif (b.get("country") or "") != country:
                rejected.append("country")
            elif not names_agree(names, [b.get("name") or "", b.get("nick") or ""]):
                rejected.append("name")
            else:
                found.setdefault(code, basis)
        for c in codes:
            if c in self.by_code:
                consider(c, "code")
            elif len(self.revoked.get(c, ())) == 1:
                consider(next(iter(self.revoked[c])), "revoked")
            elif c in self.revoked:
                rejected.append("revoked code held by several OCR bodies")
        by_number = set()
        for v in numbers:
            n = norm_number(v)
            if usable_number(n):
                by_number |= self.by_number.get((country, n), set())
        if len(by_number) == 1:
            consider(next(iter(by_number)), "number")
        elif len(by_number) > 1:
            rejected.append("number shared by several OCR bodies")
        if len(found) == 1:
            return next(iter(found.items()))
        if len(found) > 1:
            return None, "conflicting evidence"
        return None, (rejected[0] if rejected else "no evidence")
