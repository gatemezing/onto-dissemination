"""The MCP server: tools, resources, prompts and the instructions sent at connection."""
from __future__ import annotations

import functools
import inspect
import json
import logging
import sys
import typing
from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations
from starlette.applications import Starlette
from starlette.middleware.authentication import AuthenticationMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from era_mcp import __version__, auth, credentials, lint as lint_rules, outputs as o, paging, ratelimit
from era_mcp.config import Settings
from era_mcp.places import Places
from era_mcp.readonly import NotReadOnly, has_top_offset, has_top_order
from era_mcp.releases import ReleaseFiles
from era_mcp.schema import Schema
from era_mcp.sparql import Client, EndpointError, notice
from era_mcp.tools import Tools, gap, unreachable

INSTRUCTIONS = """Tools for the European Union Agency for Railways' knowledge graph: RINF, the Organisation \
Codes Register, ERATV, ERADIS, VKM, EVR, the ERA ontology, its code lists and its SHACL shapes.
- Use production (env=prod) unless the user asks for a test environment. Answers from UAT, TST or dev are not
  official data, and say so first: tell the user.
- Answer data questions for a date: ask for one, or say you used today.
- An answer with a "gap" field is an answer: say which gap (no_match, not_published, not_reachable, \
bad_request) instead of guessing.
- Quote the provenance (environment, repository, query) when you report a figure.
- Prefer the domain tools; use sparql for what they don't cover, and lint_sparql before writing your own query.
- EVR-KG and PROD ERADIS-KG need credentials that the person running the server configures; never ask \
for a password. A call to EVR-KG names its environment (env): ask the user which one if they didn't say."""

READ_ONLY = ToolAnnotations(readOnlyHint=True, openWorldHint=True, idempotentHint=True)

log = logging.getLogger("era_mcp")


def checked(fn):
    """Pass a tool's answer through outputs.conform with its declared output type, so that an answer
    that does not match the schema still reaches the client (renamed field and a note) instead of
    making the SDK fail the call."""
    schema = typing.get_type_hints(fn).get("return")

    @functools.wraps(fn)
    async def wrapper(*args, **kwargs):
        out = fn(*args, **kwargs)
        if inspect.isawaitable(out):
            out = await out
        return o.conform(out, schema) if isinstance(out, dict) and schema is not None else out
    return wrapper


