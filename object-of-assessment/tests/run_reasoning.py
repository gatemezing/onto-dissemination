#!/usr/bin/env python3
"""Test the two object-of-assessment patterns with an OWL 2 DL reasoner, against the real ERA ontology.

For each case it merges the ERA ontology, VPA and the case's files with ROBOT, checks consistency
with HermiT, materialises the inferred class and property assertions, then answers the competency
questions in SPARQL over the asserted and inferred triples (Jena ARQ, through ROBOT query) and runs
the SHACL shapes (pyshacl). Every check has an expected answer; the run fails if one differs.
Results go to tests/results.md. The competency questions are numbered as in the README, section 1;
CQ6 and CQ8 have no pattern A check (pattern A has no scope node to classify or identify), and
CQ13 and CQ17 none at all (neither pattern has the term they need).

rdflib is not used for the competency questions: rdflib 6.2 evaluates a FILTER NOT EXISTS nested in
another without the outer bindings (checked 2026-12-23), and CQ2's stage-aware query needs one.

Cases:
  current      ERA + VPA + the case a constituent is the object of: expected INCONSISTENT, with
               HermiT's justification, computed on a STAR module of the merge (ROBOT explain runs
               HermiT strictly, and the ERA ontology uses xsd:duration, outside the OWL 2 datatype map)
  current-type ERA + VPA + the example entities: is a vehicle type with no assessment a vpa:Scope?
  pattern-a    ERA + VPA + common + pattern A + the scenario
  pattern-b    ERA + VPA + common + pattern B + the scenario
  pattern-b-vc pattern B + two of its documents issued as W3C verifiable credentials
  rejected-vc  the same + the alignment the proposal rejects (assessmentScope under cred:credentialSubject)
  profile      OWL 2 DL profile of each pattern with its example

Needs: python3 with rdflib and pyshacl; Java 17+; ROBOT (env ROBOT_JAR, default ~/robot/robot.jar).
The ERA ontology is read from env ERA_ONTOLOGY, else .cache/era-ontology.ttl, else fetched from
production (ERA-Onto, graph/ontology); VPA from env VPA_ONTOLOGY, else .cache/vpa.ttl, else
https://linkedvocabs.org/onto/vpa/ontology.ttl.

Usage: python3 tests/run_reasoning.py
"""
from __future__ import annotations

import csv
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request

import rdflib
from pyshacl import validate

HERE = pathlib.Path(__file__).resolve().parent.parent
ROBOT = os.environ.get("ROBOT_JAR", str(pathlib.Path.home() / "robot" / "robot.jar"))
CACHE = HERE / ".cache"
ERA_ENDPOINT = "https://graph.data.era.europa.eu/repositories/ERA-Onto"
VPA_URL = "https://linkedvocabs.org/onto/vpa/ontology.ttl"
UA = "object-of-assessment-tests/0.1"

EX = "https://example.org/oa/"
PREFIXES = """PREFIX ex: <https://example.org/oa/>
PREFIX asmt: <http://data.europa.eu/dy6/def/asmt/>
PREFIX asmta: <http://data.europa.eu/dy6/def/asmt-a/>
PREFIX asmtb: <http://data.europa.eu/dy6/def/asmt-b/>
PREFIX stage: <http://data.europa.eu/dy6/id/concepts/verification-stages/>
PREFIX era: <http://data.europa.eu/949/>
PREFIX state: <http://data.europa.eu/949/concepts/evidence-document-states/>
PREFIX vpa: <https://w3id.org/vpa#>
PREFIX owl: <http://www.w3.org/2002/07/owl#>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
PREFIX dct: <http://purl.org/dc/terms/>
PREFIX cred: <https://www.w3.org/2018/credentials#>
"""


def source(env: str, cached: str, fetch) -> pathlib.Path:
    if os.environ.get(env):
        return pathlib.Path(os.environ[env])
    path = CACHE / cached
    if not path.exists():
        CACHE.mkdir(exist_ok=True)
        path.write_bytes(fetch())
    return path


def fetch_era() -> bytes:
    query = "CONSTRUCT { ?s ?p ?o } WHERE { GRAPH <http://data.europa.eu/949/graph/ontology> { ?s ?p ?o } }"
    data = urllib.parse.urlencode({"query": query, "infer": "false"}).encode()
    req = urllib.request.Request(ERA_ENDPOINT, data=data, headers={"Accept": "text/turtle", "User-Agent": UA})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def fetch_vpa() -> bytes:
    with urllib.request.urlopen(urllib.request.Request(VPA_URL, headers={"User-Agent": UA}), timeout=60) as r:
        return r.read()


def robot(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["java", "-Xmx6g", "-jar", ROBOT, *args], capture_output=True, text=True)


def inputs(paths) -> list[str]:
    out = []
    for p in paths:
        out += ["--input", str(p)]
    return out


