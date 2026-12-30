"""SPARQL client: calls ERA's GraphDB endpoints directly, with provenance on every answer.

- read-only: every query is parsed first (design rule 8);
- bounded: a LIMIT is added when the query has none, the answer is read as a stream and never past
  ERA_MAX_BYTES, and the answer says when it was cut;
- gentle: one shared cap on queries in flight, a client timeout under GraphDB's 120 s, a total deadline per
  call, and one retry only when the request never reached GraphDB or a 502, 503 or 504 came back quickly;
- explicit about gaps: 401 and timeouts come back as answers saying why, not as empty lists;
- credentials go only to the closed register they belong to, over HTTPS, with no redirects.
"""
from __future__ import annotations

import asyncio
import codecs
import json
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any
from urllib.parse import quote, urlsplit

import httpx

from era_mcp import credentials
from era_mcp.config import Register, Settings
from era_mcp.readonly import query_form, with_limit

USER_AGENT = "era-mcp/0.1 (+https://github.com/gatemezing/onto-dissemination/tree/main/era-mcp)"
WORKBENCH_MAX = 7900  # longest escaped workbench address that opened in a browser (era-graph Rule 6)
TEXT_BYTES_PER_ROW = 200  # CONSTRUCT and DESCRIBE text: at most this many bytes per row of max_rows
ERROR_BODY_BYTES = 2000  # what is read of an error answer: enough for GraphDB's message
RETRY_WITHIN_S = 10.0  # a 502, 503 or 504 that came back this fast is retried once; a slower one is not


class EndpointError(RuntimeError):
    """The endpoint could not answer. `kind` is one of: unauthorised, timeout, refused, bad_request, error."""

    def __init__(self, kind: str, message: str, status: int | None = None):
        super().__init__(message)
        self.kind = kind
        self.status = status


def notice(env: str) -> str:
    """The first line of every answer from a test environment (design rule 9). UAT, TST and dev hold test data:
    none of it is official, whatever a register's title."""
    return (f"Answer from the {env.upper()} test environment: not official data. Ask production (env=prod) for "
            f"official answers.")


@dataclass
class Answer:
    form: str
    columns: list[str]
    rows: list[dict[str, Any]]
    text: str | None
    truncated: bool
    provenance: dict[str, Any]
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {}
        if self.provenance.get("environment") != "prod":
            out["notice"] = notice(self.provenance["environment"])
        out.update(columns=self.columns, rows=self.rows, row_count=len(self.rows), truncated=self.truncated)
        if self.text is not None:
            out["text"] = self.text
        if self.notes:
            out["notes"] = self.notes
        out["provenance"] = self.provenance
        return out


def _binding(b: dict[str, Any]) -> Any:
    v = b.get("value")
    t = b.get("type")
    if t == "uri":
        return v
    if t == "bnode":
        return "_:" + v
    dt = b.get("datatype", "")
    if dt.endswith("#boolean"):
        return v == "true"
    if dt.endswith(("#integer", "#int", "#long", "#short")):
        try:
            return int(v)
        except ValueError:
            return v
    if dt.endswith(("#decimal", "#double", "#float")):
        try:
            return float(v)
        except ValueError:
            return v
    if b.get("xml:lang"):
        return {"value": v, "lang": b["xml:lang"]}
    return v


