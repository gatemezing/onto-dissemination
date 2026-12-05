#!/usr/bin/env python3
"""Run the comparison of the two index modellings (and variant C) and write the results.

For every case (an ontology, plus at most one probe file of deliberate mistakes):
  1. build/<case>.ttl      the ontology, its imported concept scheme (A, C) and the probe, in one file
  2. OWL 2 DL profile      ROBOT validate-profile --profile DL
  3. DL reasoning          ROBOT reason with HermiT and with JFact (consistency, classification,
                           realisation), and Pellet through owlready2; ROBOT explain when inconsistent
  4. RDFS entailment       owlrl, i.e. the rule-based reading a triple store applies to rdfs:range
  5. SHACL                 pyshacl with the family's shapes, without inference and with RDFS inference
It also checks that A and B differ only in the index, runs one competency question on each, and
writes results/results.md, results/raw/*, and the summary table between the markers in README.md.

Usage:  python3 scripts/compare.py            (from anywhere; about two minutes)
Needs:  python3 with rdflib, owlrl and pyshacl; Java 17+; ROBOT (env ROBOT_JAR, default ~/robot/robot.jar);
        a python with owlready2 for Pellet (env OWLREADY_PYTHON, else the first of /usr/bin/python3 and python3
        that imports it; Pellet is skipped, and says so, when there is none).
"""
import concurrent.futures as cf, copy, json, os, pathlib, re, shutil, subprocess, sys
import owlrl, pyshacl, rdflib, rdflib.compare
from rdflib import OWL, RDF, Literal, Namespace, URIRef

HERE = pathlib.Path(__file__).resolve().parent.parent
BUILD, RESULTS = HERE / "build", HERE / "results"
RAW = RESULTS / "raw"
README = HERE / "README.md"
EX = Namespace("https://example.org/rail/def/")
INDEX = EX["index"]  # not EX.index: Namespace is a str, so EX.index is the str.index method
SKOS = Namespace("http://www.w3.org/2004/02/skos/core#")
SH = Namespace("http://www.w3.org/ns/shacl#")
SCHEME_FILE = HERE / "parameter-index.skos.ttl"
ROBOT = os.environ.get("ROBOT_JAR", str(pathlib.Path.home() / "robot" / "robot.jar"))

FAMILIES = {  # ontology file, imports the concept scheme, shapes
    "A": ("rail-index-skos.ttl", True, "shapes/index-skos.shacl.ttl"),
    "B": ("rail-index-string.ttl", False, "shapes/index-string.shacl.ttl"),
    "C": ("rail-index-objectproperty.ttl", True, "shapes/index-skos.shacl.ttl"),
}
A_PROBES = ["a1-literal-value", "a2-unknown-concept", "a3-class-as-value", "a4-deprecated-concept", "a5-index-on-instance"]
B_PROBES = ["b1-iri-value", "b2-malformed-number", "b3-unknown-number", "b4-wrong-datatype", "b5-index-on-instance"]
L_PROBES = ["l1-disjoint-clash", "l2-functional-clash", "l3-datatype-clash"]
CASES = ([("A", None)] + [("A", p) for p in A_PROBES + L_PROBES]
         + [("B", None)] + [("B", p) for p in B_PROBES + L_PROBES]
         + [("C", None)] + [("C", p) for p in A_PROBES])


def short(term):
    s = str(term)
    for ns, pfx in ((str(EX), "ex:"), ("https://example.org/rail/id/concepts/parameter-index/", "idx:"),
                    ("https://example.org/rail/id/", "exd:"), (str(SKOS), "skos:"),
                    ("http://www.w3.org/2001/XMLSchema#", "xsd:"), ("http://www.w3.org/2002/07/owl#", "owl:"),
                    (str(SH), "sh:")):
        if s.startswith(ns):
            return pfx + s[len(ns):]
    return f'"{s}"' if isinstance(term, Literal) else s


def probe_note(probe):
    """The probe file's own one-line description (its first comment line)."""
    if not probe:
        return "the ontology as published"
    line = next(l for l in (HERE / "probes" / f"{probe}.ttl").read_text().splitlines() if l.startswith("# "))
    return re.sub(r"^# [A-Z]\d: ", "", line)