class Report:
    def __init__(self):
        self.lines: list[str] = []
        self.failures = 0

    def section(self, title: str, note: str = ""):
        self.lines += ["", f"## {title}", ""] + ([note, ""] if note else [])

    def check(self, name: str, expected, actual, note: str = ""):
        ok = expected == actual
        self.failures += not ok
        fmt = lambda v: (", ".join(sorted(v)) or "none") if isinstance(v, (set, frozenset)) else str(v)
        self.lines.append(f"- {'PASS' if ok else 'FAIL'} **{name}**: {fmt(actual)}"
                          + ("" if ok else f" (expected {fmt(expected)})") + (f". {note}" if note else ""))
        print(("PASS " if ok else "FAIL ") + name)

    def text(self, line: str):
        self.lines.append(line)


def short(term) -> str:
    s = str(term)
    for p, n in (("https://example.org/oa/", "ex:"), ("http://data.europa.eu/dy6/id/concepts/verification-stages/", "stage:"),
                 ("http://data.europa.eu/949/concepts/organisation-roles/", "role:")):
        if s.startswith(p):
            return n + s[len(p):]
    return s


class Queries:
    """Collects the competency questions of one case and answers them with Jena ARQ in one ROBOT call."""

    def __init__(self, files: list[pathlib.Path], tmp: pathlib.Path, name: str):
        self.files, self.tmp, self.name = files, tmp, name
        self.queries: list[str] = []
        self.results: list[set] | None = None

    def add(self, query: str) -> int:
        self.queries.append(PREFIXES + query)
        return len(self.queries) - 1

    def run(self):
        args = []
        for i, q in enumerate(self.queries):
            qf, out = self.tmp / f"{self.name}-q{i}.rq", self.tmp / f"{self.name}-q{i}.csv"
            qf.write_text(q, encoding="utf-8")
            args += ["--query", str(qf), str(out)]
        r = robot("merge", *inputs(self.files), "query", "--format", "csv", *args)
        if r.returncode:
            raise SystemExit(f"ROBOT query failed for {self.name}:\n{r.stderr[-2000:]}")
        self.results = []
        for i in range(len(self.queries)):
            with open(self.tmp / f"{self.name}-q{i}.csv", newline="", encoding="utf-8") as f:
                rows = list(csv.reader(f))[1:]
            self.results.append({" ".join(short(v) if v else "-" for v in row) for row in rows})

    def __getitem__(self, i: int) -> set:
        return self.results[i]


def materialise(name: str, files, tmp: pathlib.Path, report: Report):
    """Consistency, then the inferred class and property assertions, merged with the input."""
    merged = tmp / f"{name}-merged.ttl"
    inferred = tmp / f"{name}-inferred.ttl"
    r = robot("merge", *inputs(files), "--output", str(merged))
    if r.returncode:
        raise SystemExit(f"ROBOT merge failed for {name}:\n{r.stderr[-2000:]}")
    started = time.monotonic()
    r = robot("reason", "--input", str(merged), "--reasoner", "hermit",
              "--axiom-generators", "ClassAssertion PropertyAssertion", "--include-indirect", "true",
              "--create-new-ontology", "true", "--output", str(inferred))
    elapsed = time.monotonic() - started
    consistent = r.returncode == 0
    if not consistent and "inconsistent" not in (r.stdout + r.stderr).lower():
        raise SystemExit(f"ROBOT reason failed for {name}:\n{r.stderr[-2000:]}")
    return consistent, ([merged, inferred] if consistent else [merged]), elapsed, merged