class Client:
    def __init__(self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None,
                 environ: dict[str, str] | None = None):
        self.settings = settings
        self._transport = transport
        self._environ = environ
        self._limit = asyncio.Semaphore(settings.concurrency)

    def workbench_link(self, reg: Register, query: str) -> str | None:
        url = (f"{self.settings.hosts[reg.env]}/sparql?repositoryId={quote(reg.repository)}"
               f"&infer=false&sameAs=false&query={quote(query, safe='')}")
        return url if len(url) <= WORKBENCH_MAX else None

    async def query(self, env: str, repository: str, query: str, max_rows: int | None = None,
                    add_limit: bool = True, max_bytes: int | None = None, offset: int = 0) -> Answer:
        """Run one query. max_rows and max_bytes default to ERA_MAX_ROWS and ERA_MAX_BYTES; a tool that reads a
        known, larger graph for itself (the shapes, a release file) passes its own max_bytes. offset, above 0,
        is sent with the added LIMIT, for the next page of a SELECT that has neither of its own."""
        reg = self.settings.register(env, repository)
        form = query_form(query)
        max_rows = max_rows or self.settings.max_rows
        # SELECT asks for one row more, to tell a full answer from a cut one. CONSTRUCT and DESCRIBE get a
        # LIMIT on their solutions; their triples cannot be counted against it, so the answer says so.
        limit = max_rows + 1 if form == "select" else max_rows
        if offset and (form != "select" or not add_limit):
            raise ValueError("only a SELECT can be paged")
        limited = with_limit(query, limit, offset) if add_limit and form != "ask" else None
        if offset and limited is None:
            raise ValueError("a cursor pages only a SELECT with no LIMIT or OFFSET of its own")
        sent = limited or query
        limit_added = limited is not None
        accept = {"select": "application/sparql-results+json", "ask": "application/sparql-results+json",
                  "construct": "text/turtle", "describe": "text/turtle"}[form]
        cap = max_bytes or self.settings.max_bytes
        if form in ("construct", "describe"):
            cap = min(cap, max_rows * TEXT_BYTES_PER_ROW)
        endpoint = self.settings.endpoint(reg)
        cred = self.settings.credential(reg, self._environ)
        started = time.monotonic()
        body, cut = await self._post(reg, endpoint, sent, accept, cred, cap)
        elapsed = round(time.monotonic() - started, 3)

        columns: list[str] = []
        rows: list[dict[str, Any]] = []
        text = None
        notes: list[str] = []
        if form == "select":
            if cut:
                columns, bindings = complete_bindings(body)
            else:
                data = json.loads(body)
                columns, bindings = data["head"].get("vars", []), data["results"]["bindings"]
            rows = [{k: _binding(v) for k, v in b.items()} for b in bindings]
            truncated = cut or len(rows) > max_rows
            rows = rows[:max_rows]
            if cut:
                notes.append(f"The answer passed {cap:,} bytes (ERA_MAX_BYTES) and was cut: the {len(rows):,} "
                             f"complete rows read are kept. Ask for fewer rows, or fewer or shorter columns.")
        elif form == "ask":
            if cut:
                raise EndpointError("error", f"{reg.key()}'s ASK answer passed {cap:,} bytes (ERA_MAX_BYTES)")
            truncated = False
            columns, rows = ["boolean"], [{"boolean": json.loads(body).get("boolean")}]
        else:
            text = _decode(body)
            truncated = cut
            if cut:
                text = complete_statements(text)
                notes.append(f"The answer passed {cap:,} bytes ({TEXT_BYTES_PER_ROW} a row of max_rows, at most "
                             f"ERA_MAX_BYTES) and was cut after its last complete statement.")
            if limit_added:
                notes.append(f"LIMIT {limit} was added to the query's solutions, so the graph may hold more "
                             f"triples than shown. Give the query its own LIMIT to choose.")
        provenance = {
            "environment": reg.env,
            "repository": reg.repository,
            "endpoint": endpoint,
            "authenticated": cred is not None,
            "query": sent,
            "limit_added": limit_added,
            **({"offset": offset} if offset else {}),
            "bytes_read": len(body),
            "max_bytes": cap,
            "elapsed_s": elapsed,
            "measured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "workbench": self.workbench_link(reg, sent) if not reg.closed else None,
        }
        return Answer(form, columns, rows, text, truncated, provenance, notes)

    async def _post(self, reg: Register, endpoint: str, query: str, accept: str,
                    cred: credentials.Credential | None, cap: int) -> tuple[bytes, bool]:
        """The answer's body, at most `cap` bytes of it, and whether there was more.

        The call has a total deadline (ERA_DEADLINE_S), the wait for a free slot included. It is retried once,
        only when the request never reached GraphDB (a connection error) or when a 502, 503 or 504 came back
        within RETRY_WITHIN_S. A query that timed out or failed slowly is not sent again: GraphDB would run
        it a second time.
        """
        auth = None
        if cred is not None:
            if urlsplit(endpoint).scheme != "https":
                raise EndpointError("refused", f"credentials are only sent over HTTPS, not to {endpoint}")
            auth = httpx.BasicAuth(cred.user, cred.password.reveal())
        headers = {"Accept": accept, "User-Agent": USER_AGENT}
        data = {"query": query, "infer": "false"}
        secret = cred.password if cred else None
        loop = asyncio.get_running_loop()
        deadline_s = self.settings.deadline_s
        deadline = loop.time() + deadline_s
        last: EndpointError | None = None
        def past_deadline(started: float, slot: float | None) -> EndpointError:
            if slot is None:
                why = ", all of it waiting for a free slot (ERA_CONCURRENCY)"
            elif slot - started >= 1:
                why = f", {slot - started:.0f} s of it waiting for a free slot (ERA_CONCURRENCY)"
            else:
                why = ""
            return EndpointError("timeout", f"{reg.key()} did not answer within the call's deadline of "
                                            f"{deadline_s:g} s (ERA_DEADLINE_S){why}")

        for attempt in range(2):
            started = loop.time()
            slot: float | None = None
            timeout = self.settings.timeout_s
            try:
                async with asyncio.timeout_at(deadline):
                    async with self._limit:
                        slot = loop.time()
                        timeout = min(self.settings.timeout_s, deadline - slot)
                        async with httpx.AsyncClient(transport=self._transport, timeout=timeout,
                                                     follow_redirects=cred is None) as http:
                            async with http.stream("POST", endpoint, data=data, headers=headers,
                                                   auth=auth) as r:
                                status = r.status_code
                                if status == 200:
                                    return await read_capped(r, cap)
                                error_body, _ = await read_capped(r, ERROR_BODY_BYTES)
            except TimeoutError:
                raise past_deadline(started, slot) from None
            except (httpx.ConnectError, httpx.ConnectTimeout) as e:  # the query never reached GraphDB
                last = EndpointError("error", credentials.redact(f"{reg.key()} could not be reached: {e}", secret))
            except httpx.TimeoutException:
                if timeout < self.settings.timeout_s:  # httpx's timeout was the rest of the deadline
                    raise past_deadline(started, slot) from None
                raise EndpointError("timeout", f"{reg.key()} did not answer within {timeout:g} s "
                                               f"(ERA_TIMEOUT_S)") from None
            except httpx.HTTPError as e:
                raise EndpointError("error", credentials.redact(f"{reg.key()} failed: {e}", secret)) from None
            else:
                if status in (401, 403):
                    if cred is None and reg.closed:
                        hint = _credential_hint(reg, self.settings)
                    elif cred is None:
                        hint = "the register refused anonymous access; it may have closed since it was last checked"
                    else:
                        hint = f"the configured user {cred.user!r} ({cred.source}) was refused"
                    raise EndpointError("unauthorised", f"{reg.key()} answered {status}: {hint}", status)
                body = credentials.redact(_decode(error_body)[:500], secret)
                if status == 400:  # GraphDB's MALFORMED QUERY: the query is wrong, not the endpoint
                    raise EndpointError("bad_request", f"{reg.key()} refused the query: {body}", 400)
                last = EndpointError("error", f"{reg.key()} answered {status}: {body}", status)
                if status not in (502, 503, 504) or loop.time() - started > RETRY_WITHIN_S:
                    raise last
            if attempt == 0:
                pause = min(1.0, deadline - loop.time())
                if pause <= 0:
                    break
                await asyncio.sleep(pause)
        assert last is not None
        raise last