def build_case(family, probe):
    src, with_scheme, _ = FAMILIES[family]
    g = rdflib.Graph().parse(HERE / src)
    if with_scheme:  # the import, merged in: one header, no owl:imports to resolve
        s = rdflib.Graph().parse(SCHEME_FILE)
        for o in list(s.subjects(RDF.type, OWL.Ontology)):
            s.remove((o, None, None))
        g += s
        g.remove((None, OWL.imports, None))
    if probe:
        g.parse(HERE / "probes" / f"{probe}.ttl")
    name = f"{family}-{probe or 'base'}"
    path = BUILD / f"{name}.ttl"
    g.serialize(path, format="turtle")
    return name, path, g


def robot(*args):
    p = subprocess.run(["java", "-jar", ROBOT, *args], capture_output=True, text=True, cwd=HERE)
    return p.returncode, (p.stdout + p.stderr).strip()


def owlready_python():
    cands = [os.environ.get("OWLREADY_PYTHON"), "/usr/bin/python3", shutil.which("python3")]
    for c in [c for c in cands if c]:
        if subprocess.run([c, "-c", "import owlready2"], capture_output=True).returncode == 0:
            return c
    return None


def types_of(g):
    return {(s, o) for s, o in g.subject_objects(RDF.type) if not str(o).startswith(str(OWL))}


def dl_reason(name, path, reasoner, g):
    out = BUILD / f"{name}-{reasoner}.ttl"
    code, log = robot("reason", "--reasoner", reasoner, "--axiom-generators", "SubClass ClassAssertion",
                      "--include-indirect", "false", "--input", str(path), "--output", str(out))
    (RAW / f"{name}-{reasoner}.log").write_text(log + "\n")
    if "inconsistent" in log.lower():
        return {"consistent": False, "inferred": []}
    if code != 0:
        return {"consistent": None, "inferred": [], "error": log.splitlines()[-1][:200]}
    inferred = sorted(types_of(rdflib.Graph().parse(out)) - types_of(g))
    return {"consistent": True, "inferred": [(short(s), short(o)) for s, o in inferred]}


def pellet(name, path, py):
    if not py:
        return {"consistent": None, "error": "no python with owlready2"}
    owl = BUILD / f"{name}.owl"
    code, log = robot("convert", "--input", str(path), "--format", "owl", "--output", str(owl))
    if code != 0:
        return {"consistent": None, "error": "convert failed: " + log.splitlines()[-1][:200]}
    p = subprocess.run([py, str(HERE / "scripts" / "pellet_check.py"), str(owl)], capture_output=True, text=True)
    (RAW / f"{name}-pellet.log").write_text(p.stdout + p.stderr)
    try:
        return json.loads(p.stdout.strip().splitlines()[-1])
    except (IndexError, json.JSONDecodeError):
        return {"consistent": None, "error": (p.stderr.strip().splitlines() or ["no output"])[-1][:200]}


def rdfs_inferences(g):
    """What RDFS entailment adds about the values of ex:index (rdfs3 applied to its range)."""
    closed = copy.deepcopy(g)
    owlrl.DeductiveClosure(owlrl.RDFS_Semantics, axiomatic_triples=False, datatype_axioms=False).expand(closed)
    values = set(g.objects(None, INDEX))
    new = [(s, o) for s, o in closed.subject_objects(RDF.type) if s in values and (s, RDF.type, o) not in g
           and not str(o).startswith("http://www.w3.org/2000/01/rdf-schema#Resource")]
    # owlrl also applies rdfs3 to literal values, giving triples with a literal subject: generalised RDF, which
    # an RDF store cannot hold. They are counted apart from the inferences about IRIs.
    on_iris = [f"{short(s)} a {short(o)}" for s, o in sorted(new) if not isinstance(s, Literal)]
    on_literals = sorted({short(o) for s, o in new if isinstance(s, Literal)})
    lit = sum(1 for s, _ in new if isinstance(s, Literal))
    return on_iris + ([f"{lit} literal-subject triple{'s' * (lit > 1)} (literal a {', '.join(on_literals)})"] if lit else [])


