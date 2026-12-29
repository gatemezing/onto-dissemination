#!/usr/bin/env python3
"""Prepare the OSS JSON exports for the RML mapping: add keys, split one text field, drop personal data.

RMLMapper 8.1 cannot link a nested JSON item to its parent: JSONPath has no parent step, a function
sees only the first value of a multi-valued reference, a join on a multi-valued key matches only when
it holds one value, and RML logical views (RML-LV) are not implemented. So this script copies each
parent's key into its nested items, and the mapping reads the parent from there. It adds only fields
whose name starts with "_", and changes no source value:

  _key           an item's own IRI key: its OSS GUID without braces, in lower case
                 (for a body, its code: see body_code)
  _application   the key of the application the item belongs to
  _variant       the key of the variant, type or version entry (variantsTypesList) it belongs to
  _typeId        that entry's ERATV type ID
  _vat           a body's VAT number without spaces, in upper case; absent when OSS has a placeholder
  _ocrCode       a body's OCR-KG organisation code, found by its VAT number in mapping/lookups/organisations.csv
  _body          a body's IRI, in OCR-KG's pattern: body/organisation/{code} for a body OCR-KG has, else
                 body/organisation/oss/{code} (see body_code)
  _roleIRI       the IRI of the body's role in the application, in OCR-KG's pattern:
                 {body base}organisationRole/{code}/{role}; _holderRole: the same for an authorisation holder
  _siteIRI, _addressIRI
                 its site and address, always under oss/ (the application's statement, never OCR-KG's own
                 site/{code}): body/organisation/oss/site/{address id} and oss/address/{address id}, the id of
                 the OSS address record without braces, in lower case. Without an id, or when an id names two
                 different addresses in the run (a warning on stderr), {code} instead, with -2, -3 for the
                 body's second and third different address in the run
  _document      the key of the file attached to an evidence slot, when there is one
  _codedRestrictions
                 the codedRestrictions summary split into one item per code (see split_coded)
  _bodies        a copy of every body record of the application, each with _role (Applicant, Holder,
                 NOBO, DEBO or AB: the local names of ERA's organisation-roles concepts), so that one
                 set of triples maps covers them all (RMLMapper's JSONPath has no deep scan with a filter)
  _authorisations
                 one item per EIN of a list record: the authorisation's IRI, the EIN, the issue date,
                 and the record's applicationType and issuingAuthority, which its joins need

It also removes the fields the mapping does not publish because they hold personal data (contact
persons, contact details, free text that contains e-mail addresses, the names of ERA staff), and the
billing information, so that no later step can publish them by mistake.

Usage: prepare_input.py [--list FILE ...] [--details FILE ...] [--out DIR] [--run DIR]
Defaults: the two sample files in jsonsampleformapping/, output in build/. It also writes build/inputs.json: the
files it read and the run folder they are mapped to (--run, default output), which tests/validate.py checks.
A details file may hold one application (an object) or several (an array); list files are merged.
"""
from __future__ import annotations

import argparse
import csv
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent.parent
SAMPLES = HERE / "jsonsampleformapping"

# Removed before mapping: personal data, and the billing data the mapping excludes (see README, section 5).
DETAILS_DROP = ("contactPerson", "financialContactPerson", "billingInformation")
BODY_DROP = ("contactDetails", "additionalInfo")
LIST_DROP = ("assessor", "projectManager", "assuror", "decisionMaker")
BODY_LISTS = {"notifiedBodies": "NOBO", "designatedBodies": "DEBO", "assessmentBodies": "AB"}
VAT_PLACEHOLDERS = {"", "N/A", "NA", "-", "NONE", "TOBEPROVIDED", "NOTAVAILABLE"}

AUTHORISATION = "http://data.europa.eu/949/oss/authorisation/"
ORGANISATION = "http://data.europa.eu/949/body/organisation/"       # OCR-KG's bodies
OSS_ORGANISATION = ORGANISATION + "oss/"                            # bodies OCR-KG does not have, and every site
OCR_LOOKUP = HERE / "mapping" / "lookups" / "organisations.csv"   # VAT number -> OCR-KG code (refresh_lookups.py)
EIN = re.compile(r"^[A-Z]{2}\d{10}$")   # country, document type, year, number

CODE = r"\d+(?:\.\d+)+"
LINE = re.compile(rf"^\s*({CODE})\s+([^:]+?):\s+(.+?)\s*$")   # "  2.5.1 Class B signalling system:  2.5.154 LZB (…)"
VALUE = re.compile(rf"^({CODE})\s+(.+)$")                     # "2.5.154 LZB (…)": a value that carries its own code


