"""R2, R2b, R4 and R5 in lint_sparql, on queries taken from the era-graph skill (no network)."""
import pytest

from era_mcp.lint import lint

P = "PREFIX era: <http://data.europa.eu/949/>\nPREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>\n"
HRV = "<http://publications.europa.eu/resource/authority/country/HRV>"
FRA = "<http://publications.europa.eu/resource/authority/country/FRA>"


def rules(q, repo="rinf-plus"):
    return {w["rule"] for w in lint(q, repo)}


def findings(q, rule, repo="rinf-plus"):
    return [w["finding"] for w in lint(q, repo) if w["rule"] == rule]


# R2: publisher differences


def test_r2_lps_label_as_plain_literal():
    # LPS labels are language-tagged: a plain literal never matches
    assert "R2" in rules('SELECT ?lps WHERE { ?lps a era:LinearPositioningSystem ; rdfs:label "M101" }')
    assert "R2" in rules('SELECT ?lps WHERE { ?lps a era:LinearPositioningSystem ; rdfs:label ?l FILTER(?l = "M101") }')
    assert "R2" in rules('SELECT ?lps WHERE { VALUES ?l { "M101" } ?lps era:lineId ?id ; rdfs:label ?l }')
    for ok in ['?lps a era:LinearPositioningSystem ; rdfs:label "M101"@en',
               '?lps a era:LinearPositioningSystem ; rdfs:label ?l FILTER(STR(?l) = "M101")',
               '?op a era:OperationalPoint ; rdfs:label "Zagreb"']:  # not an LPS
        assert "R2" not in rules(f"SELECT * WHERE {{ {ok} }}"), ok


def test_r2_line_identity_in_croatia():
    q = f"SELECT ?id WHERE {{ ?sol era:inCountry {HRV} . ?lps era:lineId ?id }}"
    assert "R2" in rules(q)
    assert "R2" not in rules(q.replace("HRV", "FRA"))
    assert "R2" not in rules(q.replace("?lps era:lineId ?id", "?lps rdfs:label ?l OPTIONAL { ?lps era:lineId ?id }"))


def test_r2_points_reached_by_lrs_only():
    q = 'SELECT ?op WHERE { ?lps era:lineId "830000-1" . ?k era:hasLRS ?lps . ?op era:kmPost ?k }'
    assert "R2" in rules(q)
    both = ('SELECT ?op WHERE { ?lps era:lineId "830000-1" . { ?k era:hasLRS ?lps . ?op era:kmPost ?k } '
            'UNION { ?sol era:opStart|era:opEnd ?op } }')
    assert "R2" not in rules(both)


def test_r2_part_whole_direction():
    q = "SELECT ?t WHERE { ?sol a era:SectionOfLine . ?t era:isPartOf ?sol }"
    assert "era:hasPart" in findings(q, "R2")[0]
    assert "era:isPartOf" in findings(q.replace("?t era:isPartOf ?sol", "?sol era:hasPart ?t"), "R2")[0]
    for ok in [
        "SELECT ?t WHERE { ?sol a era:SectionOfLine . ?t era:isPartOf|^era:hasPart ?sol }",  # one country, one value
        f"SELECT ?t WHERE {{ ?sol a era:SectionOfLine ; era:inCountry {FRA} . ?t era:isPartOf ?sol }}",
        "SELECT ?t WHERE { GRAPH <http://data.europa.eu/949/graph/0087> { ?sol a era:SectionOfLine . ?t era:isPartOf ?sol } }",
        "SELECT ?t WHERE { VALUES ?sol { <urn:sol:1> } ?sol a era:SectionOfLine . ?t era:isPartOf ?sol }",  # phase 2
        "ASK { ?sol a era:SectionOfLine . ?t era:isPartOf ?sol }",  # the probe
    ]:
        assert "R2" not in rules(ok), ok


