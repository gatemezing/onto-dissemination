"""The MCP server: tools, resources, prompts and the instructions sent at connection."""
from __future__ import annotations

import json
import logging
import sys
from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from era_mcp import __version__, credentials, lint as lint_rules
from era_mcp.config import Settings
from era_mcp.readonly import NotReadOnly
from era_mcp.sparql import Client, EndpointError, notice
from era_mcp.tools import Tools, gap, unreachable

INSTRUCTIONS = """Tools for the European Union Agency for Railways' knowledge graph: RINF, the Organisation \
Codes Register, ERATV, ERADIS, VKM, EVR, the ERA ontology, its code lists and its SHACL shapes.
- Use production (env=prod) unless the user asks for a test environment; answers from UAT or TST say so.
- Answer data questions for a date: ask for one, or say you used today.
- An answer with a "gap" field is an answer: say which gap (no_match, not_published, not_reachable, \
bad_request) instead of guessing.
- Quote the provenance (environment, repository, query) when you report a figure.
- Prefer the domain tools; use sparql for what they don't cover, and lint_sparql before writing your own query.
- EVR-KG and PROD ERADIS-KG need credentials that the person running the server configures; never ask \
for a password."""

READ_ONLY = ToolAnnotations(readOnlyHint=True, openWorldHint=True, idempotentHint=True)

log = logging.getLogger("era_mcp")


def build(settings: Settings | None = None, client: Client | None = None) -> MCPServer:
    settings = settings or Settings.from_env()
    client = client or Client(settings)
    tools = Tools(client)
    server = MCPServer("era", title="ERA knowledge graph", version=__version__, instructions=INSTRUCTIONS)

    def env_of(env: str | None) -> str:
        return (env or settings.default_env).lower()

    def bounded(n: int, cap: int = 1000) -> int:
        return max(1, min(int(n), cap))

    async def guarded(coro, env: str | None = None) -> dict[str, Any]:
        try:
            out = await coro
        except (ValueError, NotReadOnly) as e:
            out = gap("bad_request", str(e))
        except credentials.CredentialError as e:
            out = gap("not_reachable", str(e), reason="misconfigured")
        except EndpointError as e:
            out = unreachable(e)
        if env in settings.hosts and env != "prod" and "notice" not in out:
            out = {"notice": notice(env), **out}  # a test environment says so first (design rule 9)
        return out

    # ------------------------------------------------------------ ontology

    @server.tool(annotations=READ_ONLY)
    async def find_terms(text: str, kind: str | None = None, include_deprecated: bool = False,
                         env: str | None = None, limit: int = 25) -> dict[str, Any]:
        """Find ERA ontology classes and properties by label, name, or register number.

        text: words of the label or name (e.g. "maximum permitted speed"), or a RINF index (1.1.1.1.2.5),
        an ERATV index (4.1.2.1) or a TSI OPE Appendix D2 index. kind: class, property or annotation.
        Deprecated terms are left out unless include_deprecated is true; they then show what replaces them.
        """
        return await guarded(tools.find_terms(text, kind, include_deprecated, env_of(env), bounded(limit, 200)),
                             env_of(env))

    @server.tool(annotations=READ_ONLY)
    async def describe_term(term: str, env: str | None = None) -> dict[str, Any]:
        """One ERA ontology term: labels, definitions, domains and ranges (union members listed once),
        register indices, RCC flag, code list, unit, deprecation, and the SHACL shapes on it, with
        whether any node shape applies them. term: an IRI, era:name, or a bare name."""
        return await guarded(tools.describe_term(term, env_of(env)), env_of(env))

    @server.tool(annotations=READ_ONLY)
    async def concepts(scheme_or_property: str, env: str | None = None, lang: str = "en",
                       limit: int = 200) -> dict[str, Any]:
        """The codes of an ERA concept scheme, or of the scheme a property uses (era:inSkosConceptScheme),
        with labels and notations. Codes with no label, or with two, are flagged."""
        return await guarded(tools.concepts(scheme_or_property, env_of(env), lang, bounded(limit)), env_of(env))

    # ------------------------------------------------------------ registers

    @server.tool(annotations=READ_ONLY)
    async def organisation(code_or_name: str, env: str | None = None, limit: int = 20) -> dict[str, Any]:
        """Organisations in the Organisation Codes Register (OCR-KG), by 4-character code or by name or
        acronym: name, acronym, second code, allocation date, address, VAT and registration numbers,
        roles, revoked codes."""
        return await guarded(tools.organisation(code_or_name, env_of(env), bounded(limit, 100)), env_of(env))

    @server.tool(annotations=READ_ONLY)
    async def operational_points(text_or_uopid: str, country: str | None = None, on: str | None = None,
                                 limit: int = 20) -> dict[str, Any]:
        """RINF operational points in force on a date (default today), by unique OP id (e.g. DE15705)
        or by name, optionally in one country (ISO alpha-3). One row per OP id, with type, country,
        infrastructure manager (code and OCR name), position (WKT, a POINT preferred) and dataset graph.
        Production only."""
        return await guarded(tools.operational_points(text_or_uopid, country, on, bounded(limit, 100)))

    @server.tool(annotations=READ_ONLY)
    async def vehicle_types(text: str, member_state: str | None = None, limit: int = 20) -> dict[str, Any]:
        """Authorised vehicle types in ERATV-KG (UAT test environment: production ERATV-KG is closed), by
        name, alternative name or type number, optionally with an authorisation case for one Member
        State (ISO alpha-3). Gives names, Member States, area of use and the number of parameter sets."""
        return await guarded(tools.vehicle_types(text, member_state, bounded(limit, 100)))

    @server.tool(annotations=READ_ONLY)
    async def registers(env: str | None = None, probe: bool = False) -> dict[str, Any]:
        """The registers this server reaches, per environment, with their access: anonymous, or
        credentials (configured or not; the values are never shown). probe=true asks each one a
        one-line question and reports whether it answers."""
        return await guarded(tools.registers(env, probe))

    # ------------------------------------------------------------ SPARQL

    @server.tool(annotations=READ_ONLY)
    async def sparql(query: str, repository: str, env: str | None = None,
                     max_rows: int | None = None) -> dict[str, Any]:
        """Run a read-only SPARQL query (SELECT, ASK, CONSTRUCT, DESCRIBE) on one repository. The query is
        checked first: updates and SERVICE to other hosts are refused. A LIMIT is added to a SELECT with
        none. max_rows defaults to the server's ERA_MAX_ROWS (200). Returns rows, whether they were cut,
        the lint warnings and the provenance. Closed registers (EVR-KG, PROD ERADIS-KG) need credentials
        set where the server runs."""
        warnings = lint_rules.lint(query, repository)

        async def go():
            a = await client.query(env_of(env), repository, query,
                                   max_rows=bounded(max_rows or settings.max_rows, 5000))
            out = a.as_dict()
            out["warnings"] = warnings
            return out

        return await guarded(go(), env_of(env))

    @server.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=False, idempotentHint=True))
    def lint_sparql(query: str, repository: str | None = None) -> dict[str, Any]:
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


def main() -> None:
    logging.basicConfig(level=logging.INFO, stream=sys.stderr, format="%(levelname)s %(name)s: %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)  # one line per query is noise; errors still show
    settings = Settings.from_env()
    server = build(settings)
    if settings.transport in ("http", "streamable-http"):
        log.info("serving Streamable HTTP on port %s", settings.port)
        server.run("streamable-http", port=settings.port)
    else:
        server.run("stdio")


if __name__ == "__main__":
    main()