async def read_capped(r: httpx.Response, cap: int) -> tuple[bytes, bool]:
    """At most `cap` bytes of a streamed body, and whether there was more.

    The rest is never read: leaving the stream closes the connection.
    """
    buf = bytearray()
    async for chunk in r.aiter_bytes():
        room = cap - len(buf)
        if len(chunk) > room:
            buf += chunk[:room]
            return bytes(buf), True
        buf += chunk
    return bytes(buf), False


def _decode(raw: bytes) -> str:
    """The UTF-8 text of a body that may end in the middle of a character."""
    return codecs.getincrementaldecoder("utf-8")(errors="replace").decode(raw, final=False)


_JSON = json.JSONDecoder()


def complete_bindings(raw: bytes) -> tuple[list[str], list[dict[str, Any]]]:
    """The variables and the complete rows of a SPARQL JSON answer that was cut short.

    GraphDB writes `head` before `results`. A row is kept only when its closing brace was read.
    """
    text = _decode(raw)
    columns: list[str] = []
    m = re.search(r'"head"\s*:\s*', text)
    if m:
        try:
            columns = _JSON.raw_decode(text, m.end())[0].get("vars", [])
        except (ValueError, AttributeError):
            pass
    rows: list[dict[str, Any]] = []
    m = re.search(r'"bindings"\s*:\s*\[', text)
    if m:
        i, n = m.end(), len(text)
        while True:
            while i < n and text[i] in " \t\r\n,":
                i += 1
            if i >= n or text[i] == "]":
                break
            try:
                row, i = _JSON.raw_decode(text, i)
            except ValueError:  # the row the cut fell in
                break
            if not isinstance(row, dict):
                break
            rows.append(row)
    return columns, rows