def main() -> int:
    era = source("ERA_ONTOLOGY", "era-ontology.ttl", fetch_era)
    vpa = source("VPA_ONTOLOGY", "vpa.ttl", fetch_vpa)
    eg = rdflib.Graph()
    eg.parse(era, format="turtle")
    version = next((str(o) for o in eg.objects(rdflib.URIRef("http://data.europa.eu/949/"), rdflib.OWL.versionInfo)), "?")
    vg = rdflib.Graph()
    vg.parse(vpa, format="turtle")
    vpa_version = next((str(o) for o in vg.objects(rdflib.URIRef("https://w3id.org/vpa"), rdflib.OWL.versionInfo)), "?")
    del eg, vg

    P, E = HERE / "patterns", HERE / "examples"
    common = [era, vpa, P / "common.ttl"]
    scenario = [E / "entities.ttl", E / "documents.ttl"]
    rep = Report()
    rep.text("# Reasoning test results")
    rep.text("")
    rep.text(f"Run {time.strftime('%Y-%m-%d %H:%M %Z')} with HermiT and Jena ARQ (ROBOT {robot('--version').stdout.strip().split()[-1]}), "
             f"pyshacl, the ERA ontology {version} and VPA {vpa_version}. Generated by `tests/run_reasoning.py`; do not edit.")

    with tempfile.TemporaryDirectory() as t:
        tmp = pathlib.Path(t)

        # ------------------------------------------------------------ the current model
        rep.section("Current model: ERA v4.0.2 and VPA, without a pattern")
        ok, _, s, _ = materialise("era-vpa", [era, vpa], tmp, rep)
        rep.check("ERA ontology + VPA are consistent", True, ok, f"HermiT, {s:.1f} s")
        ok, _, s, merged = materialise("current", [era, vpa, E / "current-model.ttl"], tmp, rep)
        rep.check("a constituent as the material object of a case (vpa:concerns) is consistent", False, ok,
                  "HermiT finds the merge inconsistent")
        if not ok:
            rep.text("")
            rep.text("HermiT's justification, on a STAR module of the merge for the example's terms (ROBOT explain):")
            rep.text("")
            rep.lines += ["```"] + explain(merged, E / "current-model.ttl", tmp) + ["```"]
        ok, files, s, _ = materialise("current-type", common + scenario, tmp, rep)
        rep.check("consistent with the scenario's entities", True, ok, f"{s:.1f} s")
        q = Queries(files, tmp, "current-type")
        scope = q.add("SELECT ?vt WHERE { ?vt a era:VehicleType , vpa:Scope }")
        q.run()
        rep.check("vehicle types inferred to be a vpa:Scope (the material object of a case)",
                  {"ex:vt-regio-x", "ex:vt-regio-y"}, q[scope],
                  "era:VehicleType is a subclass of vpa:Scope, so Regio-Y is one too, with no case or assessment")

        # ------------------------------------------------------------ pattern A
        rep.section("Pattern A: the object of assessment as a role")
        ok, files_a, s, _ = materialise("pattern-a", common + [P / "pattern-a-role.ttl"] + scenario + [E / "pattern-a.ttl"], tmp, rep)
        rep.check("consistent with the ERA ontology and VPA", True, ok, f"{s:.1f} s")
        q = Queries(files_a, tmp, "pattern-a")
        cq3 = q.add("SELECT ?x WHERE { ?x a asmta:AssessedEntity }")
        cq1 = q.add("SELECT ?doc ?o WHERE { ?doc asmta:coversObject ?o }")
        cq2 = q.add("SELECT DISTINCT ?doc WHERE { ex:r1 asmta:coversObject ?o . ?doc asmta:coversObject ?o FILTER(?doc != ex:r1) }")
        cq2s = q.add("""SELECT DISTINCT ?doc WHERE { ex:r1 asmta:coversObject ?o . ?doc asmta:coversObject ?o FILTER(?doc != ex:r1)
  FILTER NOT EXISTS { ex:r1 asmt:documentsAssessment/asmta:atStage ?s FILTER NOT EXISTS { ?doc asmt:documentsAssessment/asmta:atStage ?s } }
  FILTER NOT EXISTS { ?doc asmt:documentsAssessment/asmta:atStage ?s FILTER NOT EXISTS { ex:r1 asmt:documentsAssessment/asmta:atStage ?s } }
  FILTER NOT EXISTS { ?doc asmta:coversObject ?o2 FILTER NOT EXISTS { ex:r1 asmta:coversObject ?o2 } }
  FILTER NOT EXISTS { ex:r1 asmta:coversObject ?o3 FILTER NOT EXISTS { ?doc asmta:coversObject ?o3 } } }""")
        cq4 = q.add("""SELECT ?doc ?stage WHERE { ?doc asmt:documentsAssessment ?a .
  ?a asmta:hasObjectOfAssessment ex:ccs-line-a-protection OPTIONAL { ?a asmta:atStage ?stage } }""")
        cq5 = q.add("SELECT DISTINCT ?doc WHERE { ex:c2 asmta:coversObject ?w . ?doc asmta:coversObject ?p . ?p asmt:partOf ?w }")
        cq7 = q.add("SELECT ?o WHERE { ex:c4 asmta:coversObject ?o }")
        still = q.add("SELECT ?vt WHERE { ?vt a vpa:Scope FILTER NOT EXISTS { ?vt a asmta:AssessedEntity } }")
        sh_naive = q.add(shape_select("SameObjectANaive"))
        sh_full = q.add(shape_select("SameObjectAFull"))
        a9 = q.add("""SELECT DISTINCT ?doc WHERE { { ?doc asmta:coversObject ex:ccs-line-a }
  UNION { ?doc asmta:coversObject ?p . ?p asmt:partOf ex:ccs-line-a } }""")
        a10 = q.add("SELECT ?doc ?p WHERE { ?doc asmta:coversObject ?p . ?p asmt:specifiedBy ex:tsi-pantograph }")
        a11 = q.add("""SELECT ?doc ?replaced WHERE { ex:c1 asmta:coversObject ?o . ?doc asmta:coversObject ?o
  OPTIONAL { ?doc dct:replaces ?replaced } }""")
        a12 = q.add("SELECT ?doc WHERE { ex:c1 asmta:coversObject ?o . ?doc asmta:coversObject ?o ; era:state state:inForce }")
        a14 = q.add("SELECT ?p WHERE { ?p asmt:partOf ex:ccs-line-a FILTER NOT EXISTS { ?a asmta:hasObjectOfAssessment ?p } }")
        a15 = q.add("""SELECT ?s WHERE { ?s skos:inScheme stage:VerificationStages
  FILTER NOT EXISTS { ?a asmta:hasObjectOfAssessment ex:ccs-line-a-protection ; asmta:atStage ?s } }""")
        a16 = q.add("SELECT ?doc WHERE { ?doc asmta:coversObject ex:vt-regio-x }")
        a18 = q.add("""SELECT DISTINCT ?doc WHERE { ?doc asmt:reliesOn ?other
  FILTER NOT EXISTS { ?doc asmta:coversObject ?o .
    { ?other asmta:coversObject ?o } UNION { ?other asmta:coversObject/asmt:partOf ?o } } }""")
        a19 = q.add("""SELECT ?decl ?doc WHERE { ?decl a era:ECDeclaration ; asmt:reliesOn ?doc ; asmta:coversObject ?o .
  ?doc asmta:coversObject ?o }""")
        a20 = q.add("SELECT DISTINCT ?o WHERE { ?a asmt:assessmentRequirement ex:tsi-ccs ; asmta:hasObjectOfAssessment ?o }")
        a21 = q.add("""SELECT ?doc ?role WHERE { ex:c2 asmta:coversObject ?o . ?doc asmta:coversObject ?o ;
  dct:creator/era:hasOrganisationRole ?role }""")
        restrictions_a = """SELECT DISTINCT ?r WHERE { ex:%s asmta:coversObject ?o .
  { ?doc asmta:coversObject ?o } UNION { ?doc asmta:coversObject/asmt:partOf ?o }
  ?doc vpa:checkedCompliance/vpa:withRestriction ?r }"""
        a22w = q.add(restrictions_a % "c2")
        a22s = q.add(restrictions_a % "i1")
        q.run()
        rep.check("CQ3: entities inferred to be an object of assessment",
                  {"ex:px200", "ex:qms-plant-1", "ex:ccs-line-a", "ex:ccs-line-a-protection", "ex:vt-regio-x", "ex:bcu-2"},
                  q[cq3], "Regio-Y and part 3 are not: the role is inferred only from an assessment")
        rep.check("CQ1: the object each document covers, inferred through the property chain",
                  {"ex:c1 ex:px200", "ex:c5 ex:px200", "ex:c3 ex:qms-plant-1", "ex:r1 ex:ccs-line-a-protection",
                   "ex:i1 ex:ccs-line-a-protection", "ex:i2 ex:ccs-line-a-protection", "ex:i3 ex:ccs-line-a-protection",
                   "ex:c2 ex:ccs-line-a", "ex:d1 ex:ccs-line-a", "ex:c0 ex:vt-regio-x", "ex:c4 ex:vt-regio-x",
                   "ex:c4 ex:bcu-2"}, q[cq1])
        rep.check("CQ2: documents with the same object of assessment as R1, comparing objects",
                  {"ex:i1", "ex:i2", "ex:i3"}, q[cq2], "I2 and I3 are wrong answers: they cover other stages of the same part")
        rep.check("CQ2: the same, comparing objects and stages both ways", {"ex:i1"}, q[cq2s],
                  "right, with four nested negations that every such query has to repeat")
        rep.check("CQ4: the stages of part 1 each document covers",
                  {"ex:r1 stage:design", "ex:i1 stage:design", "ex:i2 stage:production", "ex:i3 -"}, q[cq4])
        rep.check("CQ5: documents whose object is part of C2's", {"ex:r1", "ex:i1", "ex:i2", "ex:i3"}, q[cq5],
                  "through asmt:partOf between the entities")
        rep.check("CQ7: the part a change concerns", {"ex:vt-regio-x", "ex:bcu-2"}, q[cq7],
                  "the type and the changed part are both objects, and nothing says which was changed")
        rep.check("pattern A leaves the current axiom alone: Regio-Y is still a vpa:Scope", {"ex:vt-regio-y"}, q[still])
        rep.check("CQ9: documents on the line A subsystem, as a whole or through a part",
                  {"ex:c2", "ex:d1", "ex:r1", "ex:i1", "ex:i2", "ex:i3"}, q[a9], "through asmt:partOf between the entities")
        rep.check("CQ10: products certified as the TSI's pantograph", {"ex:c1 ex:px200", "ex:c5 ex:px200"}, q[a10])
        rep.check("CQ11: documents on C1's object, and the document each replaces", {"ex:c1 -", "ex:c5 ex:c1"}, q[a11])
        rep.check("CQ12: documents in force on C1's object", {"ex:c5"}, q[a12])
        rep.check("CQ14: parts of the line A subsystem not assessed on their own", {"ex:ccs-line-a-radio"}, q[a14])
        rep.check("CQ15: stages of part 1 with no document limited to them", {"stage:final-testing"}, q[a15])
        rep.check("CQ16: documents on the Regio-X type", {"ex:c0", "ex:c4"}, q[a16],
                  "C0 covers the whole type and C4 only a change, and nothing tells them apart")
        rep.check("CQ18: documents relying on one whose object is neither theirs nor a part of it", set(), q[a18],
                  "misses I2: R1 is on the same part, at another stage")
        rep.check("CQ19: EC declarations and the documents they rely on with the same object", {"ex:d1 ex:c2"}, q[a19])
        rep.check("CQ20: objects assessed against the TSI CCS", {"ex:ccs-line-a", "ex:ccs-line-a-protection"}, q[a20],
                  "the entities only: not which stages")
        rep.check("CQ21: who issued each document on C2's object, in which role", {"ex:c2 role:NOBO", "ex:d1 role:Applicant"},
                  q[a21], "third party and first party")
        rep.check("CQ22: conditions of use relevant to C2's object, from its documents and its parts'",
                  {"ex:lim-r1", "ex:lim-i2"}, q[a22w])
        rep.check("CQ22: conditions of use relevant to I1's object, the design of part 1", {"ex:lim-r1", "ex:lim-i2"}, q[a22s],
                  "wrong: I2's production condition reaches the design, because both are on the same entity")
        shapes_a = run_shapes(files_a)
        jena_a = {"SameObjectANaive": q[sh_naive], "SameObjectAFull": q[sh_full]}

        # ------------------------------------------------------------ pattern B
        rep.section("Pattern B: the assessment scope, a reified, delimited entity")
        ok, files_b, s, _ = materialise("pattern-b", common + [P / "pattern-b-reified.ttl"] + scenario + [E / "pattern-b.ttl"], tmp, rep)
        rep.check("consistent with the ERA ontology and VPA", True, ok, f"{s:.1f} s")
        q = Queries(files_b, tmp, "pattern-b")
        scopes = q.add("SELECT ?o WHERE { ?o a asmtb:AssessmentScope , vpa:Scope }")
        docscope = q.add("SELECT ?doc ?o WHERE { ?doc vpa:documentScope ?o }")
        cq3 = q.add("SELECT ?x WHERE { ?x a asmtb:AssessedEntity }")
        cq1 = q.add("SELECT ?doc ?o WHERE { ?doc asmtb:assessmentScope ?o }")
        cq2 = q.add("SELECT ?doc WHERE { ex:r1 asmtb:assessmentScope ?o . ?doc asmtb:assessmentScope ?o FILTER(?doc != ex:r1) }")
        cq4 = q.add("""SELECT ?doc ?stage WHERE { ?doc asmtb:assessmentScope ?o .
  ?o asmtb:includesPart ex:ccs-line-a-protection OPTIONAL { ?o asmtb:atStage ?stage } }""")
        cq5 = q.add("SELECT DISTINCT ?doc WHERE { ex:c2 asmtb:assessmentScope ?top . ?doc asmtb:assessmentScope ?o . ?o asmtb:partOfScope ?top }")
        cq6s = q.add("SELECT ?o WHERE { ?o a asmtb:StageLimitedScope }")
        cq6p = q.add("SELECT ?o WHERE { ?o a asmtb:PartLimitedScope }")
        cq7 = q.add("SELECT ?p WHERE { ex:c4 asmtb:assessmentScope ?o . ?o asmtb:isAbout ex:vt-regio-x ; asmtb:changedPart ?p }")
        sh_b = q.add(shape_select("SameObjectB"))
        b8 = q.add("SELECT ?o ?id WHERE { ?o a asmtb:AssessmentScope ; dct:identifier ?id }")
        b9 = q.add("""SELECT DISTINCT ?doc WHERE { { ?doc asmtb:assessmentScope/asmtb:covers ex:ccs-line-a }
  UNION { ?doc asmtb:assessmentScope/asmtb:covers ?p . ?p asmt:partOf ex:ccs-line-a } }""")
        b10 = q.add("SELECT ?doc ?p WHERE { ?doc asmtb:assessmentScope/asmtb:isAbout ?p . ?p asmt:specifiedBy ex:tsi-pantograph }")
        b11 = q.add("""SELECT ?doc ?replaced WHERE { ex:c1 asmtb:assessmentScope ?o . ?doc asmtb:assessmentScope ?o
  OPTIONAL { ?doc dct:replaces ?replaced } }""")
        b12 = q.add("SELECT ?doc WHERE { ex:c1 asmtb:assessmentScope ?o . ?doc asmtb:assessmentScope ?o ; era:state state:inForce }")
        b14 = q.add("SELECT ?p WHERE { ?p asmt:partOf ex:ccs-line-a FILTER NOT EXISTS { ?o asmtb:covers ?p } }")
        b15 = q.add("""SELECT ?s WHERE { ?s skos:inScheme stage:VerificationStages
  FILTER NOT EXISTS { ?o asmtb:includesPart ex:ccs-line-a-protection ; asmtb:atStage ?s } }""")
        b16 = q.add("""SELECT ?doc ?kind WHERE { ?doc asmtb:assessmentScope ?o . ?o asmtb:isAbout ex:vt-regio-x
  BIND(IF(EXISTS { ?o asmtb:changedPart ?c }, "change", IF(EXISTS { ?o asmtb:includesPart ?p }, "part", "whole")) AS ?kind) }""")
        b18 = q.add("""SELECT DISTINCT ?doc WHERE { ?doc asmt:reliesOn ?other
  FILTER NOT EXISTS { ?doc asmtb:assessmentScope ?o .
    { ?other asmtb:assessmentScope ?o } UNION { ?other asmtb:assessmentScope/asmtb:partOfScope ?o } } }""")
        b19 = q.add("""SELECT ?decl ?doc WHERE { ?decl a era:ECDeclaration ; asmt:reliesOn ?doc ; asmtb:assessmentScope ?o .
  ?doc asmtb:assessmentScope ?o }""")
        b20 = q.add("SELECT DISTINCT ?o WHERE { ?a asmt:assessmentRequirement ex:tsi-ccs ; asmtb:assesses ?o }")
        b21 = q.add("""SELECT ?doc ?role WHERE { ex:c2 asmtb:assessmentScope ?o . ?doc asmtb:assessmentScope ?o ;
  dct:creator/era:hasOrganisationRole ?role }""")
        restrictions_b = """SELECT DISTINCT ?r WHERE { ex:%s asmtb:assessmentScope ?o .
  { ?doc asmtb:assessmentScope ?o } UNION { ?doc asmtb:assessmentScope/asmtb:partOfScope ?o }
  ?doc vpa:checkedCompliance/vpa:withRestriction ?r }"""
        b22w = q.add(restrictions_b % "c2")
        b22s = q.add(restrictions_b % "i1")
        q.run()
        rep.check("assessment scopes are vpa:Scope",
                  {"ex:scope-c0", "ex:scope-c1", "ex:scope-c3", "ex:scope-c4", "ex:scope-ccs", "ex:scope-protection", "ex:scope-protection-design",
                   "ex:scope-protection-production"}, q[scopes])
        rep.check("each document's assessment scope is its vpa:documentScope",
                  {"ex:c1 ex:scope-c1", "ex:c5 ex:scope-c1", "ex:c3 ex:scope-c3", "ex:r1 ex:scope-protection-design",
                   "ex:i1 ex:scope-protection-design", "ex:i2 ex:scope-protection-production", "ex:i3 ex:scope-protection",
                   "ex:c2 ex:scope-ccs", "ex:d1 ex:scope-ccs", "ex:c0 ex:scope-c0", "ex:c4 ex:scope-c4"},
                  q[docscope], "through rdfs:subPropertyOf, so VPA's own queries find it")
        rep.check("CQ3: entities inferred to be an assessed entity",
                  {"ex:px200", "ex:qms-plant-1", "ex:ccs-line-a", "ex:ccs-line-a-protection", "ex:vt-regio-x", "ex:bcu-2"},
                  q[cq3], "the same answer as pattern A's role: Regio-Y and part 3 are not")
        rep.check("CQ1: each document's assessment scope, inferred through the property chain (R1's asserted)",
                  {"ex:c1 ex:scope-c1", "ex:c5 ex:scope-c1", "ex:c3 ex:scope-c3", "ex:r1 ex:scope-protection-design",
                   "ex:i1 ex:scope-protection-design", "ex:i2 ex:scope-protection-production", "ex:i3 ex:scope-protection",
                   "ex:c2 ex:scope-ccs", "ex:d1 ex:scope-ccs", "ex:c0 ex:scope-c0", "ex:c4 ex:scope-c4"}, q[cq1])
        rep.check("CQ2: documents with the same object of assessment as R1", {"ex:i1"}, q[cq2], "one join on the identifier")
        rep.check("CQ4: the stages of part 1 each document covers",
                  {"ex:r1 stage:design", "ex:i1 stage:design", "ex:i2 stage:production", "ex:i3 -"}, q[cq4])
        rep.check("CQ5: documents whose scope is part of C2's, through the transitive property",
                  {"ex:r1", "ex:i1", "ex:i2", "ex:i3"}, q[cq5], "the closure of partOfScope is inferred: no property path")
        rep.check("CQ6: scopes classified as limited to stages",
                  {"ex:scope-protection-design", "ex:scope-protection-production"}, q[cq6s])
        rep.check("CQ6: scopes classified as limited to parts",
                  {"ex:scope-protection", "ex:scope-protection-design", "ex:scope-protection-production", "ex:scope-c4"}, q[cq6p],
                  "scope-c4 through asmtb:changedPart, a sub-property of asmtb:includesPart")
        rep.check("CQ7: the part a change concerns", {"ex:bcu-2"}, q[cq7])
        rep.check("CQ8: the identification of each assessment scope",
                  {"ex:scope-c1 Type PX-200, version 3, drawing PX200-000-03", "ex:scope-ccs Line A, km 12.300 to km 48.750"}, q[b8],
                  "dct:identifier on the scope, next to its dct:description")
        rep.check("CQ9: documents on the line A subsystem, as a whole or through a part",
                  {"ex:c2", "ex:d1", "ex:r1", "ex:i1", "ex:i2", "ex:i3"}, q[b9], "through asmtb:covers")
        rep.check("CQ10: products certified as the TSI's pantograph", {"ex:c1 ex:px200", "ex:c5 ex:px200"}, q[b10])
        rep.check("CQ11: documents on C1's object, and the document each replaces", {"ex:c1 -", "ex:c5 ex:c1"}, q[b11],
                  "the renewal shares the scope's IRI")
        rep.check("CQ12: documents in force on C1's object", {"ex:c5"}, q[b12])
        rep.check("CQ14: parts of the line A subsystem not assessed on their own", {"ex:ccs-line-a-radio"}, q[b14])
        rep.check("CQ15: stages of part 1 with no document limited to them", {"stage:final-testing"}, q[b15])
        rep.check("CQ16: documents on the Regio-X type, whole or change", {"ex:c0 whole", "ex:c4 change"}, q[b16])
        rep.check("CQ18: documents relying on one whose object is neither theirs nor a part of it", {"ex:i2"}, q[b18],
                  "I2's scope (production) is not R1's (design), nor part of it")
        rep.check("CQ19: EC declarations and the documents they rely on with the same object", {"ex:d1 ex:c2"}, q[b19])
        rep.check("CQ20: objects assessed against the TSI CCS",
                  {"ex:scope-ccs", "ex:scope-protection", "ex:scope-protection-design", "ex:scope-protection-production"}, q[b20],
                  "each with its parts and stages")
        rep.check("CQ21: who issued each document on C2's object, in which role", {"ex:c2 role:NOBO", "ex:d1 role:Applicant"},
                  q[b21], "third party and first party")
        rep.check("CQ22: conditions of use relevant to C2's object, from its documents and its parts'",
                  {"ex:lim-r1", "ex:lim-i2"}, q[b22w], "through the transitive partOfScope")
        rep.check("CQ22: conditions of use relevant to I1's object, the design of part 1", {"ex:lim-r1"}, q[b22s],
                  "R1's design condition only")
        shapes_b = run_shapes(files_b)
        jena_b = {"SameObjectB": q[sh_b]}

        # ------------------------------------------------------------ SHACL
        rep.section("SHACL: ERA 1209/186, the same object of assessment",
                    "A document relies on an assessment body's report. Expected to fail: C2 (the whole subsystem relies on a "
                    "report on one part at one stage) and I2 (production relies on a report on design). I1 is right. "
                    "Each shape runs in pyshacl, and its query again in Jena with $this unbound: both must agree.")
        for label, expected, got, jena, note in (
                ("pattern B shape, one comparison", {"ex:c2", "ex:i2"}, shapes_b["SameObjectB"], jena_b["SameObjectB"], ""),
                ("pattern A shape comparing objects only", {"ex:c2"}, shapes_a["SameObjectANaive"], jena_a["SameObjectANaive"],
                 "misses I2: same part, other stage"),
                ("pattern A shape comparing objects and stages", {"ex:c2", "ex:i2"}, shapes_a["SameObjectAFull"],
                 jena_a["SameObjectAFull"], "right, with four UNION branches, each repeating the join")):
            rep.check(label, expected, got, note)
            rep.check(f"{label}, in Jena", expected, jena)

        # ------------------------------------------------------------ W3C Verifiable Credentials
        rep.section("W3C Verifiable Credentials on pattern B",
                    "Two documents issued as verifiable credentials whose subject is the assessment scope "
                    "(examples/pattern-b-vc.ttl), with no axiom between pattern B and the credentials vocabulary. Then the "
                    "alignment the proposal rejects, asmtb:assessmentScope as a sub-property of cred:credentialSubject.")
        vc_files = common + [P / "pattern-b-reified.ttl"] + scenario + [E / "pattern-b.ttl", E / "pattern-b-vc.ttl"]
        ok, files_vc, s, _ = materialise("pattern-b-vc", vc_files, tmp, rep)
        rep.check("consistent with the ERA ontology, VPA and pattern B", True, ok, f"{s:.1f} s")
        q = Queries(files_vc, tmp, "pattern-b-vc")
        vc_subject = q.add("""SELECT ?vc ?doc ?s WHERE { ?vc cred:credentialSubject ?s ; dct:isFormatOf ?doc .
  ?doc asmtb:assessmentScope ?s }""")
        vc_claims = q.add("""SELECT ?vc ?entity ?part ?stage WHERE { ?vc cred:credentialSubject ?s . ?s asmtb:isAbout ?entity
  OPTIONAL { ?s asmtb:includesPart ?part } OPTIONAL { ?s asmtb:atStage ?stage } }""")
        vc_evidence = q.add("SELECT ?e WHERE { ?e a cred:CredentialEvidence }")
        vc_docs = "SELECT ?d WHERE { ?d a cred:VerifiableCredential , vpa:EvidenceDocument }"
        vc_none = q.add(vc_docs)
        q.run()
        rep.check("each credential's subject is the assessment scope of the document it is a format of",
                  {"ex:vc-i1 ex:i1 ex:scope-protection-design", "ex:vc-d1 ex:d1 ex:scope-ccs"}, q[vc_subject])
        rep.check("what each credential's subject delimits: entity, part, stage",
                  {"ex:vc-i1 ex:ccs-line-a ex:ccs-line-a-protection stage:design", "ex:vc-d1 ex:ccs-line-a - -"}, q[vc_claims],
                  "I1's claims are about the design of part 1, not the whole subsystem")
        rep.check("documents given as evidence, inferred to be cred:CredentialEvidence", {"ex:r1", "ex:c2"}, q[vc_evidence],
                  "from the range of cred:evidence; harmless")
        rep.check("ERADIS documents inferred to be verifiable credentials", set(), q[vc_none])
        rejected = tmp / "rejected-vc-alignment.ttl"
        rejected.write_text("@prefix asmtb: <http://data.europa.eu/dy6/def/asmt-b/> .\n"
                            "@prefix cred: <https://www.w3.org/2018/credentials#> .\n"
                            "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n"
                            "asmtb:assessmentScope rdfs:subPropertyOf cred:credentialSubject .\n", encoding="utf-8")
        ok, files_rej, s, _ = materialise("rejected-vc", vc_files + [rejected], tmp, rep)
        rep.check("with the rejected alignment: consistent", True, ok, f"{s:.1f} s")
        q = Queries(files_rej, tmp, "rejected-vc")
        rej_docs = q.add(vc_docs)
        q.run()
        rep.check("with the rejected alignment: ERADIS documents inferred to be verifiable credentials",
                  {"ex:c0", "ex:c1", "ex:c2", "ex:c3", "ex:c4", "ex:c5", "ex:d1", "ex:i1", "ex:i2", "ex:i3", "ex:r1"}, q[rej_docs],
                  "all of them, through the domain of cred:credentialSubject: an overcommitment, not an inconsistency")

        # ------------------------------------------------------------ OWL 2 DL profile
        rep.section("OWL 2 DL profile", "Each pattern with the shared terms and its example, merged into one file, without the "
                    "ERA ontology and VPA, whose merge has 3,753 violations of its own (3,696 undeclared annotation properties).")
        for name, files in (("pattern A", [P / "common.ttl", P / "pattern-a-role.ttl"] + scenario + [E / "pattern-a.ttl"]),
                            ("pattern B", [P / "common.ttl", P / "pattern-b-reified.ttl"] + scenario + [E / "pattern-b.ttl"]),
                            ("pattern B with the credentials", [P / "common.ttl", P / "pattern-b-reified.ttl"] + scenario
                             + [E / "pattern-b.ttl", E / "pattern-b-vc.ttl"])):
            merged = tmp / "profile-input.ttl"
            g = rdflib.Graph()
            for f in files:
                g.parse(f, format="turtle")  # one file, so OWLAPI sees each declaration with its uses
            g.serialize(merged, format="turtle")
            out = tmp / "profile.txt"
            r = robot("validate-profile", "--input", str(merged), "--profile", "DL", "--output", str(out))
            violations = [l for l in out.read_text().splitlines()[1:] if l.strip()] if out.exists() else ["no report"]
            rep.check(f"{name} is in OWL 2 DL", True, r.returncode == 0,
                      "" if r.returncode == 0 else "; ".join(violations[:5]))

    (HERE / "tests" / "results.md").write_text("\n".join(rep.lines) + "\n", encoding="utf-8")
    print(f"\n{rep.failures} check(s) failed" if rep.failures else "\nall checks pass")
    return 1 if rep.failures else 0