def build(settings: Settings | None = None, client: Client | None = None) -> MCPServer:
    settings = settings or Settings.from_env()
    client = client or Client(settings)
    tools = Tools(client)
    releases = ReleaseFiles(settings, client)
    server = MCPServer("era", title="ERA knowledge graph", version=__version__, instructions=INSTRUCTIONS,
                       middleware=hosting_middleware(settings))

    def env_of(env: str | None) -> str:
        return (env or settings.default_env).lower()

    def bounded(n: int, cap: int = 1000) -> int:
        return max(1, min(int(n), cap))

    async def guarded(coro, env: str | None = None) -> dict[str, Any]:
        try:
            out = await coro
        except (ValueError, NotReadOnly) as e:
            out = gap("bad_request", str(e))
        except auth.NotAuthorised as e:  # a closed register, over HTTP, without a token that allows it
            out = gap("not_reachable", str(e), reason="not_authorised")
        except credentials.CredentialError as e:
            out = gap("not_reachable", str(e), reason="misconfigured")
        except EndpointError as e:
            out = unreachable(e)
        out = await releases.stamp(out, env)  # the ontology version (design rule 5)
        if env in settings.hosts and env != "prod" and "notice" not in out:
            out = {"notice": notice(env), **out}  # a test environment says so first (design rule 9)
        return out

    # ------------------------------------------------------------ ontology

    @server.tool(annotations=READ_ONLY)
    @checked
    async def find_terms(text: str, kind: str | None = None, include_deprecated: bool = False,
                         env: str | None = None, limit: int = 25) -> o.FindTermsOutput:
        """Find ERA ontology classes and properties by label, name, or register number.

        text: words of the label or name (e.g. "maximum permitted speed"), or a RINF index (1.1.1.1.2.5),
        an ERATV index (4.1.2.1) or a TSI OPE Appendix D2 index. kind: class, property or annotation.
        Deprecated terms are left out unless include_deprecated is true; they then show what replaces them.
        """
        return await guarded(tools.find_terms(text, kind, include_deprecated, env_of(env), bounded(limit, 200)),
                             env_of(env))

    @server.tool(annotations=READ_ONLY)
    @checked
    async def describe_term(term: str, env: str | None = None) -> o.DescribeTermOutput:
        """One ERA ontology term: labels, definitions, domains and ranges (union members listed once),
        register indices, RCC flag, code list, unit, deprecation, and the SHACL shapes on it, with
        whether any node shape applies them. term: an IRI, era:name, or a bare name."""
        return await guarded(tools.describe_term(term, env_of(env)), env_of(env))

    @server.tool(annotations=READ_ONLY)
    @checked
    async def concepts(scheme_or_property: str, env: str | None = None, lang: str = "en",
                       limit: int = 200) -> o.ConceptsOutput:
        """The codes of an ERA concept scheme, or of the scheme a property uses (era:inSkosConceptScheme),
        with labels and notations. Codes with no label, or with two, are flagged."""
        return await guarded(tools.concepts(scheme_or_property, env_of(env), lang, bounded(limit)), env_of(env))

    # ------------------------------------------------------------ schema (classes and shapes)

    schema = Schema(client)

    @server.tool(annotations=READ_ONLY)
    @checked
    async def class_profile(cls: str, register: str | None = None, include_deprecated: bool = False,
                            env: str | None = None) -> o.ClassProfileOutput:
        """What an ERA class carries: its properties (inherited ones too), ranges, code lists, register
        numbers, RCC flag, cardinalities from the SHACL shapes, and the properties that sit one hop out
        (era:etcs, era:contactLineSystem, era:trainDetectionSystem, era:tracksideHabd). cls: an IRI,
        era:name or bare name. register: rinf, eratv, d2 or rcc keeps only that register's properties.
        env: prod or uat. Deprecated properties are left out and counted unless include_deprecated."""
        return await guarded(schema.class_profile(cls, register, include_deprecated, env_of(env)), env_of(env))

    @server.tool(annotations=READ_ONLY)
    @checked
    async def shapes(target: str, env: str | None = None, queries: bool = True, offset: int = 0,
                     limit: int = 30) -> o.ShapesOutput:
        """The SHACL shapes on an ERA class, property or shape (IRI, era:name or era:shapes/Name): one row
        per property shape with severity, checks, message and the node shapes listing it; SPARQL
        constraints rebuilt as runnable queries; property shapes SHACL never applies are listed first and
        flagged. env: prod or uat. queries=false leaves the SPARQL out; offset and limit page long answers."""
        return await guarded(schema.shapes(target, env_of(env), queries, offset, bounded(limit, 200)),
                             env_of(env))

    # ------------------------------------------------------------ registers

    @server.tool(annotations=READ_ONLY)
    @checked
    async def organisation(code_or_name: str, env: str | None = None, limit: int = 20) -> o.OrganisationOutput:
        """Organisations in the Organisation Codes Register (OCR-KG), by 4-character code or by name or
        acronym: name, acronym, second code, allocation date, address, VAT and registration numbers,
        roles, revoked codes."""
        return await guarded(tools.organisation(code_or_name, env_of(env), bounded(limit, 100)), env_of(env))

    # ------------------------------------------------------------ RINF places: find_places, describe_place

    places = Places(tools)

    @server.tool(annotations=READ_ONLY)
    @checked
    async def find_places(text: str = "", type: str | None = None, country: str | None = None,
                          on: str | None = None, limit: int = 20) -> o.FindPlacesOutput:
        """RINF places in force on a date (default today), one row per real-world identifier: operational
        points (era:uopid), sections of line (line, start uopid, end uopid), tunnels (country,
        era:tunnelIdentification), primary locations (code) and lines (country, era:lineId or, where none is
        published, the @en label). text: a name (accents ignored: "KOLN" finds Köln, "Zuerich" Zürich) or an
        identifier: uopid (e.g. DE000KK, Köln Hbf; a name shaped like one, such as "PARIS", is searched as a name
        when no point has that id), line identifier (sections of that line), primary location code, tunnel name.
        type: operational_point, section, tunnel, primary_location or line; all five when omitted. country:
        ISO alpha-3; with no text, lists that country's places of the type. limit: rows per type (up to 1000).
        Each row: key, IRI, name, validity window, position (a POINT preferred), country (and where it was
        read), infrastructure manager, datasets, resources left out as ended or not yet valid. Matches with
        nothing in force on the date are listed under not_in_force. Production only."""
        return await guarded(places.find_places(text, type, country, on, bounded(limit, 1000)), "prod")

    @server.tool(annotations=READ_ONLY)
    @checked
    async def describe_place(place: str, type: str | None = None,
                             on: str | None = None) -> o.DescribePlaceOutput:
        """One RINF place: an IRI from find_places (any RINF resource, tracks included), or an identifier
        (uopid, primary location code, tunnel identification, line identifier). Gives its validity and whether
        it is in force on the date (default today; if not, the resource with the same key that is), position
        (WKT, a POINT preferred, signed coordinates read), its parameters with labels and RINF indices
        (coded values labelled; retired codes shown as codes and flagged; deprecated properties left out;
        track parameters on era:etcs, era:contactLineSystem, era:trainDetectionSystem and era:tracksideHabd
        included), what it declares not applicable or not yet available, its tracks, sidings, tunnels and
        platforms in force on the date (each by its own window), what it is part of, and its dataset graph.
        Production only."""
        return await guarded(places.describe_place(place, type, on), "prod")

    @server.tool(annotations=READ_ONLY)
    @checked
    async def vehicle_types(text: str, member_state: str | None = None, limit: int = 20) -> o.VehicleTypesOutput:
        """Vehicle types in UAT ERATV-KG, which is used for testing: its answers are not official (production
        ERATV-KG is closed). By name, alternative name or type number, optionally with an authorisation case
        for one Member State (ISO alpha-3). Gives names, Member States, area of use and the number of
        parameter sets."""
        return await guarded(tools.vehicle_types(text, member_state, bounded(limit, 100)), "uat")

    @server.tool(annotations=READ_ONLY)
    @checked
    async def registers(env: str | None = None, probe: bool = False) -> o.RegistersOutput:
        """The registers this server reaches, per environment, with their access: anonymous, or
        credentials (configured or not; the values are never shown). probe=true asks each one a
        one-line question and reports whether it answers."""
        return await guarded(tools.registers(env, probe))

    # ------------------------------------------------------------ SPARQL

    @server.tool(annotations=READ_ONLY)
    @checked
    async def sparql(query: str, repository: str, env: str | None = None,
                     max_rows: int | None = None, cursor: str | None = None) -> o.SparqlOutput:
        """Run a read-only SPARQL query (SELECT, ASK, CONSTRUCT, DESCRIBE) on one repository. The query is
        checked first: updates and SERVICE to other hosts are refused. A LIMIT is added to a query with
        none. max_rows defaults to the server's ERA_MAX_ROWS (200). Returns rows, whether they were cut,
        the lint warnings and the provenance. A SELECT with no LIMIT or OFFSET of its own pages: when
        rows were cut, send the same query again with cursor=next_cursor for the next page (null on the
        last). Give such a query an ORDER BY, or pages may overlap. Closed registers (EVR-KG, PROD
        ERADIS-KG) need credentials set where the server runs. EVR-KG also needs env: a call to it
        without env is refused, never sent to the default environment."""
        warnings = lint_rules.lint(query, repository)

        if not env and settings.needs_env(repository):  # refused before anything is sent, to any host
            return gap("bad_request", f"{repository} needs credentials and an explicit environment: give env "
                       f"({', '.join(settings.hosts)}). A call to it never falls back to {settings.default_env}.",
                       provenance={"repository": repository, "ontology_version": None})

        async def go():
            e = env_of(env)
            offset, page = 0, bounded(max_rows or settings.max_rows, paging.MAX_PAGE)
            if cursor:
                offset, page = paging.decode(cursor, e, repository, query)
            a = await client.query(e, repository, query, max_rows=page, offset=offset)
            out = a.as_dict()
            out["warnings"] = warnings
            if a.form == "select" and a.provenance["limit_added"] and not has_top_offset(query):
                more = a.truncated and a.rows and offset + len(a.rows) <= paging.MAX_OFFSET
                out["next_cursor"] = paging.encode(e, repository, query, offset + len(a.rows), page) if more else None
                if more and not has_top_order(query):
                    out.setdefault("notes", []).append(
                        "The query has no ORDER BY: GraphDB is not bound to return the rows in the same order "
                        "each time, so pages may overlap or miss rows. Add an ORDER BY to page reliably.")
            elif a.form == "select" and a.truncated and len(a.rows) == page:
                out.setdefault("notes", []).append(
                    f"The query has its own LIMIT or OFFSET and more rows than max_rows ({page}), so there is "
                    "no cursor: raise max_rows, or remove them and page with next_cursor.")
            return out

        return await guarded(go(), env_of(env))

    @server.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=False, idempotentHint=True))
    @checked
    def lint_sparql(query: str, repository: str | None = None) -> o.LintOutput:
        """Check a SPARQL query against the rules that silently give wrong answers on ERA's data
        (deprecated properties, retired codes, validity per place, positions, namespaces, unbound
        predicates) without running it. No warning does not mean the query is right."""
        from era_mcp.readonly import query_form
        try:
            form = query_form(query)
        except NotReadOnly as e:
            return {"read_only": False, "error": str(e), "warnings": lint_rules.lint(query, repository)}
        return {"read_only": True, "form": form, "warnings": lint_rules.lint(query, repository)}

    # ------------------------------------------------------------ resources and prompts

    @server.resource("era://registers", mime_type="application/json",
                     description="The registers, their environments and their access")
    async def registers_resource() -> str:
        return json.dumps(await tools.registers(None, False), indent=1)

    @server.resource("era://rules", mime_type="application/json",
                     description="The query rules lint_sparql checks, with when each was last measured")
    def rules_resource() -> str:
        return json.dumps([r.__dict__ for r in lint_rules.RULES], indent=1)

    @server.resource("era://catalogue/rinf-parameters", mime_type="application/json",
                     description="The RINF parameter catalogue built nightly: number, property, hop to the "
                                 "location, statement counts; the country datasets")
    async def rinf_parameters_resource() -> str:
        return json.dumps(await releases.catalogue(), ensure_ascii=False, separators=(",", ":"))

    @server.resource("era://queries", mime_type="application/json",
                     description="The verified SPARQL query sets (rcc, routebook) with their measurements")
    async def queries_resource() -> str:
        return json.dumps(await releases.query_index(), ensure_ascii=False, indent=1)

    @server.resource("era://queries/{set}/{name}", mime_type="text/plain",
                     description="One verified query (set rcc or routebook), or the set's README")
    async def query_resource(set: str, name: str) -> str:
        return await releases.query_text(set, name)

    @server.resource("era://ontology/{env}", mime_type="text/turtle",
                     description="graph/ontology of an environment as Turtle, with its version (large)")
    async def ontology_resource(env: str) -> str:
        return await releases.turtle(env, "ontology")

    @server.resource("era://shapes/{env}", mime_type="text/turtle",
                     description="The SHACL shapes of an environment's graph/shacl as Turtle (large)")
    async def shapes_resource(env: str) -> str:
        return await releases.turtle(env, "shacl")

    @server.prompt()
    def explain_parameter(parameter: str) -> str:
        """Explain a RINF or ERATV parameter: meaning, legal basis, codes, and who publishes it."""
        return (f"Explain the ERA parameter {parameter!r}. Use find_terms to find it, describe_term for its "
                "definition, indices, unit and shapes, and concepts if it is coded. Say whether it is used in "
                "route compatibility checks, and quote the provenance.")

    @server.prompt()
    def organisation_profile(code_or_name: str) -> str:
        """One organisation across the registers."""
        return (f"Profile the organisation {code_or_name!r}: use organisation for the register entry, then "
                "say which RINF datasets name it as infrastructure manager (sparql on rinf-plus, joining "
                "era:infrastructureManager on era:organisationCode). Report gaps as gaps.")

    return server