# Turtle tokens, tried in this order at each position. A complete long string comes before an unterminated
# one (where the scan stops), and both before short strings, so the content of a long string is never read
# as statements. The long and short string patterns follow the Turtle grammar.
_LONG_DQ = r'"""(?:(?:"|"")?(?:[^"\\]|\\.))*"""'
_LONG_SQ = r"'''(?:(?:'|'')?(?:[^'\\]|\\.))*'''"
_SHORT_DQ = r'"(?:[^"\\\n]|\\.)*"'
_SHORT_SQ = r"'(?:[^'\\\n]|\\.)*'"
_TURTLE = re.compile("|".join([
    r"(?P<ws>\s+)",
    r"(?P<comment>#[^\n]*)",
    r"(?P<iri><[^>\n]*>)",
    f"(?P<long>{_LONG_DQ}|{_LONG_SQ})",
    "(?P<open>\"{3}|'{3})",
    f"(?P<short>{_SHORT_DQ}|{_SHORT_SQ})",
    r"(?P<dot>\.(?=\s))",
    "(?P<other>[^\\s\"'<#.]+|\\.)",
]), re.DOTALL)


def complete_statements(text: str) -> str:
    """A cut Turtle document up to the end of its last complete statement, prefix lines included."""
    end = pos = 0
    while pos < len(text):
        m = _TURTLE.match(text, pos)
        if m is None or m.lastgroup == "open":  # a string or IRI the cut fell in
            break
        if m.lastgroup == "dot":
            end = m.end()
        pos = m.end()
    return text[:end] + "\n" if end else ""


def _credential_hint(reg: Register, settings: Settings) -> str:
    env = reg.env.upper()
    repo = reg.repository.upper().replace("-", "_")
    if settings.transport != "stdio" and not settings.allow_shared_credentials:
        return ("it needs credentials, and this server runs over HTTP, where every client would share them: "
                "they are disabled unless ERA_ALLOW_SHARED_CREDENTIALS=1")
    return (f"it needs credentials: set ERA_{env}_{repo}_USER and ERA_{env}_{repo}_PASSWORD "
            f"(or ERA_{env}_USER / ERA_{env}_PASSWORD, a …_PASSWORD_FILE, or the keychain) in the "
            f"environment the server starts in")
