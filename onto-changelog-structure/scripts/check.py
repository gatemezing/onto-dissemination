#!/usr/bin/env python3
"""Validate the structured change log and answer the competency questions.

  1. Turtle syntax of every file of the folder (rdflib)
  2. SHACL (pyshacl): shapes/changelog-shapes.ttl on data/changelog.ttl, alone and with data/och-operations.ttl, and on shapes/probes-invalid.ttl,
     where every probe must be reported with the severity its comment states
  2b. the affected terms: chg:affectedClass names an owl:Class, chg:affectedProperty an object or datatype property,
     chg:affectedAnnotation an annotation property, chg:affectedTerm anything else, as ontology.ttl declares them in the release read (.sources/, the tag in era-release.txt) or, for a term it no longer
     declares, at the release before the change (.sources/history/, fetched by build_changelog.py)
  3. OWL 2 DL profile (ROBOT validate-profile): the vocabulary with its concepts; the same with the change log;
     the header example; and the ERA ontology of that release alone and with the change log, which must add no violation
  4. DL reasoning: the vocabulary, its concepts and the change log are consistent for HermiT (ROBOT reason)
     and for Openllet 2.6.5 (its command-line client)
  5. The competency questions, queries/*.rq, on the change log + vocabulary + concepts + the ERA ontology of that release
     -> results/cq*.csv, and a summary between the results markers of README.md

Usage:  python3 scripts/check.py            (after build_changelog.py; about a minute)
Needs:  python3 with rdflib and pyshacl; Java 17+; ROBOT (env ROBOT_JAR, default ~/robot/robot.jar); for Openllet,
        Maven (the classpath is resolved once from scripts/openllet/pom.xml) or env OPENLLET_CP (a Java classpath).
"""
import csv, datetime, os, pathlib, re, shutil, subprocess, sys, tempfile
import pyshacl, rdflib
from rdflib import Graph, Namespace, URIRef
from rdflib.namespace import OWL, RDF

HERE = pathlib.Path(__file__).resolve().parent.parent
RESULTS, README = HERE / "results", HERE / "README.md"
ROBOT = os.environ.get("ROBOT_JAR", str(pathlib.Path.home() / "robot" / "robot.jar"))
SH = Namespace("http://www.w3.org/ns/shacl#")
VOCAB, CONCEPTS = HERE / "vocabulary/chg.ttl", HERE / "vocabulary/chg-concepts.ttl"
OPERATIONS = HERE / "data/och-operations.ttl"
DATA, SHAPES, PROBES = HERE / "data/changelog.ttl", HERE / "shapes/changelog-shapes.ttl", HERE / "shapes/probes-invalid.ttl"
HEADER, ONTOLOGY = HERE / "examples/ontology-header.ttl", HERE / ".sources/ontology.ttl"
OPENLLET_POM, OPENLLET_CP = HERE / "scripts/openllet/pom.xml", HERE / ".sources/openllet.classpath"
REF = (HERE / ".sources/ref.txt").read_text().strip() if (HERE / ".sources/ref.txt").exists() else "the release in .sources/"
TMP = pathlib.Path(tempfile.mkdtemp(prefix="chg-check-"))
summary, failures = [], []


