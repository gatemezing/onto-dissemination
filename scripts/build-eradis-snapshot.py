#!/usr/bin/env python3
"""Build the ERADIS snapshot that era-eradis-explorer.html searches.

The explorer searches this snapshot offline and can send the same search live
to the dev endpoint (graph.dev.data.test-era.europa.eu), which is open for
anonymous reads and answers browsers on any origin again since November 2026
(it asked for a login from 2026-10-12, and sent no CORS headers before that;
the production repository still asks for one). The snapshot keeps the page
working whenever the endpoint doesn't, and it is produced by the very queries
in eradis/snapshot-*.rq - so the snapshot and a live answer come from the same
SPARQL.

Deliberately NOT in the snapshot: signatory names (personal data - the
explorer only searches them live), contact details, and the unpublished
submissions in the draft graph.

Organisations get their current code in ERA's Organisation Codes Register
(OCR-KG, read from production) where the link is beyond doubt - the rule is in
scripts/eradis_ocr_match.py.

Usage:  python3 scripts/build-eradis-snapshot.py [--endpoint URL] [--lex-endpoint URL] [--ocr-endpoint URL]
Writes: scripts/assets/era-eradis-snapshot.json.gz      declarations + shared tables
        scripts/assets/era-eradis-certificates.json.gz  NoBo certificates
        (era:CertificationLevelDocument), loaded by the page on demand and
        indexing into the shared organisation / TSI / directive tables
"""
import argparse, collections, csv, datetime, gzip, io, json, pathlib, re, sys, urllib.parse, urllib.request

from eradis_ocr_match import OcrIndex

ROOT = pathlib.Path(__file__).resolve().parent.parent
QUERIES = ROOT / "eradis"
OUT = ROOT / "scripts" / "assets" / "era-eradis-snapshot.json.gz"
OUT_CERTS = ROOT / "scripts" / "assets" / "era-eradis-certificates.json.gz"

README = ROOT / "README.md"


def stamp_readme(key, text):
    """Write `text` between the <!-- extract:KEY --> markers of the README's
    "Data snapshots" table, so the date shown there is the date of the file
    that was just written."""
    readme = README.read_text(encoding="utf-8")
    pattern = re.compile(r"(<!-- extract:" + key + r" -->).*?(<!-- /extract:" + key + r" -->)")
    if not pattern.search(readme):
        sys.exit("README.md has no <!-- extract:" + key + " --> marker")
    README.write_text(pattern.sub(lambda m: m.group(1) + text + m.group(2), readme, count=1), encoding="utf-8")
DEFAULT_ENDPOINT = "https://graph.dev.data.test-era.europa.eu/repositories/ERADIS-KG"
DEFAULT_LEX = "https://graph.dev.data.test-era.europa.eu/repositories/era-lex"
DEFAULT_OCR = "https://graph.data.era.europa.eu/repositories/OCR-KG"

ERA = "http://data.europa.eu/949/"
COUNTRY = "http://publications.europa.eu/resource/authority/country/"
ORG_BASE = ERA + "body/organisation/eradis/"
REQ = ERA + "legislation/requirements/"
CELEX = "http://publications.europa.eu/resource/celex/"
SUBSYSTEM_SCHEME = ERA + "concepts/subsystems/"

TYPES = {  # dct:type concepts carry no prefLabel in ERADIS-KG
    ERA + "concepts/ecd-types/ECDoV": ("V", "EC declaration of verification (subsystem)"),
    ERA + "concepts/ecd-types/ECDoC": ("C", "EC declaration of conformity (interoperability constituent)"),
    ERA + "concepts/ecd-types/ECDoSU": ("S", "EC declaration of suitability for use"),
}
STATES = {  # evidence-document-states concepts carry no prefLabel either
    ERA + "concepts/evidence-document-states/inForce": "In force",
    ERA + "concepts/evidence-document-states/amended": "Amended",
    ERA + "concepts/evidence-document-states/revoked": "Revoked",
    ERA + "concepts/evidence-document-states/suspended": "Suspended",
}