def explain(merged: pathlib.Path, example: pathlib.Path, tmp: pathlib.Path) -> list[str]:
    """HermiT's justification of the inconsistency, on a STAR module for the example's terms."""
    g = rdflib.Graph()
    g.parse(example, format="turtle")
    seeds = sorted({str(t) for triple in g for t in triple
                    if isinstance(t, rdflib.URIRef) and not str(t).startswith(("http://www.w3.org/",))})
    (tmp / "seeds.txt").write_text("\n".join(seeds) + "\n")
    module, expl = tmp / "module.ttl", tmp / "explanation.md"
    r = robot("extract", "--input", str(merged), "--method", "STAR", "--term-file", str(tmp / "seeds.txt"),
              "--individuals", "include", "--output", str(module))
    if r.returncode:
        return ["module extraction failed: " + r.stderr[-500:]]
    r = robot("explain", "--input", str(module), "--reasoner", "hermit", "--mode", "inconsistency", "--explanation", str(expl))
    if r.returncode or not expl.exists():
        return ["explanation failed: " + r.stderr[-500:]]
    text = expl.read_text()
    text = text.split("# Axiom Impact")[0]
    out = []
    for line in text.splitlines():
        line = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", line).strip()  # drop the Markdown links
        if line and not line.startswith("##"):
            out.append(line)
    return out


