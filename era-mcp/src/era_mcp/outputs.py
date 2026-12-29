"""The output schema of each tool (design rule 6), as `tools/list` shows it.

Every field is optional (an answer is either the tool's result or a gap), and every object allows keys not
listed here, so that a new field never makes a tool fail: the MCP SDK checks each answer against these
types before sending it. The fields listed are the ones a client can rely on.
"""
from __future__ import annotations

import logging
from typing import Any, get_type_hints

from pydantic import ConfigDict, TypeAdapter, ValidationError, with_config
from typing_extensions import TypedDict

log = logging.getLogger("era_mcp")
OPEN = ConfigDict(extra="allow")

# A value read from the data: registers publish one or several (dev OCR-KG gives 0087 two names), or none.
Text = str | list[str] | None


@with_config(OPEN)
class Provenance(TypedDict, total=False):
    """Where an answer came from (design rule 5): one per query the tool ran."""
    environment: str
    repository: str
    endpoint: str
    authenticated: bool
    query: str
    limit_added: bool
    offset: int
    bytes_read: int
    max_bytes: int
    elapsed_s: float
    measured_at: str
    workbench: str | None
    ontology_version: str | None
    ontology_versions: dict[str, Any]


@with_config(OPEN)
class Common(TypedDict, total=False):
    notice: str  # first, on answers from UAT, TST or dev (design rule 9)
    gap: str  # set instead of a result: bad_request, no_match, not_reachable, …
    message: str
    reason: str
    truncated: bool
    notes: list[str]
    provenance: Provenance | list[Provenance]


@with_config(OPEN)
class Term(TypedDict, total=False):
    term: str
    kind: str
    label: Text
    rinf_index: list[str]
    eratv_index: list[str]
    d2_index: list[str]
    used_in_rcc: bool | None
    deprecated: bool | None
    replaced_by: Text


@with_config(OPEN)
class FindTermsOutput(Common, total=False):
    terms: list[Term]


@with_config(OPEN)
class TermShape(TypedDict, total=False):
    property_shape: str
    node_shapes: list[str]
    severity: Text
    message: Text
    applied: bool | None


@with_config(OPEN)
class DescribeTermOutput(Common, total=False):
    term: str
    types: list[str]
    labels: list[str]
    comments: list[str]
    super_properties: list[str]
    domain: list[str]
    range: list[str]
    rinf_index: list[str]
    d2_index: list[str]
    unit: list[str]
    used_in_rcc: bool | None
    shapes: list[TermShape]


@with_config(OPEN)
class Concept(TypedDict, total=False):
    concept: str
    label: Text
    notation: Text


@with_config(OPEN)
class ConceptsOutput(Common, total=False):
    scheme: str
    concepts: list[Concept]


@with_config(OPEN)
class ClassProperty(TypedDict, total=False):
    p: str
    label: Text
    range: Text
    sparql_rules: int | None
    # "from" (the class the property is inherited from) is a Python keyword: allowed as an extra key


# "class" is a Python keyword, so this one is written in the functional form, with Common's fields.
ClassProfileOutput = with_config(OPEN)(TypedDict("ClassProfileOutput", {
    **get_type_hints(Common),
    "class": str,
    "iri": str,
    "label": Text,
    "definition": Text,
    "superclasses": list[str],
    "node_shapes": list[str],
    "closed": bool | None,
    "properties": list[ClassProperty],
    "shape_only": list[dict[str, Any]],
    "deprecated_properties": dict[str, Any],
    "reading": str,
}, total=False))


@with_config(OPEN)
class NodeShape(TypedDict, total=False):
    shape: str
    severity: Text
    applied: bool | None
    target_classes: list[str]
    property_shapes: int
    sparql_constraints: int
    closed: bool | None


@with_config(OPEN)
class PropertyShape(TypedDict, total=False):
    shape: str
    path: Text
    severity: Text
    applied: bool | None
    checks: dict[str, Any]
    message: Text
    node_shapes: list[str]


@with_config(OPEN)
class SparqlConstraint(TypedDict, total=False):
    constraint: str
    on: list[str]
    severity: Text
    properties: list[str]
    message: Text
    query: Text


@with_config(OPEN)
class ShapesOutput(Common, total=False):
    target: str
    kind: str
    counts: dict[str, int]
    node_shapes: list[NodeShape]
    inherited_node_shapes: list[str]
    property_shapes: list[PropertyShape]
    sparql_constraints: list[SparqlConstraint]
    query_note: str
    next_offset: int | None
    graph_totals: dict[str, int]


@with_config(OPEN)
class Organisation(TypedDict, total=False):
    code: str
    name: Text
    acronym: Text
    allocated: Text
    vat: Text
    legal_number: Text
    address: Text
    roles: list[str]


@with_config(OPEN)
class OrganisationOutput(Common, total=False):
    organisations: list[Organisation]


@with_config(OPEN)
class Party(TypedDict, total=False):
    code: Text
    name: Text


@with_config(OPEN)
class OperationalPoint(TypedDict, total=False):
    uopid: str
    iri: str
    dataset: Text
    name: Text
    type: list[str]
    country: list[str]
    position: Text  # WKT, longitude first
    infrastructure_manager: list[Party]