# "Type of subsystem" is not a property in ERADIS-KG. It is derived from the
# base TSIs a declaration cites, whose titles name their scope. Each TSI title is
# first classified into a TSI family (order matters: telematics-for-freight
# must be tested before freight wagons), and the family is then mapped onto the
# subsystems of Directive (EU) 2016/797 Annex II. The PRM and SRT TSIs apply
# across several subsystems, so they name none - they stay searchable through
# the "To TSIs" field.
TSI_FAMILIES = [
    ("CCS", r"control-command and signal"),
    ("TAF", r"telematics applications for freight"),
    ("TAP", r"telematics applications for passenger"),
    ("WAG", r"freight wagons"),
    ("NOI", r"noise"),
    ("LOC", r"locomotives and passenger|rolling stock.{0,3}sub-?system of the trans-european high-speed"),
    ("INF", r"infrastructure"),
    ("ENE", r"energy"),
    ("SRT", r"safety in railway tunnels"),
    ("PRM", r"reduced mobility|disabilities"),
    ("OPE", r"operation and traffic management|traffic operation and management"),
]
SUBSYSTEMS = [  # (key, label, TSI families)
    ("INF", "Infrastructure", {"INF"}),
    ("ENE", "Energy", {"ENE"}),
    ("CCS", "Control-command and signalling", {"CCS"}),
    ("RST", "Rolling stock", {"LOC", "WAG", "NOI"}),
    ("OPE", "Operation and traffic management", {"OPE"}),
    ("TEL", "Telematics applications", {"TAF", "TAP"}),
]
SUBSYSTEM_OF_FAMILY = {f: k for k, _, fams in SUBSYSTEMS for f in fams}
# Certificates record their subsystem (dct:subject) since the November 2026
# reload, in a finer scheme than Annex II; mapped onto the same keys.
# Maintenance has no key here (no certificate names it).
SUBSYSTEM_OF_CONCEPT = {
    "Infrastructure": "INF", "Energy": "ENE",
    "OnboardControlCommandSignalling": "CCS", "TracksideControlCommandSignalling": "CCS",
    "RollingStock": "RST", "LocomotivePassengerRollingStock": "RST", "FreightWagon": "RST",
    "OperationTrafficManagement": "OPE", "TelematicsApplications": "TEL",
}
AMENDING = re.compile(r"\b(amending|correcting|modifying)\b", re.I)
ELI = "http://data.europa.eu/eli/"
EEA_TREATY = "http://publications.europa.eu/resource/authority/treaty/EEA"


def run(endpoint, name, values=None):
    query = (QUERIES / name).read_text()
    if values is not None:
        query = query.replace("##VALUES##", " ".join(f"<{v}>" for v in values))
    req = urllib.request.Request(endpoint, data=urllib.parse.urlencode({"query": query}).encode(),
                                 headers={"Accept": "text/csv"})
    with urllib.request.urlopen(req, timeout=180) as r:
        rows = list(csv.DictReader(io.TextIOWrapper(r, encoding="utf-8")))
    print(f"  {name}: {len(rows):,} rows", file=sys.stderr)
    return rows


# An act is identified by "year/number" ("2013/321", "2016/797"), whatever
# form ERADIS-KG cites it in. Declarations cite acts by key
# (…/requirements/reg-2013-321, dir-402-2013 = Regulation 402/2013). Since the
# November 2026 reload certificates cite them by path
# (…/requirements/reg/2013/321[/2019-06-16]/WAG[/3]), by CELEX number
# (…/celex/32019R0776), or only in a skos:note when era-lex lacks the act. The
# explorer's SPARQL reduces all of them the same way, with REPLACE.
CELEX_TYPE = {"R": "reg", "L": "dir", "D": "dec"}


def compare_coverage(path, key, records):
    """ERA reloads ERADIS-KG without notice, and a renamed property silently
    empties a field: no error, just fewer values (after the reload found on
    2026-12-05: no declaration-certificate links and no validity windows).
    Compare each field with the snapshot about to be replaced, and warn about
    any that lost more than a tenth of its records. compact() drops empty
    values, so a record carries a field when it has the key."""
    if not path.exists():
        return
    def coverage(recs):
        count = {}
        for rec in recs:
            for k in rec:
                count[k] = count.get(k, 0) + 1
        return count
    before, after = coverage(json.loads(gzip.decompress(path.read_bytes()))[key]), coverage(records)
    for k in sorted(before):
        if after.get(k, 0) < 0.9 * before[k]:
            print(f"WARNING: field {k!r} of the {key}: {before[k]:,} records carried it, now {after.get(k, 0):,}. "
                  "Has ERA changed the model? See eradis/README.md", file=sys.stderr)