def shacl(g, shapes, inference):
    conforms, report, _ = pyshacl.validate(copy.deepcopy(g), shacl_graph=rdflib.Graph().parse(HERE / shapes),
                                           inference=inference, allow_warnings=True)
    found = set()
    for r in report.subjects(RDF.type, SH.ValidationResult):
        comp = short(report.value(r, SH.sourceConstraintComponent)).replace("sh:", "").replace("ConstraintComponent", "")
        val = report.value(r, SH.value)
        found.add(f"{comp}" + (f" ({short(val)})" if val is not None else ""))
    return conforms, sorted(found)


def run_case(family, probe, py):
    name, path, g = build_case(family, probe)
    code, log = robot("validate-profile", "--profile", "DL", "--input", str(path), "--output", str(RAW / f"{name}-profile.txt"))
    report = (RAW / f"{name}-profile.txt").read_text() if (RAW / f"{name}-profile.txt").exists() else log
    violations = [l.strip() for l in report.splitlines()[1:] if l.strip()]
    # the first violation, up to the axiom OWLAPI quotes after "[" (the full report is in raw/)
    first = (violations[0] if violations else log[-200:]).split(" [")[0].replace(str(EX), "ex:").strip(" :")
    first = re.sub(r"<([^>]+)>", r"`\1`", first)  # an <IRI> would vanish as an HTML tag in the Markdown table
    res = {"family": family, "probe": probe, "name": name, "what": probe_note(probe).rstrip("."),
           "profile": "in OWL 2 DL" if code == 0 else f"**not DL**: {first}",
           "hermit": dl_reason(name, path, "hermit", g), "jfact": dl_reason(name, path, "jfact", g),
           "pellet": pellet(name, path, py), "rdfs": rdfs_inferences(g)}
    if res["hermit"]["consistent"] is False:
        robot("explain", "--reasoner", "hermit", "--input", str(path), "-M", "inconsistency",
              "--explanation", str(RAW / f"{name}-explanation.md"))
        res["explanation"] = f"raw/{name}-explanation.md"
    shapes = FAMILIES[family][2]
    res["shacl"] = shacl(g, shapes, "none")
    res["shacl_rdfs"] = shacl(g, shapes, "rdfs")
    return res


def same_but_index():
    """A and B (and A and C) must differ only in the index: its declaration, its values, the header."""
    def core(f):
        g = rdflib.Graph().parse(HERE / f)
        onto = next(g.subjects(RDF.type, OWL.Ontology))
        out = rdflib.Graph()
        for t in g:
            if t[0] in (onto, INDEX) or t[1] == INDEX:
                continue
            out.add(t)
        return out
    a, b, c = core("rail-index-skos.ttl"), core("rail-index-string.ttl"), core("rail-index-objectproperty.ttl")
    return rdflib.compare.isomorphic(a, b), rdflib.compare.isomorphic(a, c), len(a)


def competency_question():
    out = {}
    for fam, q in (("A", "cq1-section-1-skos.rq"), ("B", "cq1-section-1-string.rq")):
        g = build_case(fam, None)[2]
        rows = g.query((HERE / "queries" / q).read_text())
        out[fam] = [" | ".join(short(v) if v is not None else "" for v in r) for r in rows]
    return out


def cell_dl(r):
    if r.get("consistent") is None:
        return "error: " + r.get("error", "?")
    return "consistent" if r["consistent"] else "**inconsistent**"


def cell_shacl(s):
    conforms, found = s
    return "conforms" if conforms else "**flagged**: " + "; ".join(found)


def table(results):
    rows = ["| Case | Mistake tested | OWL 2 DL profile | HermiT | JFact | Pellet | RDFS entailment adds | SHACL | SHACL + RDFS inference |",
            "|---|---|---|---|---|---|---|---|---|"]
    for r in results:
        rows.append("| " + " | ".join([
            f"`{r['name']}`", r["what"], r["profile"], cell_dl(r["hermit"]), cell_dl(r["jfact"]), cell_dl(r["pellet"]),
            "; ".join(r["rdfs"]) or "nothing", cell_shacl(r["shacl"]), cell_shacl(r["shacl_rdfs"])]) + " |")
    return "\n".join(rows)