def ok(name, cond, detail=""):
    summary.append((name, bool(cond), detail))
    if not cond:
        failures.append(name)
    print(f"{'PASS' if cond else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))


def robot(*args):
    p = subprocess.run(["java", "-jar", ROBOT, *map(str, args)], capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def openllet_classpath():
    """The classpath of Openllet's command-line client, and why there is none: env OPENLLET_CP, else the one kept in
    .sources/, else Maven resolves scripts/openllet/pom.xml (local repository, then Maven Central) and it is kept."""
    if os.environ.get("OPENLLET_CP"):
        return os.environ["OPENLLET_CP"], ""
    if OPENLLET_CP.exists():
        cp = OPENLLET_CP.read_text().strip()
        if cp and all(pathlib.Path(j).exists() for j in cp.split(os.pathsep)):
            return cp, ""
    if not shutil.which("mvn"):
        return None, "no Maven to resolve scripts/openllet/pom.xml: install it, or set OPENLLET_CP"
    OPENLLET_CP.parent.mkdir(exist_ok=True)
    pom = TMP / "openllet-pom.xml"                       # a copy, so that Maven writes nothing next to the original
    shutil.copy(OPENLLET_POM, pom)
    p = subprocess.run(["mvn", "-q", "-f", str(pom), "dependency:build-classpath", f"-Dmdep.outputFile={OPENLLET_CP}"],
                       capture_output=True, text=True)
    if p.returncode or not OPENLLET_CP.exists():
        lines = [l for l in (p.stdout + p.stderr).splitlines() if "ERROR" in l] or ["no output"]
        return None, "Maven could not resolve Openllet: " + lines[0][:160]
    return OPENLLET_CP.read_text().strip(), ""


def openllet(path):
    """Openllet's consistency check on one file: (True | False | None if it did not run, detail)."""
    if not shutil.which("java"):
        return None, "no Java on the PATH"
    cp, why = openllet_classpath()
    if cp is None:
        return None, why
    p = subprocess.run(["java", "-cp", cp, "openllet.Openllet", "consistency", path.as_uri()], capture_output=True, text=True)
    out = p.stdout + p.stderr
    m = re.search(r"Consistent: (Yes|No)", out)
    if m:
        return m[1] == "Yes", "" if m[1] == "Yes" else (out[m.end():].strip().splitlines() or [""])[0][:160]
    lines = [l for l in out.splitlines() if l.strip() and "SLF4J" not in l]
    return None, (lines[-1] if lines else f"exit code {p.returncode}")[:160]


def one_file(name, *inputs):
    """The inputs as one Turtle file. ROBOT loads each --input as its own ontology, so a data file would be
    parsed without the declarations of its vocabulary; one graph is what a triple store holds anyway."""
    g = Graph()
    for f in inputs:
        g.parse(f, format="turtle")
    out = TMP / f"{name}.ttl"
    g.serialize(out, format="turtle")
    return out


def profile(name, *inputs):
    """The OWL 2 DL profile violations of the inputs read together, and their number by kind."""
    out = TMP / f"{name}-profile.txt"
    code, log = robot("validate-profile", "--profile", "DL", "--input", one_file(name, *inputs), "--output", out)
    lines = [l for l in out.read_text().splitlines()
             if re.match(r"^(Use of|Cannot|Datatype|Non-|An? |Unsupported|Illegal|Lexical|Undeclared|Use)", l)] if out.exists() else []
    kinds = {}
    for l in lines:
        k = re.split(r":? <|:? \[|\bin ontology", l)[0].strip()[:80]
        kinds[k] = kinds.get(k, 0) + 1
    return lines, kinds, code, log


def typing_check(data):
    """Each affected term on the most specific property its type allows. OWL cannot state it (the three are annotation
    properties) and SHACL would need the ontology of every release in the data graph: hence a check of its own."""
    name = "Affected terms: chg:affectedClass, chg:affectedProperty, chg:affectedAnnotation by the type the ontology declares"
    if not ONTOLOGY.exists():
        return name, False, "no .sources/ontology.ttl: run scripts/build_changelog.py --fetch"
    CHG, DCT, DCAT = (Namespace(n) for n in ("http://data.europa.eu/dy6/def/chg/", "http://purl.org/dc/terms/",
                                              "http://www.w3.org/ns/dcat#"))
    onto, release = Graph().parse(ONTOLOGY), Graph()
    for f in [ONTOLOGY] + sorted((HERE / ".sources").glob("era-sh*.ttl")) + [HERE / ".sources/era-skos.ttl"]:
        release.parse(f, format="turtle")
    history = {}

    def prior(tag):
        if tag not in history:
            f = HERE / ".sources/history" / tag / "ontology.ttl"
            history[tag] = Graph().parse(f, format="turtle") if f.exists() else Graph()
        return history[tag]

    by_type = {OWL.Class: "affectedClass", OWL.ObjectProperty: "affectedProperty", OWL.DatatypeProperty: "affectedProperty",
               OWL.AnnotationProperty: "affectedAnnotation"}

    def expected(g, t):
        k = {by_type[x] for x in g.objects(t, RDF.type) if x in by_type}
        return k.pop() if len(k) == 1 else "affectedTerm"

    bad, counts, from_prior = [], {}, set()
    for p in ("affectedClass", "affectedProperty", "affectedAnnotation", "affectedTerm"):
        for change, t in data.subject_objects(CHG[p]):
            counts[p] = counts.get(p, 0) + 1
            if (t, RDF.type, None) in release:                     # declared in the release read: its type there
                want = expected(onto, t)
            else:                                                   # gone: its type in the release before the change
                prev = data.value(data.value(data.value(change, DCT.isPartOf), CHG.releasedIn), DCAT.previousVersion)
                tag = data.value(prev, DCAT.version) if prev is not None else None
                want = expected(prior(str(tag)), t) if tag is not None else "affectedTerm"
                if want != "affectedTerm":
                    from_prior.add(t)
            if want != p:
                bad.append(f"{str(t).rsplit('/', 1)[-1]}: chg:{p}, expected chg:{want}")
    detail = (f"{counts.get('affectedClass', 0)} affectedClass, {counts.get('affectedProperty', 0)} affectedProperty, "
              f"{counts.get('affectedAnnotation', 0)} affectedAnnotation, {counts.get('affectedTerm', 0)} affectedTerm; "
              f"{len(from_prior)} terms typed from the release before")
    return name, not bad, detail + ("; wrong: " + "; ".join(sorted(set(bad))[:5]) if bad else "")


def main():
    RESULTS.mkdir(exist_ok=True)
    # 1. syntax
    files = sorted(p for p in HERE.rglob("*.ttl") if ".sources" not in p.parts)
    bad = []
    for f in files:
        try:
            Graph().parse(f, format="turtle")
        except Exception as e:      # noqa: BLE001 - report any parser error
            bad.append(f"{f.relative_to(HERE)}: {e}")
    ok(f"Turtle syntax of {len(files)} files", not bad, "; ".join(bad))

    # 2. SHACL on the data, then on the probes
    shapes = Graph().parse(SHAPES)
    data = Graph().parse(DATA)
    conforms, rg, _ = pyshacl.validate(data, shacl_graph=shapes, advanced=True, allow_warnings=True)
    res = list(rg.subjects(rdflib.RDF.type, SH.ValidationResult))
    viol = [r for r in res if rg.value(r, SH.resultSeverity) == SH.Violation]
    warn = [(str(rg.value(r, SH.focusNode)), str(rg.value(r, SH.resultMessage))) for r in res if rg.value(r, SH.resultSeverity) == SH.Warning]
    ok("SHACL: the change log has no violation", not viol, f"{len(viol)} violations" if viol else "")
    lconf, _, _ = pyshacl.validate(Graph().parse(DATA).parse(OPERATIONS), shacl_graph=shapes, advanced=True, allow_warnings=True)
    ok("SHACL: the change log with its OCH operations has no violation", lconf)
    (RESULTS / "shacl-warnings.txt").write_text("".join(f"{f}\n    {m}\n" for f, m in sorted(warn)))
    print(f"      {len(warn)} warnings -> results/shacl-warnings.txt")
    expected = {}
    for m in re.finditer(r"^# (probe:\S+)\s+(Violation|Warning)", PROBES.read_text(), re.M):
        expected[m[1].replace("probe:", "https://example.org/probe/")] = m[2]
    pconf, prg, _ = pyshacl.validate(Graph().parse(PROBES), shacl_graph=shapes, advanced=True, allow_warnings=True)
    got = {}
    for r in prg.subjects(rdflib.RDF.type, SH.ValidationResult):
        f, sev = str(prg.value(r, SH.focusNode)), str(prg.value(r, SH.resultSeverity)).split("#")[-1]
        got.setdefault(f, set()).add(sev)
    missed = [f"{k.split('/')[-1]} ({v})" for k, v in expected.items() if v not in got.get(k, set())]
    ok(f"SHACL: all {len(expected)} invalid probes are reported", not missed, "missed: " + ", ".join(missed) if missed else "")
    ok(*typing_check(data))

    # 3 + 4. OWL
    merged = one_file("reason", VOCAB, CONCEPTS, DATA)
    if not pathlib.Path(ROBOT).exists():
        ok("ROBOT available for the OWL checks", False, ROBOT)
    else:
        v_lines, _, _, _ = profile("vocabulary", VOCAB, CONCEPTS)
        ok("OWL 2 DL profile: vocabulary + concepts", not v_lines, "; ".join(v_lines[:3]))
        d_lines, _, _, _ = profile("changelog", VOCAB, CONCEPTS, DATA)
        ok("OWL 2 DL profile: vocabulary + concepts + change log", not d_lines, "; ".join(d_lines[:3]))
        h_lines, _, _, _ = profile("header", HEADER)
        ok("OWL 2 DL profile: the proposed ontology header", not h_lines, "; ".join(h_lines[:3]))
        if ONTOLOGY.exists():
            o_lines, o_kinds, _, _ = profile("era", ONTOLOGY)
            oc_lines, oc_kinds, _, _ = profile("era-changelog", ONTOLOGY, HEADER, VOCAB, CONCEPTS, DATA)
            new = {k: v - o_kinds.get(k, 0) for k, v in oc_kinds.items() if v > o_kinds.get(k, 0)}
            ok(f"OWL 2 DL profile: the change log and header add no violation to the ERA ontology {REF}",
               not new, f"ERA {REF} alone: {len(o_lines)} violations; with the change log: {len(oc_lines)}" + (f"; new: {new}" if new else ""))
        code, log = robot("reason", "--reasoner", "hermit", "--input", merged, "--output", TMP / "reasoned.owl")
        ok("HermiT: vocabulary + concepts + change log are consistent", code == 0, log.strip().splitlines()[-1][:160] if code else "")
    consistent, detail = openllet(merged)
    ok("Openllet: vocabulary + concepts + change log are consistent", consistent is True, detail)

    # 5. competency questions
    g = Graph()
    release = [HERE / ".sources" / f for f in ("ontology.ttl", "era-shapes.ttl", "era-skos.ttl")]
    for f in [DATA, VOCAB, CONCEPTS] + [f for f in release if f.exists()]:   # the change log + the release read
        g.parse(f, format="turtle")
    runs = [
        ("cq1-changes-between-dates", None, "published 1 Oct to 30 Nov 2026"),
        ("cq2-changes-since-version", None, "since v4.0.0"),
        ("cq2-changes-since-version", ('"v4.0.0"', '"v3.3.4"'), "since v3.3.4"),
        ("cq3-term-history", None, "era:rbcID"),
        ("cq4-breaking-changes", None, "since v3.3.4"),
        ("cq5-summary-per-release", None, "every release"),
        ("cq6-rinf-parameters-changed", None, "since v3.3.4"),
        ("cq7-documentation-gaps", None, "changes made 1 Sep to 30 Nov 2026"),
        ("cq8-release-that-introduced", None, "era:CaseApplicability"),
        ("cq9-classes-and-properties-changed", None, "since v3.3.4"),
        ("cq10-term-replacements", None, "since v3.3.4"),
        ("cq11-my-terms-to-migrate", None, "7 terms, since v3.3.4"),
        ("cq12-shapes-changed", None, "since v4.0.0"),
        ("cq13-code-lists-changed", None, "since v4.0.0"),
        ("cq14-issues-resolved", None, "since v4.0.0"),
        ("cq15-new-in-release-candidate", None, "v4.0.0-rc.5"),
    ]
    cq = []
    for name, swap, label in runs:
        q = (HERE / "queries" / f"{name}.rq").read_text()
        if swap:
            q = "\n".join(l.replace(*swap) if "# PARAM" in l else l for l in q.splitlines())
        rows = list(g.query(q))
        out = RESULTS / f"{name}{'-' + label.split()[-1] if swap else ''}.csv"
        names = [str(v) for v in g.query(q).vars]
        def cell(var, x):
            # GROUP_CONCAT has no order in SPARQL 1.1: sort the list cells, so that the answer does not change with
            # the order in which the triples were loaded
            sep = {"names": " ", "useInstead": " ", "changedIn": " ", "areas": ", ", "types": ", "}.get(var)
            return "" if x is None else sep.join(sorted(str(x).split(sep))) if sep else str(x)
        with out.open("w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(names)
            w.writerows([[cell(v, x) for v, x in zip(names, r)] for r in rows])
        cq.append((name, label, rows, out.name))
        print(f"      {name} ({label}): {len(rows)} rows -> results/{out.name}")
    write_readme(cq, warn)
    print(f"\n{len(summary) - len(failures)}/{len(summary)} checks passed")
    sys.exit(1 if failures else 0)


def write_readme(cq, warn):
    if not README.exists():
        return
    def n(name, label):
        return next(len(r) for nm, lb, r, _ in cq if nm == name and lb == label)
    def rows(name, label):
        return next(r for nm, lb, r, _ in cq if nm == name and lb == label)
    since = rows("cq2-changes-since-version", "since v3.3.4")
    per_release = {str(r[0]): r for r in rows("cq5-summary-per-release", "every release")}
    released = [v for v in per_release if re.fullmatch(r"v\d+\.\d+\.\d+", v)]
    newest = max(released, key=lambda v: tuple(int(x) for x in v[1:].split("."))) if released else None
    v4 = per_release.get(newest)
    after = sorted({str(r[0]) for r in rows("cq2-changes-since-version", "since v4.0.0")})
    since_releases = sorted({str(r[0]) for r in since})
    L = ["| Check | Result |", "|---|---|"]
    L += [f"| {name} | {'pass' if passed else '**fail**'}{(' (' + detail + ')') if detail else ''} |" for name, passed, detail in summary]
    L += ["", f"SHACL warnings on the change log: {len(warn)} (in `results/shacl-warnings.txt`):", ""]
    L += [f"- `{f.rsplit('/id/changelog/', 1)[-1] if '/id/changelog/' in f else f.rsplit('/', 1)[-1]}`: {m}" for f, m in sorted(warn)]
    L += ["", "| Competency question | Parameters | Rows | CSV |", "|---|---|---|---|"]
    L += [f"| {name.split('-', 1)[0].upper()} {name.split('-', 1)[1].replace('-', ' ')} | {label} | {len(r)} | [{out}](results/{out}) |" for name, label, r, out in cq]
    if v4 is not None:
        vals = dict(zip([str(v) for v in ("release", "issued", "changes", "toolingOnly", "breaking", "added", "changed", "deprecated", "removed", "fixed", "inReleaseCandidates")], v4))
        L += ["", f"In {newest} (CQ5): {vals['changes']} changes, {vals['toolingOnly']} of them to the build tooling only; "
                  f"{vals['breaking']} declared not backward compatible; {vals['added']} added, {vals['changed']} changed (with renamed and moved), "
                  f"{vals['deprecated']} deprecated, {vals['removed']} removed, {vals['fixed']} fixed; {vals['inReleaseCandidates']} first published in a release candidate.",
              f"Since v3.3.4, {sum(str(r[1]) == 'true' for r in rows('cq4-breaking-changes', 'since v3.3.4'))} changes declared not backward compatible are outside the build tooling (CQ4); "
              f"CQ4 adds {sum(str(r[1]) != 'true' for r in rows('cq4-breaking-changes', 'since v3.3.4'))} renames and removals of terms that {REF} no longer defines.",
              f"Since v4.0.0 (CQ2): {n('cq2-changes-since-version', 'since v4.0.0')} rows"
              + (f" ({', '.join(after)}). " if after else ": no release after v4.0.0 yet. ")
              + f"Since v3.3.4: {len(since_releases)} release{'s' if len(since_releases) != 1 else ''} ({', '.join(since_releases)}), "
              f"{sum(int(per_release[v][2]) for v in {str(r[0]) for r in since} if v in per_release)} changes "
              "(CQ2 counts a change once per area and type, CQ5 once).",
              "Since v3.3.4, by kind (CQ9; one term can have several change types): " + "; ".join(
                  f"{plural}: " + ", ".join(f"{r[2]} {r[1]}" for r in rows("cq9-classes-and-properties-changed", "since v3.3.4") if str(r[0]) == kind)
                  for kind, plural in (("class", "classes"), ("property", "object and datatype properties"),
                                       ("annotation property", "annotation properties"))) + "."]
    text = README.read_text(encoding="utf-8")
    text = re.sub(r"\(run on \d{4}-\d{2}-\d{2}, sources at tag `[^`]+`\)",
                  f"(run on {datetime.date.today().isoformat()}, sources at tag `{REF}`)", text)
    new, k = re.subn(r"(<!-- results -->)(.*?)(<!-- /results -->)", lambda m: m[1] + "\n" + "\n".join(L) + "\n" + m[3], text, flags=re.S)
    if k:
        README.write_text(new, encoding="utf-8")


if __name__ == "__main__":
    main()