def check_applicant_roles(decls, orgs):
    """The applicant and the authorised representative have traded places once
    already (dct:creator was the applicant until a reload after 2026-11-19, and is
    the representative since), and nothing in the graph's structure tells which
    is which. The Document ID embeds the applicant's national registration number
    (CC/number/year/sequence). Where only one of the two organisations records
    that number, it should mostly be the applicant (2026-12-05: applicant 93,
    representative 39; 4 and 64 with the roles read the old way); warn when it
    is not."""
    def holds(o, number):
        return o is not None and number in re.sub(r"[^0-9a-z]", "", (orgs[o][2] or "").lower())
    applicant = representative = 0
    for d in decls:
        parts = d["id"].split("/")
        number = parts[1].lstrip("0").lower() if len(parts) == 4 else ""
        if "r" not in d or len(number) < 4:
            continue
        a, r = holds(d.get("a"), number), holds(d["r"], number)
        applicant += a and not r
        representative += r and not a
    print(f"  Document ID registration number held by the applicant only: {applicant:,}, "
          f"by the authorised representative only: {representative:,}", file=sys.stderr)
    if representative > applicant:
        print("WARNING: the authorised representative holds the Document ID's registration number more often than "
              "the applicant. Has ERA swapped dct:creator and dct:contributor again? See eradis/README.md", file=sys.stderr)


def link_ocr(orgs, id_rows, ocr_rows, path):
    """Give each organisation its current OCR code where the link is beyond
    doubt (scripts/eradis_ocr_match.py): org[5] = [code, OCR name, basis],
    basis c (ERADIS records the code), r (ERADIS records a code OCR has revoked
    from the body) or n (same registration or VAT number). Prints why the others
    got none, and warns when far fewer organisations are linked than in the
    snapshot about to be replaced (an OCR-KG or ERADIS-KG reload)."""
    if len(ocr_rows) < 5000:
        print(f"WARNING: OCR-KG returned {len(ocr_rows):,} organisation codes (5,678 on 2026-12-05): "
              "no organisation gets an OCR code. Is the endpoint answering in full?", file=sys.stderr)
        return
    index = OcrIndex(ocr_rows)
    row_of = {r["org"][len(ORG_BASE):] if r["org"].startswith(ORG_BASE) else r["org"]: r for r in id_rows}
    basis_letter = {"code": "c", "revoked": "r", "number": "n"}
    linked, unlinked = collections.Counter(), collections.Counter()
    for o in orgs:
        r = row_of.get(o[4])
        if r is None:   # neither a code nor a number: nothing to link on
            unlinked["no evidence"] += 1
            continue
        names = [n for n in (r.get("names") or "").split("|") if n] or [o[0]]
        code, why = index.match(names, o[1], (r.get("registration") or "").split("|"), [c for c in (r.get("orgCode") or "").split("|") if c])
        if code:
            o.append([code, index.by_code[code]["name"], basis_letter[why]])
            linked[why] += 1
        else:
            unlinked[why] += 1
    total = sum(linked.values())
    print(f"  OCR codes: {total:,} of {len(orgs):,} organisations ({linked['code']:,} code recorded in ERADIS, "
          f"{linked['revoked']:,} revoked code recorded, {linked['number']:,} same number); none for "
          + ", ".join(f"{n:,} {w}" for w, n in unlinked.most_common()), file=sys.stderr)
    if path.exists():
        before = sum(1 for o in json.loads(gzip.decompress(path.read_bytes()))["orgs"] if len(o) > 5)
        if total < 0.9 * before:
            print(f"WARNING: {before:,} organisations had an OCR code in the snapshot about to be replaced, now {total:,}. "
                  "Has ERA reloaded OCR-KG or ERADIS-KG? See eradis/README.md", file=sys.stderr)


def act_of_key(key):
    """('2013/321', 'reg') for reg-2013-321 or reg/2013/321[/…]; None otherwise."""
    m = re.match(r"([a-z_]+)-(\d+)-(\d+)$", key)
    if m:
        t, a, b = m.groups()
        year, num = (a, b) if int(a) > 1900 else (b, a)
        return f"{year}/{int(num)}", t
    m = re.match(r"([a-z_]+)/(\d{4})/(\d+)(?:/|$)", key)
    return (f"{m.group(2)}/{int(m.group(3))}", m.group(1)) if m else None


def act_of_celex(code):
    """('2019/776', 'reg') for 32019R0776."""
    m = re.match(r"3(\d{4})([A-Z])0*(\d+)$", code)
    return (f"{m.group(1)}/{m.group(3)}", CELEX_TYPE.get(m.group(2), "reg")) if m else None


LEX_NOTE = re.compile(r"\((3\d{4}[A-Z]\d+)\)\s*$")


CERT_NUMBER = re.compile(r"\d{4}/[\d.]+/[A-Z0-9]+/\d{4}/")