def main():
    for d in (BUILD, RAW):
        d.mkdir(parents=True, exist_ok=True)
    for f in ["rail-index-skos.ttl", "rail-index-string.ttl", "rail-index-objectproperty.ttl", "parameter-index.skos.ttl",
              *[f"shapes/{p.name}" for p in (HERE / "shapes").glob("*.ttl")],
              *[f"probes/{p.name}" for p in (HERE / "probes").glob("*.ttl")]]:
        rdflib.Graph().parse(HERE / f)  # raises on a syntax error
    print("Turtle syntax: all files parse")
    py = owlready_python()
    print(f"ROBOT: {ROBOT}; owlready2 for Pellet: {py or 'none - Pellet skipped'}")

    sources = {}
    for f in ("rail-index-skos.ttl", "rail-index-string.ttl", "rail-index-objectproperty.ttl"):
        code, log = robot("validate-profile", "--profile", "DL", "--catalog", "catalog-v001.xml", "--input", f)
        sources[f] = "in OWL 2 DL" if code == 0 else "NOT DL"
        print(f"{f} as published (imports resolved through the catalog): {sources[f]}")
    ab, ac, n = same_but_index()
    print(f"A and B identical apart from the index ({n} triples compared): {ab}; A and C: {ac}")

    with cf.ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda c: run_case(*c, py), CASES))
    for r in results:
        print(f"  {r['name']:28} profile={r['profile'][:11]:11} hermit={cell_dl(r['hermit']):17} jfact={cell_dl(r['jfact']):17} "
              f"pellet={cell_dl(r['pellet']):17} shacl={'ok' if r['shacl'][0] else 'flagged'}")
    cq = competency_question()

    base = {r["family"]: r for r in results if r["probe"] is None}
    md = ["# Results", "", "Generated by `python3 scripts/compare.py`. Raw reasoner logs, profile reports and "
          "explanations are in `raw/`.", "",
          "## Sources", "",
          *[f"- `{f}` as published, imports resolved through `catalog-v001.xml`: {v}" for f, v in sources.items()],
          f"- A and B are identical apart from the index (its declaration, its values, the ontology header): **{ab}** "
          f"({n} triples compared); A and C likewise: **{ac}**.", "",
          "## Realisation of the sample data (no mistakes)", "",
          *[f"- {fam}, {re.sub(r'[*]', '', cell_dl(base[fam][rs]))} with {rs}; types inferred: "
            + ", ".join(f"`{s}` a `{o}`" for s, o in base[fam][rs]["inferred"])
            for fam in "ABC" for rs in ("hermit",)],
          *[f"- {fam}, Pellet types inferred: " + ", ".join(f"`{short(URIRef(s))}` a `{short(URIRef(o))}`" for s, o in base[fam]["pellet"].get("inferred_types", []))
            for fam in "ABC"], "",
          "## All cases", "", table(results), "",
          "## DL inferences about the index values", "",
          *[f"- `{r['name']}` (HermiT): " + ", ".join(f"`{s}` a `{o}`" for s, o in r["hermit"]["inferred"]
                                                      if s.startswith(("idx:", "ex:")) or o.startswith("skos:"))
            for r in results if any(s.startswith(("idx:", "ex:")) or o.startswith("skos:") for s, o in r["hermit"]["inferred"])],
          "", "## Explanations of the inconsistencies (HermiT, ROBOT explain)", "",
          *[f"- `{r['name']}`: [{r['explanation']}]({r['explanation']})" for r in results if r.get("explanation")], "",
          "## Competency question: which terms implement an entry under section 1?", "",
          "A (`queries/cq1-section-1-skos.rq`, follows `skos:broader*` and reads the entry's label):", "",
          *[f"    {row}" for row in cq["A"]], "",
          "B (`queries/cq1-section-1-string.rq`, matches the string's prefix; no label to read):", "",
          *[f"    {row}" for row in cq["B"]], ""]
    (RESULTS / "results.md").write_text("\n".join(md))
    print(f"Wrote {(RESULTS / 'results.md').relative_to(HERE)}")

    if README.exists():
        text = README.read_text()
        m = re.search(r"(<!-- results:start -->\n).*?(<!-- results:end -->)", text, re.S)
        if m:
            README.write_text(text[:m.start()] + m.group(1) + table(results) + "\n" + m.group(2) + text[m.end():])
            print("Updated the results table in README.md")
        else:
            print("README.md has no <!-- results:start --> / <!-- results:end --> markers; table not written")


if __name__ == "__main__":
    main()