def key(guid):
    """'{00000000-0000-4000-8000-00000000000A}' -> '00000000-0000-4000-8000-00000000000a'."""
    return guid.strip().strip("{}").lower() if isinstance(guid, str) and guid.strip() else None


def vat(value):
    v = re.sub(r"\s", "", value or "").upper()
    return None if v in VAT_PLACEHOLDERS else v


def ocr_codes() -> dict:
    """VAT number -> OCR-KG organisation code, as refresh_lookups.py writes it (one code per VAT number)."""
    with OCR_LOOKUP.open(encoding="utf-8") as f:
        return {r["vat"]: r["organisationCode"] for r in csv.DictReader(f)}


OCR = ocr_codes()


def body_code(body: dict) -> tuple[str, bool]:
    """One IRI per organisation, whatever role it plays, and whether OCR-KG has it. A body whose VAT number
    OCR-KG holds gets its OCR-KG organisation code. Otherwise: a notified body by its NANDO number (nb-…),
    else by VAT number (vat-…), so that the applicant and the type holder are one body when they are one
    company, else by the GUID of its OSS record (guid-…)."""
    if body.get("_vat") in OCR:
        return OCR[body["_vat"]], True
    if (body.get("bodyId") or "").strip():
        return "nb-" + body["bodyId"].strip(), False
    if body.get("_vat"):
        return "vat-" + re.sub(r"[^A-Z0-9]", "", body["_vat"]), False
    return "guid-" + (key(body.get("id")) or "unknown"), False


def role_iri(body: dict, role: str) -> str:
    """{base}organisationRole/{code}/{role local name}, under the body's own base. OCR-KG's own roles are
    {code}_{role}; the slash keeps the roles this mapping mints apart from them."""
    base = ORGANISATION if body.get("_ocrCode") else OSS_ORGANISATION
    return f"{base}organisationRole/{body['_key']}/{role}"


def prepare_body(body, parent: dict) -> None:
    if not isinstance(body, dict):
        return
    for k in BODY_DROP:
        body.pop(k, None)
    body.update(parent)
    v = vat(body.get("vatNumber"))
    if v:
        body["_vat"] = v
    code, in_ocr = body_code(body)
    body["_key"] = code
    if in_ocr:
        body["_ocrCode"] = code
    body["_body"] = (ORGANISATION if in_ocr else OSS_ORGANISATION) + code


ADDRESS_IDS: dict[str, tuple] = {}   # OSS address id -> the address it names, to check it names one in the run
SITES: dict[str, list] = {}          # body code -> its addresses without a usable id, in the order met (fallback)


def site_key(body: dict) -> str | None:
    """The key of a body's site and address: the OSS address record's id when it names one address in the run,
    else the body's code, with -2, -3 for its second and third different address. None without an address."""
    a = body.get("address")
    if not isinstance(a, dict):
        return None
    norm = tuple(" ".join(str(a.get(k) or "").split()).lower() for k in ("street", "postalCode", "city", "code"))
    if not any(norm):
        return None
    k = key(a.get("id"))
    if k and ADDRESS_IDS.setdefault(k, norm) == norm:
        return k
    if k:
        print(f"warning: address id {k} names two different addresses; numbered by body instead", file=sys.stderr)
    seen = SITES.setdefault(body["_key"], [])
    if norm not in seen:
        seen.append(norm)
    n = seen.index(norm) + 1
    return body["_key"] + ("" if n == 1 else f"-{n}")


def with_role(body: dict, role: str) -> dict:
    """The copy of a body in _bodies: its role, the role's IRI, and its site and address IRIs."""
    out = dict(body, _role=role, _roleIRI=role_iri(body, role))
    site = site_key(body)
    if site is not None:
        out["_siteIRI"] = f"{OSS_ORGANISATION}site/{site}"
        out["_addressIRI"] = f"{OSS_ORGANISATION}address/{site}"
    return out


def split_coded(text, variant) -> list:
    """Split the coded-restrictions summary into items {group, label, code, value, key}.

    A line names a group of the ERA list of harmonised and national restriction codes, then the value.
    When the value starts with its own code ("2.2.4 Gauge 1435") that code is the key; otherwise
    ("1.1 ...: 140", "2.1 ...: G2") the key is group=value, since the value is what is coded. Lines
    without a value (the headings) are skipped."""
    items = []
    for line in (text or "").splitlines():
        m = LINE.match(line)
        if not m:
            continue
        group, label, value = m.groups()
        own = VALUE.match(value)
        code, val = (own.group(1), own.group(2)) if own else (group, value)
        items.append({"group": group, "label": label, "code": code, "value": val,
                      "key": code if own else f"{group}={value}", "_variant": variant})
    return items