def best_number(numbers):
    """The certificate number shown, of the spellings ERADIS-KG now records
    for ~1,600 certificates (the number as typed, e.g. "N°3017/6/SD/…/V01",
    "1960_1_SB_…" or three numbers run together, plus a cleaned copy). A
    spelling that contains another one whole is that one with something
    around it, and goes; of the rest: plain ASCII without spaces, then the
    NoBo/type/module/year/… structure, then most slashes, then shortest. The
    others stay searchable."""
    nums = [n for n in dict.fromkeys(numbers) if n]
    if not nums:
        return "", []
    pool = [n for n in nums if not any(m != n and m.strip() and m in n for m in nums)] or nums
    rank = lambda n: (not n.isascii() or any(c.isspace() for c in n),
                      not CERT_NUMBER.match(n), -n.count("/"), len(n), n)
    best = min(pool, key=rank)
    return best, sorted(n for n in nums if n != best)


def eli_candidates(key, same_as):
    """ELI URIs an ERADIS-KG act key (dec-2012-88, reg_impl-2019-776,
    dir-402-2013, reg/2014/1304) may have in era-lex. The key's type is not
    always right (dir-402-2013 is Implementing Regulation 402/2013), and five
    decisions only exist with a (1)/(2) suffix."""
    t, a, b = re.match(r"([a-z_]+)[-/](\d+)[-/](\d+)$", key).groups()
    year, num = (a, b) if int(a) > 1900 else (b, a)
    out = [same_as] if same_as else []
    for typ in dict.fromkeys([t, "reg", "reg_impl", "dec", "dec_impl", "dir"]):
        base = f"{ELI}{typ}/{year}/{num}"
        out += [base + "/oj", base + "(1)/oj", base + "(2)/oj"]
    return list(dict.fromkeys(out))


def resolve_in_lex(lex_endpoint, ref_rows):
    """Look every cited act up in era-lex, then follow eli:changes until the
    amendment chain closes, so each amending act's targets are known too."""
    acts, asked = {}, set()
    todo = {c for r in ref_rows for c in eli_candidates(r["ref"][len(REQ):], r["eli"])}
    for _ in range(6):
        todo -= asked
        if not todo:
            break
        asked |= todo
        for r in run(lex_endpoint, "snapshot-lex.rq", sorted(todo)):
            a = acts.setdefault(r["eli"], {"title": "", "inForce": "", "basedOn": set(), "changes": set()})
            if r["title"]:
                # era-lex titles carry non-breaking spaces ("locomotives\xa0and\xa0passenger")
                title = re.sub(r"\s+", " ", r["title"])
                a["title"] = re.sub(r"\s*\(?Text with EEA relevance\.?\)?\s*$", "", title).strip()
            if r["inForce"]:
                a["inForce"] = r["inForce"].rsplit("-", 1)[-1]
            if r["basedOn"]:
                a["basedOn"].add(r["basedOn"])
            if r["changes"].startswith(ELI):
                a["changes"].add(r["changes"])
        todo = {c for a in acts.values() for c in a["changes"]}

    chosen = {}
    for r in ref_rows:
        found = [c for c in eli_candidates(r["ref"][len(REQ):], r["eli"]) if c in acts]
        # Of a (1)/(2) pair, drop the EEA Joint Committee decision; then prefer
        # the act most linked by amendment to the other acts found.
        found = [c for c in found if EEA_TREATY not in acts[c]["basedOn"]] or found
        linked = lambda c: sum(c in a["changes"] for a in acts.values()) + len(acts[c]["changes"])
        chosen[r["ref"]] = max(found, key=linked) if found else ""
    return acts, chosen


def family_of_title(title):
    for key, pat in TSI_FAMILIES:
        if re.search(pat, title or "", re.I):
            return key
    return ""


def subsystem_of(eli, acts, titles, seen=()):
    """A base TSI names its subsystem in its title. An amending or correcting
    act has the subsystem of the acts it changes - when those all belong to one
    subsystem; an act amending several subsystems (2019/776, 2023/1694) has
    none. When the acts changed name no subsystem at all (2012/757 is the OPE
    TSI and also amends Decision 2007/756, which is not a TSI), the act's own
    title decides."""
    a = acts.get(eli)
    title = titles.get(eli) or (a["title"] if a else "")
    if a and a["changes"] and AMENDING.search(title) and eli not in seen:
        subs = {subsystem_of(t, acts, titles, seen + (eli,)) for t in a["changes"]} - {""}
        if len(subs) > 1:
            return ""
        if subs:
            return subs.pop()
    return SUBSYSTEM_OF_FAMILY.get(family_of_title(title), "")