def shape_select(name: str) -> str:
    """The shape's SELECT with $this as a plain variable, for the Jena cross-check."""
    shapes = rdflib.Graph()
    shapes.parse(HERE / "tests" / "shapes.ttl", format="turtle")
    SH = rdflib.Namespace("http://www.w3.org/ns/shacl#")
    shape = rdflib.URIRef(f"http://data.europa.eu/dy6/def/asmt/shapes/{name}")
    select = str(next(shapes.objects(next(shapes.objects(shape, SH.sparql)), SH.select)))
    select = select.replace("$this", "?this")
    return re.sub(r"SELECT (DISTINCT )?\?this \?value", "SELECT DISTINCT ?this", select, count=1)


def run_shapes(files: list[pathlib.Path]) -> dict[str, set]:
    data = rdflib.Graph()
    for f in files:
        data.parse(f, format="turtle")
    shapes = rdflib.Graph()
    shapes.parse(HERE / "tests" / "shapes.ttl", format="turtle")
    _, results, _ = validate(data, shacl_graph=shapes, inference="none", advanced=True)
    out = {"SameObjectB": set(), "SameObjectANaive": set(), "SameObjectAFull": set()}
    q = """PREFIX sh: <http://www.w3.org/ns/shacl#> SELECT ?shape ?focus WHERE { ?r a sh:ValidationResult ;
      sh:sourceShape ?shape ; sh:focusNode ?focus }"""
    for shape, focus in results.query(q):
        key = str(shape).rsplit("/", 1)[-1]
        if key in out:
            out[key].add(short(focus))
    return out


if __name__ == "__main__":
    sys.exit(main())