# ------------------------------------------------------------ hosting: Streamable HTTP (phase 3)

def hosting_middleware(settings: Settings) -> list[Any]:
    """Over HTTP: each message's bearer token, for the closed-register check, and the rate limit.
    Over stdio: nothing."""
    if settings.transport == "stdio":
        return []
    out: list[Any] = [auth.bind_principal]
    if settings.rate_limit > 0:
        out.append(ratelimit.ToolCallLimit(ratelimit.RateLimiter(settings.rate_limit, settings.rate_window_s)))
    return out


async def _health(request: Request) -> JSONResponse:
    return JSONResponse({"status": "ok"})  # liveness only: no query to ERA's endpoints


def http_app(server: MCPServer, settings: Settings, verifier: auth.JWTVerifier | None = None) -> Starlette:
    """The ASGI app: /mcp (a bearer token is optional, and checked when sent), /healthz and, with
    ERA_AUTH_ISSUER, the protected-resource metadata (RFC 9728). `verifier` is for tests."""
    if settings.host in auth.LOOPBACK:
        security = None  # the SDK's own Host and Origin checks for localhost
    else:
        # The reverse proxy checks Host; an Origin header (browsers send one) must be in ERA_ALLOWED_ORIGINS.
        security = TransportSecuritySettings(validate_host=False, allowed_origins=list(settings.allowed_origins))
    app = server.streamable_http_app(host=settings.host, transport_security=security)
    app.router.routes.append(Route("/healthz", _health, methods=["GET"]))
    if auth.enabled(settings):
        app.router.routes.extend(auth.metadata_routes(settings))
        app.add_middleware(AuthenticationMiddleware,
                           backend=auth.OptionalBearer(verifier or auth.JWTVerifier.from_settings(settings)),
                           on_error=auth.challenge(settings))
    return app


