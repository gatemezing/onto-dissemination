"""Consistency and realisation with Pellet, as bundled in owlready2.

Usage: python3 pellet_check.py <ontology.owl (RDF/XML)>
Prints one JSON object: {"consistent": bool, "inferred_types": [[individual, class], ...], "error": str}

Run with an interpreter that has owlready2 (scripts/compare.py finds one). owlready2
reads RDF/XML, not Turtle, so compare.py converts each case with ROBOT first.
"""
import json, sys

import owlready2 as o2

path = sys.argv[1]
world = o2.World()
onto = world.get_ontology("file://" + path).load()
before = {(i.iri, c.iri) for i in onto.individuals() for c in i.is_a if hasattr(c, "iri")}
result = {"consistent": True, "inferred_types": [], "error": ""}
try:
    with onto:
        o2.sync_reasoner_pellet(world, infer_property_values=True, infer_data_property_values=True, debug=0)
    after = {(i.iri, c.iri) for i in onto.individuals() for c in i.INDIRECT_is_a if hasattr(c, "iri")}
    result["inferred_types"] = sorted(t for t in after - before if not t[1].endswith("#Thing"))
except o2.OwlReadyInconsistentOntologyError as e:
    result["consistent"] = False
except Exception as e:  # a reasoner crash is a result too: report it, do not hide it
    result["consistent"] = None
    result["error"] = f"{type(e).__name__}: {str(e)[:300]}"
print(json.dumps(result))
