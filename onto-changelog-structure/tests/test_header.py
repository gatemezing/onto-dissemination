"""The proposed ontology header links the change log with PROV-AQ terms: they must be in the PROV namespace and be
annotation properties, so that the header stays in OWL 2 DL."""
import pathlib

from rdflib import Graph, Namespace, URIRef
from rdflib.namespace import OWL, RDF, RDFS

HERE = pathlib.Path(__file__).resolve().parents[1]
PROV = Namespace("http://www.w3.org/ns/prov#")
# The properties PROV-AQ (W3C Note, 30 April 2013) adds to the PROV namespace, as https://www.w3.org/ns/prov.ttl lists them
PROV_AQ_PROPERTIES = {"has_anchor", "has_provenance", "has_query_service", "describesService", "provenanceUriTemplate", "pingback"}


def test_prov_aq_links_are_annotation_properties_in_the_prov_namespace():
    g = Graph().parse(HERE / "examples/ontology-header.ttl")
    ontology = next(g.subjects(RDF.type, OWL.Ontology))
    used = {p for p in g.predicates(ontology) if str(p).startswith(str(PROV))}
    assert used == {PROV.has_provenance, PROV.has_query_service}
    for p in used:
        assert str(p)[len(str(PROV)):] in PROV_AQ_PROPERTIES, f"{p} is not a PROV-AQ term"
        assert (p, RDF.type, OWL.AnnotationProperty) in g, f"{p} is not declared as an annotation property"
        assert (p, RDF.type, OWL.ObjectProperty) not in g
        assert set(g.objects(p, RDFS.isDefinedBy)) == {URIRef(str(PROV))}
