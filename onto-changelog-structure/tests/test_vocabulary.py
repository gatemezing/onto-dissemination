"""The change log vocabulary: every term it defines says so, and when it was added. Needs only rdflib.

    python3 -m pytest -q tests/test_vocabulary.py
"""
import datetime, pathlib

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, XSD

VOCAB = pathlib.Path(__file__).resolve().parent.parent / "vocabulary" / "chg.ttl"
CHG = Namespace("http://data.europa.eu/dy6/def/chg/")
ONTOLOGY = URIRef(str(CHG))
KINDS = (OWL.Class, OWL.ObjectProperty, OWL.DatatypeProperty, OWL.AnnotationProperty)


def terms(g):
    return sorted({s for k in KINDS for s in g.subjects(RDF.type, k) if str(s).startswith(str(CHG)) and s != ONTOLOGY})


def test_every_term_is_defined_by_the_vocabulary_and_dated():
    g = Graph().parse(VOCAB)
    found = terms(g)
    assert len(found) == 20
    created = g.value(ONTOLOGY, DCTERMS.created)
    for t in found:
        assert list(g.objects(t, RDFS.isDefinedBy)) == [ONTOLOGY], t
        dates = list(g.objects(t, DCTERMS.created))
        assert len(dates) == 1 and dates[0].datatype == XSD.date, t
        # not before the vocabulary itself, and not in the future
        assert created.toPython() <= dates[0].toPython() <= datetime.date.today(), t


def test_every_declared_term_has_one_english_label():
    g = Graph().parse(VOCAB)
    for t in {s for k in KINDS for s in g.subjects(RDF.type, k)}:      # the reused terms too
        assert [l.language for l in g.objects(t, RDFS.label)] == ["en"], t