def test_r2_organisation_join_on_body_uri():
    q = ("SELECT ?n WHERE { ?t era:infrastructureManager ?b . "
         "SERVICE <repository:OCR-KG> { ?b <http://xmlns.com/foaf/0.1/name> ?n } }")
    assert "organisationCode" in findings(q, "R2")[0]
    by_code = ("SELECT ?n WHERE { ?t era:infrastructureManager ?b . ?b era:organisationCode ?code . "
               "SERVICE <repository:OCR-KG> { ?o era:organisationCode ?code ; <http://xmlns.com/foaf/0.1/name> ?n } }")
    assert "R2" not in rules(by_code)


def test_r2_position_is_the_geo_rule():
    assert "GEO" in rules("SELECT ?lat WHERE { ?op geo:lat ?lat }")
    assert not rules("SELECT ?w WHERE { ?op era:netReference/geo:hasGeometry/geo:asWKT ?w }")


# R2b: one hop further out


@pytest.mark.parametrize("prop, link", [("umax2", "contactLineSystem"), ("etcsLevelType", "etcs"),
                                        ("trainDetectionSystemType", "trainDetectionSystem"),
                                        ("hotAxleBoxDetectorLocation", "tracksideHabd")])
def test_r2b_property_of_a_sub_object(prop, link):
    base = f"SELECT ?v WHERE {{ VALUES ?sol {{ <urn:sol:1> }} ?track era:isPartOf ?sol . %s }}"
    found = findings(base % f"OPTIONAL {{ ?track era:{prop} ?v }}", "R2b")
    assert len(found) == 1 and f"era:{link}" in found[0]
    assert "R2b" not in rules(base % f"OPTIONAL {{ ?track era:{link} ?sub . ?sub era:{prop} ?v }}")
    assert "R2b" not in rules(base % f"OPTIONAL {{ ?track era:{link}/era:{prop} ?v }}")
    assert "R2b" not in rules(base % f"{{ ?track era:{prop} ?v }} UNION {{ ?track era:{link}/era:{prop} ?v }}")


def test_r2b_other_ways_to_ask_a_track():
    assert "R2b" in rules("SELECT ?v WHERE { ?t a era:RunningTrack ; era:umax2 ?v }")
    assert "R2b" in rules("SELECT ?v WHERE { ?sol era:hasPart/era:umax2 ?v }")
    assert "R2b" in rules("SELECT ?v WHERE { ?t era:trackId ?id ; ?p ?v VALUES ?p { era:umax2 } }")


def test_r2b_leaves_other_subjects_alone():
    for ok in ["?vt a era:VehicleType ; era:etcsBaseline ?v",
               "?ccs a era:CommonCharacteristicsSubset ; era:dNvroll ?v",
               "?cls a era:ContactLineSystem ; era:umax2 ?v",
               "?t a era:RunningTrack ; era:maximumPermittedSpeed ?v"]:
        assert "R2b" not in rules(f"SELECT ?v WHERE {{ {ok} }}"), ok


# R4: two phases

R4_ONE_QUERY = """SELECT * WHERE {
  ?sol a era:SectionOfLine ; era:netReference/geo:hasGeometry/geo:asWKT ?w .
  OPTIONAL { ?sol era:validity/time:hasBeginning/time:inXSDDate ?b }
  ?t era:isPartOf ?sol .
  OPTIONAL { ?t era:maximumPermittedSpeed ?speed }
  OPTIONAL { ?t era:contactLineSystem ?c . ?c era:umax2 ?u }
}"""


def test_r4_places_properties_and_validity():
    assert "R4" in rules(R4_ONE_QUERY)
    by_values = R4_ONE_QUERY.replace("?t era:isPartOf ?sol .", "?sol era:hasPart ?t .")
    assert "R4" in rules(by_values)