@with_config(OPEN)
class OperationalPointsOutput(Common, total=False):
    on: str  # the date the points are in force on
    operational_points: list[OperationalPoint]


# "from" is a Python keyword: the functional form.
Validity = with_config(OPEN)(TypedDict("Validity", {"from": Text, "until": Text}, total=False))


@with_config(OPEN)
class Position(TypedDict, total=False):
    wkt: Text  # longitude first; null when too long, with its length in chars and its first and last vertices
    geometry: Text
    lon: float | None
    lat: float | None
    first: list[float]
    last: list[float]
    chars: int
    geometries: int
    note: Text


@with_config(OPEN)
class Place(TypedDict, total=False):
    type: str
    key: dict[str, Text]  # the identity key: uopid; line, start and end; country and tunnel or line id; code
    iri: str
    name: Text
    label: Text
    country: list[str]
    country_from: Text  # era:inCountry, the identifier's prefix, or the dataset graph
    valid: Validity | None  # null: the place has no validity (10 countries publish none)
    position: Position | None
    dataset: list[str]
    resources_in_force: int
    left_out: dict[str, int] | None  # ended, not_yet_valid
    infrastructure_manager: list[Party]
    line_id: Text
    start: dict[str, Text] | None
    end: dict[str, Text] | None
    length_km: float | None
    length_m: float | None
    sections: int | None


@with_config(OPEN)
class FindPlacesOutput(Common, total=False):
    on: str
    places: list[Place]
    searched: list[dict[str, Any]]  # per type: how the text was matched, and how many keys
    not_in_force: list[dict[str, Any]]


@with_config(OPEN)
class PlaceParameter(TypedDict, total=False):
    property: str
    label: Text
    values: list[Any]  # literals, or codes and resources with their labels
    rinf_index: list[str]


@with_config(OPEN)
class PlacePart(TypedDict, total=False):
    iri: str
    kind: Text
    id: Text
    label: Text
    valid: Validity | None  # null: the place has no validity (10 countries publish none)


@with_config(OPEN)
class DescribePlaceOutput(Common, total=False):
    on: str
    place: str
    type: Text
    classes: list[str]
    dataset: list[str]
    label: Text
    key: dict[str, Text]
    valid: Validity | None  # null: the place has no validity (10 countries publish none)
    in_force: bool
    position: Position | None
    parameters: list[PlaceParameter]
    infrastructure_manager: list[Party]
    parts: list[PlacePart]
    candidates: list[dict[str, Any]]  # with gap "ambiguous": the places that share the identifier


@with_config(OPEN)
class VehicleType(TypedDict, total=False):
    vehicle_type: str
    name: Text
    alternative_name: list[str]
    authorising_member_state: list[str]
    parameter_sets: int | None
    area_of_use: list[str]


@with_config(OPEN)
class VehicleTypesOutput(Common, total=False):
    vehicle_types: list[VehicleType]


@with_config(OPEN)
class Register(TypedDict, total=False):
    environment: str
    repository: str
    title: Text
    endpoint: str
    access: str  # anonymous, or credentials
    credentials: str


@with_config(OPEN)
class RegistersOutput(Common, total=False):
    registers: list[Register]


@with_config(OPEN)
class LintWarning(TypedDict, total=False):
    rule: str
    title: str
    finding: str
    why: str


@with_config(OPEN)
class SparqlOutput(Common, total=False):
    columns: list[str]
    rows: list[dict[str, Any]]
    row_count: int
    text: str  # CONSTRUCT and DESCRIBE: Turtle
    warnings: list[LintWarning]
    next_cursor: str | None  # SELECT: send it with the same query for the next page; null on the last


@with_config(OPEN)
class LintOutput(Common, total=False):
    read_only: bool
    form: str | None
    warnings: list[LintWarning]


_ADAPTERS: dict[Any, TypeAdapter] = {}


def conform(out: dict[str, Any], schema: Any) -> dict[str, Any]:
    """The answer, made to pass its tool's output schema without losing anything.

    The SDK refuses an answer that does not match the schema it declared, and the tool then fails. A
    top-level field that does not match is renamed `<field>_unchecked` instead (extra keys are allowed),
    and a note says so: the client still gets the data, and the log says which field to fix.
    """
    adapter = _ADAPTERS.get(schema) or _ADAPTERS.setdefault(schema, TypeAdapter(schema))
    for _ in range(len(out) + 1):
        try:
            adapter.validate_python(out)
            return out
        except ValidationError as e:
            fields = sorted({str(err["loc"][0]) for err in e.errors() if err["loc"]} - {"notes"})
            if not fields:
                raise
            log.warning("answer does not match %s: %s", getattr(schema, "__name__", schema), e.errors()[0])
            out = {f"{k}_unchecked" if k in fields else k: v for k, v in out.items()}
            notes = out.get("notes") if isinstance(out.get("notes"), list) else []
            out["notes"] = notes + [f"{', '.join(fields)}: not in the shape this tool's output schema declares, "
                                    f"so given as {', '.join(f + '_unchecked' for f in fields)}."]
    return out