def main() -> None:
    logging.basicConfig(level=logging.INFO, stream=sys.stderr, format="%(levelname)s %(name)s: %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)  # one line per query is noise; errors still show
    settings = Settings.from_env()
    if settings.transport in ("http", "streamable-http"):
        import uvicorn

        try:
            warnings = auth.check(settings)
        except ValueError as e:
            raise SystemExit(f"era-mcp: {e}") from None
        for w in warnings:
            log.warning(w)
        app = http_app(build(settings), settings)
        closed = ("with a bearer token carrying " + repr(settings.auth_scope) if auth.enabled(settings)
                  else "shared (ERA_ALLOW_SHARED_CREDENTIALS=1)" if settings.allow_shared_credentials else "off")
        limit = (f"{settings.rate_limit} tool calls per {settings.rate_window_s:g} s per client"
                 if settings.rate_limit > 0 else "no rate limit")
        log.info("serving Streamable HTTP on %s:%s/mcp; closed registers %s; %s",
                 settings.host, settings.port, closed, limit)
        # No access log: client addresses are not kept by default. FORWARDED_ALLOW_IPS names the proxy
        # whose X-Forwarded-For uvicorn trusts for the client address.
        uvicorn.run(app, host=settings.host, port=settings.port, access_log=False, server_header=False)
    else:
        build(settings).run("stdio")


if __name__ == "__main__":
    main()
