"""The OCH operations (scripts/och_operations.py): what the diff gives, and which entry gets the link.

    python3 -m pytest -q tests/test_operations.py
"""
import pathlib, sys

import pytest
from rdflib import Graph, URIRef
from rdflib.namespace import DCTERMS, RDF, XSD

HERE = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / "scripts"))
import build_changelog as b                 # noqa: E402
from och_operations import CHG, OCH, operations      # noqa: E402

HEAD = """@prefix era: <http://data.europa.eu/949/> . @prefix owl: <http://www.w3.org/2002/07/owl#> . @prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix chg: <http://data.europa.eu/dy6/def/chg/> . @prefix dct: <http://purl.org/dc/terms/> .
@prefix ct: <http://data.europa.eu/dy6/id/concepts/change-types/> . @prefix cp: <http://data.europa.eu/dy6/id/concepts/changelog-components/> .
@prefix dcat: <http://www.w3.org/ns/dcat#> . @prefix : <https://example.org/> .
"""
BEFORE = """era:A a owl:Class . era:Old a owl:Class ; rdfs:subClassOf era:A . era:p a owl:DatatypeProperty ; rdfs:range xsd:string .
era:q a owl:DatatypeProperty ; rdfs:range xsd:boolean ."""
AFTER = """era:A a owl:Class . era:New a owl:Class ; rdfs:subClassOf era:A . era:p a owl:DatatypeProperty ; rdfs:range xsd:integer .
era:q a owl:ObjectProperty ; rdfs:range era:A . era:Bundled a owl:Class ; era:usedInTelematics true ."""
LOG = """:v1 dcat:version "v3.3.4" . :v2 dcat:version "v4.0.0" ; dcat:previousVersion :v1 . :s chg:releasedIn :v2 .
:range a chg:Change ; dct:isPartOf :s ; dct:description "Changed the range of p." ; chg:changeType ct:changed ; chg:component cp:ontology ; chg:affectedProperty era:p .
:other a chg:Change ; dct:isPartOf :s ; dct:description "Corrected the label of p." ; chg:changeType ct:changed ; chg:component cp:ontology ; chg:affectedProperty era:p .
:shape a chg:Change ; dct:isPartOf :s ; dct:description "The shape checks the range of p." ; chg:changeType ct:changed ; chg:component cp:shapes ; chg:affectedProperty era:p .
:rename a chg:Change ; dct:isPartOf :s ; dct:description "Renamed." ; chg:changeType ct:renamed ; chg:component cp:ontology ; chg:replacement :r .
:r chg:replacedTerm era:Old ; chg:replacingTerm era:New ."""


def run(log=LOG):
    onto = {"v3.3.4": Graph().parse(data=HEAD + BEFORE, format="turtle"), "v4.0.0": Graph().parse(data=HEAD + AFTER, format="turtle")}
    return operations(Graph().parse(data=HEAD + log, format="turtle"), onto.get, "v4.0.0", b.semver_key)


def linked(g, name):
    return {str(g.value(o, RDF.type)).split("#")[1] for o in g.objects(URIRef("https://example.org/" + name), CHG.operation)}


def test_an_entry_is_linked_only_to_the_edits_it_tells_of():
    g, report = run()
    assert linked(g, "range") == {"RemoveRangeDataProperty", "AddRangeDataProperty"}
    assert not linked(g, "other") and not linked(g, "shape")         # about the same property, but not this edit
    op = next(g.subjects(RDF.type, OCH.AddRangeDataProperty))
    assert g.value(op, OCH.addedDataRange) == XSD.integer
    assert report["v4.0.0"]["bundle"] == 1 and (None, None, b.ERAN.Bundled) not in g


def test_a_rename_is_one_operation_and_moves_no_axiom():
    g, _ = run()
    assert linked(g, "rename") == {"RenameEntity"}
    assert not {OCH.AddClass, OCH.RemoveClass, OCH.AddSubClass, OCH.RemoveSubClass} & set(g.objects(None, RDF.type))


def test_a_property_that_changes_kind_is_removed_and_added():
    kinds = {str(t).split("#")[1] for t in run()[0].objects(None, RDF.type)}
    assert {"RemoveDataProperty", "AddObjectProperty", "RemoveRangeDataProperty", "AddRangeObjectProperty"} <= kinds


def test_two_entries_that_tell_of_the_same_edit_get_no_link():
    g, _ = run(LOG.replace("Corrected the label of p.", "Documented the range of p."))
    assert not linked(g, "range") and not linked(g, "other")


def test_the_published_operations_link_entries_that_exist_to_operations_of_their_release():
    ops, log = Graph().parse(HERE / "data/och-operations.ttl"), Graph().parse(HERE / "data/changelog.ttl")
    links = list(ops.subject_objects(CHG.operation))
    assert links and not list(log.subject_objects(CHG.operation))    # the links stay out of the change log itself
    for entry, op in links:
        assert (entry, RDF.type, CHG.Change) in log
        assert log.value(log.value(entry, DCTERMS.isPartOf), CHG.releasedIn) == ops.value(ops.value(op, OCH.fromChangelog), OCH.newVersion)


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