def notation_from_uri(uri):
    # .../dir-2016-797 -> 2016/797 ; .../reg_impl-2019-776 -> 2019/776 ; dir-402-2013 -> 402/2013
    m = re.search(r"/[a-z_]+-(\d+)-(\d+)$", uri) or re.search(r"/[a-z_]+/(\d+)/(\d+)$", uri)
    return f"{m.group(1)}/{m.group(2)}" if m else uri.rsplit("/", 1)[-1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--endpoint", default=DEFAULT_ENDPOINT)
    ap.add_argument("--lex-endpoint", default=DEFAULT_LEX)
    ap.add_argument("--ocr-endpoint", default=DEFAULT_OCR)
    args = ap.parse_args()
    print(f"Querying {args.endpoint}", file=sys.stderr)

    decl_rows = run(args.endpoint, "snapshot-declarations.rq")
    link_rows = run(args.endpoint, "snapshot-links.rq")
    org_rows = run(args.endpoint, "snapshot-organisations.rq")
    ref_rows = run(args.endpoint, "snapshot-references.rq")
    ver_rows = run(args.endpoint, "snapshot-versions.rq")
    cert_rows = run(args.endpoint, "snapshot-certificates.rq")
    cert_link_rows = run(args.endpoint, "snapshot-certificate-links.rq")
    cert_ver_rows = run(args.endpoint, "snapshot-certificate-versions.rq")
    id_rows = run(args.endpoint, "snapshot-organisation-ids.rq")
    try:
        ocr_rows = run(args.ocr_endpoint, "ocr-bodies.rq")
    except Exception as e:   # the snapshot is still worth writing; link_ocr() warns
        print(f"WARNING: could not read OCR-KG at {args.ocr_endpoint}: {e}", file=sys.stderr)
        ocr_rows = []

    orgs, org_idx = [], {}
    for r in sorted(org_rows, key=lambda r: (r["orgName"] or "").lower()):
        org_idx[r["org"]] = len(orgs)
        cc = r["orgCountry"].replace(COUNTRY, "") if r["orgCountry"] else ""
        # [name, ISO 3166 alpha-3, registration/VAT numbers, NANDO code, URI key]
        # - the key rebuilds the URI (ORG_BASE + key) for live queries; link_ocr()
        # appends [OCR code, OCR name, basis] where the organisation has one.
        key = r["org"][len(ORG_BASE):] if r["org"].startswith(ORG_BASE) else r["org"]
        orgs.append([r["orgName"] or key, cc, r["registration"], r["nandoCode"], key])
    link_ocr(orgs, id_rows, ocr_rows, OUT)

    # Acts the certificates cite (see snapshot-certificate-links.rq), each
    # reduced to year/number. One no declaration cites gets a reference of its
    # own, keyed the way declarations key theirs (reg-2025-675), so it is
    # resolved in era-lex like the others.
    def cert_act(r):
        k, v = r["kind"], r["value"]
        if k in ("req", "src", "ic") and v.startswith(REQ):
            return act_of_key(v[len(REQ):])
        if k == "celex" and v.startswith(CELEX):
            return act_of_celex(v[len(CELEX):])
        if k == "lexnote":
            m = LEX_NOTE.search(v)
            return act_of_celex(m.group(1)) if m else None
        return None
    act_of_ref = {r["ref"]: act_of_key(r["ref"][len(REQ):]) for r in ref_rows}
    cert_acts, unparsed = {}, set()
    for r in cert_link_rows:
        if r["kind"] in ("req", "src", "ic", "celex", "lexnote"):
            a = cert_act(r)
            if a:
                r["act"] = a[0]
                cert_acts.setdefault(a[0], a[1])
            else:
                unparsed.add(r["value"][:80])
    if unparsed:
        print(f"  certificate legal references not understood: {sorted(unparsed)[:10]}", file=sys.stderr)
    known = {a[0] for a in act_of_ref.values() if a}
    for act, typ in sorted(cert_acts.items()):
        if act not in known:
            year, num = act.split("/")
            uri = f"{REQ}{typ}-{year}-{num}"
            ref_rows.append({"ref": uri, "kind": "dir" if typ == "dir" else "tsi", "notation": "", "label": "", "eli": ""})
            act_of_ref[uri] = (act, typ)

    acts, chosen = resolve_in_lex(args.lex_endpoint, ref_rows)
    # ERADIS-KG's own title is the fallback for the (1)/(2) decisions, which
    # era-lex holds without an English title.
    own_title = lambda r: re.sub(r"\s+", " ", r["label"]) if r["label"] and not r["label"].startswith(("20", "19")) else ""
    titles = {chosen[r["ref"]]: acts[chosen[r["ref"]]]["title"] or own_title(r) for r in ref_rows if chosen[r["ref"]]}
    refs = {"tsi": [], "dir": []}
    ref_idx, act_idx = {}, {}
    unresolved = []
    for r in sorted(ref_rows, key=lambda r: notation_from_uri(r["ref"])):
        kind, uri = r["kind"], r["ref"]
        eli = chosen[uri]
        if not eli:
            unresolved.append(uri)
        title = titles.get(eli) or own_title(r)
        in_force = 1 if eli and acts[eli]["inForce"] == "inForce" else 0
        sub = ""
        if kind == "tsi":
            sub = subsystem_of(eli, acts, titles) if eli else SUBSYSTEM_OF_FAMILY.get(family_of_title(title), "")
        # [notation, title, ERADIS-KG key (the URI after …/requirements/), subsystem
        #  ("" = none), ELI in era-lex, in force, act as year/number]
        act = (act_of_ref.get(uri) or ("",))[0]
        ref_idx[uri] = (kind, len(refs[kind]))
        if act in act_idx:
            print(f"  {uri[len(REQ):]} is the same act as {refs[act_idx[act][0]][act_idx[act][1]][2]}; certificates count the first", file=sys.stderr)
        else:
            act_idx[act] = (kind, len(refs[kind]))
        refs[kind].append([notation_from_uri(uri), title, uri[len(REQ):], sub, eli, in_force, act])
    if unresolved:
        print(f"  not found in era-lex: {', '.join(u.rsplit('/', 1)[-1] for u in unresolved)}", file=sys.stderr)

    versions = {r["documentId"]: int(r["versions"]) for r in ver_rows}

    # ---- NoBo certificates (era:CertificationLevelDocument) ----------------
    # The constituents certificates name are TSI subdivisions whose name is in
    # era-lex ("…/reg/2013/321/WAG/3" is "Wheel", section 5.3.3).
    ic_uris = sorted({r["value"] for r in cert_link_rows if r["kind"] == "ic"})
    ic_title = {}
    for i in range(0, len(ic_uris), 300):
        for r in run(args.lex_endpoint, "snapshot-lex-ic.rq", ic_uris[i:i + 300]):
            ic_title[r["ic"]] = (re.sub(r"\s+", " ", r["title"]).strip(), r["number"])
    missing = [u for u in ic_uris if u not in ic_title]
    if missing:
        print(f"  constituents not found in era-lex: {len(missing)}, e.g. {missing[:3]}", file=sys.stderr)
    # [key after …/requirements/, title, TSI section] - the live search names
    # constituents through this table, as it names organisations
    ics = [[u[len(REQ):], *ic_title[u]] for u in ic_uris if u in ic_title]
    unknown_subs = sorted({r["value"] for r in cert_link_rows if r["kind"] == "sub"
                           and r["value"][len(SUBSYSTEM_SCHEME):] not in SUBSYSTEM_OF_CONCEPT})
    if unknown_subs:
        print(f"  subsystem concepts with no Annex II key: {unknown_subs}", file=sys.stderr)
    snapshot_day = datetime.date.today().isoformat()
    cert_key = lambda uri: int(uri.rsplit("/", 1)[-1])
    # Every current certificate whose dct:replaces chain reaches an older one.
    # A list, not a single value: the chain is not always closed - 3089
    # replaces 3091, yet 3091 carries no dct:isReplacedBy and so is current too.
    currents_of = {}
    for r in cert_ver_rows:
        currents_of.setdefault(r["older"], []).append(r["current"])
    cert_types, cert_type_idx = [], {}
    modules, module_idx = [], {}
    cert_states = []
    certs, cert_idx = [], {}
    for r in cert_rows:
        uri = r["certificate"]
        if uri in cert_idx:
            continue  # a second description or validity row
        if r["type"] and r["type"] not in cert_type_idx:
            cert_type_idx[r["type"]] = len(cert_types)
            cert_types.append([r["type"].rsplit("/", 1)[-1], r["typeLabel"] or r["type"].rsplit("/", 1)[-1]])
        states = sorted(st.rsplit("/", 1)[-1] for st in r["states"].split("|") if st)
        for st in states:
            if st not in cert_states:
                cert_states.append(st)
        # Several dates of issue are common (1,631). In 90 of those one of
        # them is the validity END recorded as a date of issue (issued
        # 2026-09-19 = valid until 2026-09-19), and a few are typos (3019).
        # The date shown is therefore the latest one that is neither the
        # validity end nor after today; the others stay searchable, as in
        # the SPARQL, which matches any dct:issued.
        issued = sorted(set(d for d in r["issued"].split("|") if d))
        usable = [d for d in issued if d != r["validUntil"]] or issued
        past = [d for d in usable if d <= snapshot_day]
        primary = past[-1] if past else (usable[0] if usable else "")
        issued = [d for d in issued if d != primary] + ([primary] if primary else [])
        m = re.search(r"id=(\d+)", r["eradisPage"] or "")
        number, other_numbers = best_number(r["certNumbers"].split("|"))
        cert_idx[uri] = len(certs)
        certs.append({
            "k": cert_key(uri), "n": number, "na": other_numbers,
            "ty": cert_type_idx.get(r["type"]), "v": int(r["version"]) if r["version"] else None,
            "st": [cert_states.index(st) for st in states],
            "d": issued[-1] if issued else "", "ds": issued[:-1],
            "vf": r["validFrom"], "vu": r["validUntil"],
            # the ERADIS page id, kept only where it differs from the key
            "p": int(m.group(1)) if m and int(m.group(1)) != cert_key(uri) else None,
            "nb": org_idx.get(r["noboOrg"]), "a": org_idx.get(r["applicantOrg"]),
            # object of assessment; the first 200 characters are what the
            # search and the table use - the full text is in the live record
            "x": re.sub(r"\s+", " ", r["description"] or "")[:200],
            "mf": [], "mo": [], "ts": [], "di": [], "ti": [], "sb": [], "pv": [], "re": 0, "dc": 0,
        })
    for r in cert_link_rows:
        i = cert_idx.get(r["certificate"])
        if i is None:
            continue
        c, k, v = certs[i], r["kind"], r["value"]
        if k == "manu" and v in org_idx and org_idx[v] not in c["mf"]:
            c["mf"].append(org_idx[v])
        elif k == "module":
            code = v.rsplit("/", 1)[-1]
            if code not in module_idx:
                module_idx[code] = len(modules)
                modules.append(code)
            if module_idx[code] not in c["mo"]:
                c["mo"].append(module_idx[code])
        elif k == "prev" and v not in c["pv"]:
            c["pv"].append(v)
        elif k == "restr":
            c["re"] = 1
        elif k == "sub":
            sub = SUBSYSTEM_OF_CONCEPT.get(v[len(SUBSYSTEM_SCHEME):])
            if sub and sub not in c["sb"]:
                c["sb"].append(sub)
        elif k == "ictitle" and v.strip() not in c["ti"]:
            c["ti"].append(re.sub(r"\s+", " ", v).strip())
        if r.get("act") in act_idx:
            kind, j = act_idx[r["act"]]
            lst = c["ts" if kind == "tsi" else "di"]
            if j not in lst:
                lst.append(j)
        if k == "ic" and v in ic_title and ic_title[v][0] not in c["ti"]:
            c["ti"].append(ic_title[v][0])
    order = [key for key, _, _ in SUBSYSTEMS]
    for c in certs:
        c["sb"].sort(key=order.index)

    decls, decl_idx = [], {}
    cited_by = {}   # certificate key -> declarations citing it (any version)
    for r in decl_rows:
        uri = r["declaration"]
        if uri in decl_idx:
            continue  # extra dct:description value
        page = r["eradisPage"]
        m = re.search(r"id=(\d+)", page or "")
        decl_idx[uri] = len(decls)
        decls.append({
            "u": uri.rsplit("/", 1)[-1],
            "id": r["documentId"],
            "t": TYPES[r["type"]][0],
            "s": list(STATES).index(r["state"]),
            "v": int(r["version"]),
            "vn": versions.get(r["documentId"], 1),
            "d": r["issued"],
            "p": int(m.group(1)) if m else None,
            "a": org_idx.get(r["applicantOrg"]),
            "r": org_idx.get(r["authorisedRepOrg"]),
            "x": (r["description"] or "")[:280],
            "nb": [], "ti": [], "ts": [], "di": [], "ce": [], "re": 0,
        })

    cited = {}   # (declaration, certificate) -> [numbers, date issued]
    for r in link_rows:
        i = decl_idx.get(r["declaration"])
        if i is None:
            continue
        d, k, v = decls[i], r["kind"], r["value"]
        if k == "nobo" and v in org_idx and org_idx[v] not in d["nb"]:
            d["nb"].append(org_idx[v])
        elif k == "title" and v not in d["ti"]:
            d["ti"].append(v)
        elif k in ("tsi", "dir") and v in ref_idx and ref_idx[v][1] not in d["ts" if k == "tsi" else "di"]:
            d["ts" if k == "tsi" else "di"].append(ref_idx[v][1])
        elif k == "cert" and v != "deleted":
            # one row per spelling of the number; gathered below
            cited.setdefault((i, r["ref"]), [[], r["extra"]])[0].append(v)
        elif k == "restr":
            d["re"] = 1
    for (i, ref), (numbers, issued) in cited.items():
        d = decls[i]
        number = best_number(numbers)[0]
        if number in [c[0] for c in d["ce"]]:
            continue
        # [certificate number, date issued, key of the current certificate
        # to open (0 = none among the current published ones), further
        # current certificates this one is an earlier version of]. Counted
        # like the SPARQL "?certificate dct:replaces* ?cited".
        targets = ([ref] if ref in cert_idx else []) + currents_of.get(ref, [])
        keys = list(dict.fromkeys(certs[cert_idx[t]]["k"] for t in targets if t in cert_idx))
        d["ce"].append([number, issued, keys[0] if keys else 0] + ([keys[1:]] if len(keys) > 1 else []))
        for key in keys:
            cited_by.setdefault(key, set()).add(i)

    # Drop empty keys to keep the file small; the page treats missing as empty.
    # Index 0 is a real organisation / type, so only the 0/1 flags drop at 0.
    def compact(rec, flags=("re", "dc")):
        for k in [k for k, v in rec.items() if v is None or v == "" or v == [] or (k in flags and v == 0)]:
            del rec[k]
    for d in decls:
        compact(d)

    snapshot = {
        "generated": datetime.date.today().isoformat(),
        "endpoint": args.endpoint,
        "graph": ERA + "graph/eradis",
        "orgBase": ORG_BASE,
        "refBase": ERA + "legislation/requirements/",
        "lexEndpoint": args.lex_endpoint,
        "ocrEndpoint": args.ocr_endpoint,
        "types": {v[0]: v[1] for v in TYPES.values()},
        "states": list(STATES.values()),
        "subsystems": [[k, label] for k, label, _ in SUBSYSTEMS],
        "subsystemBasis": "Directive (EU) 2016/797 Annex II, derived from the TSIs cited",
        "orgs": orgs,
        "tsis": refs["tsi"],
        "dirs": refs["dir"],
        "decls": decls,
    }
    compare_coverage(OUT, "decls", decls)
    check_applicant_roles(decls, orgs)
    raw = json.dumps(snapshot, ensure_ascii=False, separators=(",", ":")).encode()
    OUT.write_bytes(gzip.compress(raw, 9, mtime=0))
    print(f"Wrote {OUT.relative_to(ROOT)}: {len(decls):,} declarations, {len(orgs):,} organisations, "
          f"{len(raw)/1e6:.1f} MB JSON -> {OUT.stat().st_size/1e6:.2f} MB gzip", file=sys.stderr)

    for c in certs:
        c["dc"] = len(cited_by.get(c["k"], ()))
        compact(c)
    cert_snapshot = {
        "generated": snapshot["generated"],
        "certBase": ERA + "evidence/cld/",
        "types": cert_types,
        "modules": modules,
        "states": cert_states,
        # subsystems as recorded (dct:subject) -> the Annex II keys above
        "subsystemConcepts": [[c, k] for c, k in SUBSYSTEM_OF_CONCEPT.items()],
        "ics": ics,
        "certs": certs,
    }
    compare_coverage(OUT_CERTS, "certs", certs)
    raw = json.dumps(cert_snapshot, ensure_ascii=False, separators=(",", ":")).encode()
    OUT_CERTS.write_bytes(gzip.compress(raw, 9, mtime=0))
    stamp_readme("eradis-declarations", f"{snapshot['generated']} — {len(decls):,} declarations")
    stamp_readme("eradis-certificates", f"{snapshot['generated']} — {len(certs):,} certificates")
    linked = sum(1 for d in decls for c in d.get("ce", []) if c[2])
    multi = sum(1 for d in decls for c in d.get("ce", []) if len(c) > 3)
    total = sum(len(d.get("ce", [])) for d in decls)
    print(f"Wrote {OUT_CERTS.relative_to(ROOT)}: {len(certs):,} certificates, "
          f"{len(raw)/1e6:.1f} MB JSON -> {OUT_CERTS.stat().st_size/1e6:.2f} MB gzip; "
          f"{linked:,} of {total:,} declaration-certificate links resolved ({multi} reach two current certificates)", file=sys.stderr)


if __name__ == "__main__":
    main()