def test_r4_quiet_on_each_phase():
    phase1 = """SELECT * WHERE { ?sol a era:SectionOfLine ; era:netReference/geo:hasGeometry/geo:asWKT ?w .
                OPTIONAL { ?sol era:validity/time:hasBeginning/time:inXSDDate ?b } }"""
    phase2 = R4_ONE_QUERY.replace("SELECT * WHERE {", "SELECT * WHERE { VALUES ?sol { <urn:sol:1> <urn:sol:2> }")
    one_parameter = R4_ONE_QUERY.replace("OPTIONAL { ?t era:contactLineSystem ?c . ?c era:umax2 ?u }", "")
    no_validity = R4_ONE_QUERY.replace("OPTIONAL { ?sol era:validity/time:hasBeginning/time:inXSDDate ?b }", "")
    for q in (phase1, phase2, one_parameter, no_validity):
        assert "R4" not in rules(q), q


# R5: a predicate bound earlier is not a scan


@pytest.mark.parametrize("where", [
    "VALUES ?p { era:uopid } ?s ?p ?o .",
    "?s ?p ?o . VALUES ?p { era:uopid }",
    "VALUES (?p ?x) { (era:uopid 1) } ?s ?p ?o",
    "{ SELECT DISTINCT ?p WHERE { ?p era:usedInRCCCalculations true FILTER NOT EXISTS "
    "{ ?p <http://www.w3.org/2002/07/owl#deprecated> true } } } ?s ?p ?o",
    "?p era:usedInRCCCalculations true . OPTIONAL { ?s ?p ?o }",
    "BIND(era:uopid AS ?p) ?s ?p ?o",
    "VALUES ?p { era:uopid } { ?s ?p ?o } UNION { ?o ?p ?s }",
    "VALUES ?p { era:uopid } ?x a era:Track FILTER EXISTS { ?x ?p ?o }",
])
def test_r5_bound_predicate(where):
    assert "R5" not in rules(f"SELECT * WHERE {{ {where} }}")


def test_r5_exists_in_the_projection():
    assert "R5" not in rules("SELECT ?p (EXISTS { ?s ?p ?o } AS ?has) WHERE { ?p era:tsiOPEAppendixD2Index ?i }")


def test_r5_trailing_values():
    assert "R5" not in rules("SELECT * WHERE { ?s ?p ?o } VALUES ?p { era:uopid }")


@pytest.mark.parametrize("q", [
    "SELECT * WHERE { ?s ?p ?o }",
    "SELECT * WHERE { ?s ?p ?o OPTIONAL { ?p rdfs:label ?l } }",
    "SELECT * WHERE { { VALUES ?p { era:uopid } ?s ?p ?o } UNION { ?a ?p ?b } }",
    "SELECT * WHERE { OPTIONAL { ?p era:rinfIndex ?i } ?s ?p ?o }",
    "SELECT * WHERE { VALUES ?p { era:uopid } { SELECT ?x WHERE { ?x ?p ?o } } }",
    "CONSTRUCT WHERE { ?s ?p ?o }",
])
def test_r5_scan(q):
    assert "R5" in rules(q)


def test_skill_queries_are_quiet():
    # the query shapes the era-graph skill recommends
    for q in [
        "SELECT ?p WHERE { ?p era:rinfIndex ?i FILTER NOT EXISTS { ?p owl:deprecated true } }",
        "SELECT ?code (GROUP_CONCAT(DISTINCT COALESCE(?l, STR(?c))) AS ?v) WHERE { ?t era:solNature ?c "
        "OPTIONAL { ?c skos:prefLabel ?l } BIND(?c AS ?code) } GROUP BY ?code",
        'SELECT ?pl WHERE { ?pl a era:PrimaryLocation ; era:validity/time:hasBeginning/'
        '(time:inXSDDate|time:inXSDDateTimeStamp|time:inXSDDateTime) ?b }',
        f"SELECT ?s WHERE {{ ?s a era:SectionOfLine ; era:inCountry {HRV} ; era:opStart ?a ; era:opEnd ?b }}",
    ]:
        assert not rules(q), (q, lint(q))


def test_warning_shape_and_unparsable_text():
    w = lint("SELECT ?v WHERE { ?t a era:RunningTrack ; era:umax2 ?v }")[0]
    assert set(w) == {"rule", "title", "finding", "why"} and all(w.values())
    assert rules("SELECT ?lat WHERE { ?op geo:lat ?lat") == {"GEO"}  # no parse: the text rules still run