def prepare_application(app: dict) -> dict:
    app_key = key(app.get("id"))
    app["_key"] = app_key
    for k in DETAILS_DROP:
        app.pop(k, None)
    bodies = []
    if isinstance(app.get("applicantBody"), dict):
        prepare_body(app["applicantBody"], {"_application": app_key})
        bodies.append(with_role(app["applicantBody"], "Applicant"))
    for name, role in BODY_LISTS.items():
        for body in app.get(name) or []:
            prepare_body(body, {"_application": app_key})
            bodies.append(with_role(body, role))
    for variant in app.get("variantsTypesList") or []:
        v_key = key(variant.get("id"))
        variant["_key"] = v_key
        variant["_application"] = app_key
        parent = {"_application": app_key, "_variant": v_key, "_typeId": variant.get("typeId")}
        if isinstance(variant.get("authorisationHolder"), dict):
            prepare_body(variant["authorisationHolder"], parent)
            variant["authorisationHolder"]["_holderRole"] = role_iri(variant["authorisationHolder"], "Holder")
            bodies.append(with_role(variant["authorisationHolder"], "Holder"))
        for item in variant.get("vehiclesToAuthorise") or []:
            item.update(parent)
        for item in variant.get("msMappings") or []:
            item.update(parent)
        for slot in variant.get("agencyMappings") or []:
            for value in slot.get("values") or []:
                value.update(parent)
                doc = key((value.get("document") or {}).get("id"))
                if doc:
                    value["_document"] = doc
        variant["_codedRestrictions"] = split_coded(variant.get("codedRestrictions"), v_key)
    app["_bodies"] = bodies
    return app


def authorisations(rec: dict) -> list:
    """The authorisations a list record names, one per EIN. The issue date is the decision date's day as OSS
    writes it (UTC)."""
    issued = (rec.get("decisionDate") or "")[:10]
    out = []
    for ein in rec.get("ein") or []:
        e = re.sub(r"\s", "", ein or "").upper()
        if not EIN.match(e) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", issued):
            print(f"warning: no authorisation IRI for EIN {ein!r}, decision date {rec.get('decisionDate')!r}", file=sys.stderr)
            continue
        out.append({"iri": AUTHORISATION + e,
                    "ein": e, "issued": issued,
                    "applicationType": rec.get("applicationType"), "issuingAuthority": rec.get("issuingAuthority")})
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--list", nargs="*", type=pathlib.Path, default=[SAMPLES / "VAApplicationsList-sample.json"])
    ap.add_argument("--details", nargs="*", type=pathlib.Path, default=[SAMPLES / "VAApplicationDetails-sample.json"])
    ap.add_argument("--out", type=pathlib.Path, default=HERE / "build")
    ap.add_argument("--run", default="output", help="the run folder the output goes to, relative to json-oss-mapping/")
    args = ap.parse_args()

    records = []
    for f in args.list:
        data = json.loads(f.read_text(encoding="utf-8"))
        for rec in data.get("applicationListDTO") or []:
            for k in LIST_DROP:
                rec.pop(k, None)
            rec["_key"] = key(rec.get("id"))
            rec["_authorisations"] = authorisations(rec)
            records.append(rec)
    apps = []
    for f in args.details:
        data = json.loads(f.read_text(encoding="utf-8"))
        apps += [prepare_application(a) for a in (data if isinstance(data, list) else [data])]

    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "applications-list.json").write_text(
        json.dumps({"applicationListDTO": records}, ensure_ascii=False, indent=1), encoding="utf-8")
    (args.out / "applications-details.json").write_text(
        json.dumps({"applications": apps}, ensure_ascii=False, indent=1), encoding="utf-8")
    rel = lambda f: str(f.resolve().relative_to(HERE)) if f.resolve().is_relative_to(HERE) else str(f.resolve())
    (args.out / "inputs.json").write_text(json.dumps({"run": args.run, "list": [rel(f) for f in args.list],
                                                     "details": [rel(f) for f in args.details]}, indent=1), encoding="utf-8")
    print(f"{len(records)} list record(s), {len(apps)} application(s) -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
