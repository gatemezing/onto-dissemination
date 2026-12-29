#!/usr/bin/env python3
"""Prepare the OSS JSON exports for the RML mapping: add keys, split one text field, drop personal data.

RMLMapper 8.1 cannot link a nested JSON item to its parent: JSONPath has no parent step, a function
sees only the first value of a multi-valued reference, a join on a multi-valued key matches only when
it holds one value, and RML logical views (RML-LV) are not implemented. So this script copies each
parent's key into its nested items, and the mapping reads the parent from there. It adds only fields
whose name starts with "_", and changes no source value:

  _key           an item's own IRI key: its OSS GUID without braces, in lower case
                 (for a body: see body_key)
  _application   the key of the application the item belongs to
  _variant       the key of the variant, type or version entry (variantsTypesList) it belongs to
  _typeId        that entry's ERATV type ID
  _site          the key of a body's address, used for its org:Site and locn:Address
  _vat           a body's VAT number without spaces, in upper case; absent when OSS has a placeholder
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


def body_key(body: dict) -> str:
    """One IRI per organisation, whatever role it plays: a notified body by its NANDO number, else by VAT
    number (so the applicant and the type holder are one body when they are one company), else by the
    GUID of its OSS record."""
    if (body.get("bodyId") or "").strip():
        return "nb-" + body["bodyId"].strip()
    if body.get("_vat"):
        return "vat-" + re.sub(r"[^A-Z0-9]", "", body["_vat"])
    return "oss-" + (key(body.get("id")) or "unknown")


def prepare_body(body, parent: dict) -> None:
    if not isinstance(body, dict):
        return
    for k in BODY_DROP:
        body.pop(k, None)
    body.update(parent)
    v = vat(body.get("vatNumber"))
    if v:
        body["_vat"] = v
    body["_key"] = body_key(body)
    if isinstance(body.get("address"), dict) and key(body["address"].get("id")):
        body["_site"] = key(body["address"]["id"])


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
        bodies.append(dict(app["applicantBody"], _role="Applicant"))
    for name, role in BODY_LISTS.items():
        for body in app.get(name) or []:
            prepare_body(body, {"_application": app_key})
            bodies.append(dict(body, _role=role))
    for variant in app.get("variantsTypesList") or []:
        v_key = key(variant.get("id"))
        variant["_key"] = v_key
        variant["_application"] = app_key
        parent = {"_application": app_key, "_variant": v_key, "_typeId": variant.get("typeId")}
        if isinstance(variant.get("authorisationHolder"), dict):
            prepare_body(variant["authorisationHolder"], parent)
            bodies.append(dict(variant["authorisationHolder"], _role="Holder"))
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
