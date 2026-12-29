"""SPARQL client: calls ERA's GraphDB endpoints directly, with provenance on every answer.

- read-only: every query is parsed first (design rule 8);
- bounded: a LIMIT is added when the query has none, and the answer says it was cut;
- gentle: one shared cap on queries in flight, a client timeout under GraphDB's 120 s, one retry;
- explicit about gaps: 401 and timeouts come back as answers saying why, not as empty lists;
- credentials go only to the closed register they belong to, over HTTPS, with no redirects.
"""
from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from urllib.parse import quote, urlsplit

import httpx

from era_mcp import credentials
from era_mcp.config import Register, Settings
from era_mcp.readonly import query_form, with_limit

USER_AGENT = "era-mcp/0.1 (+https://github.com/gatemezing/onto-dissemination/tree/main/era-mcp)"
WORKBENCH_MAX = 7900  # longest escaped workbench address that opened in a browser (era-graph Rule 6)


class EndpointError(RuntimeError):
    """The endpoint could not answer. `kind` is one of: unauthorised, timeout, refused, bad_request, error."""

    def __init__(self, kind: str, message: str, status: int | None = None):
        super().__init__(message)
        self.kind = kind
        self.status = status


def notice(env: str) -> str:
    """The first line of every answer from a test environment (design rule 9)."""
    return f"Answer from the {env.upper()} test environment, not production."


@dataclass
class Answer:
    form: str
    columns: list[str]
    rows: list[dict[str, Any]]
    text: str | None
    truncated: bool
    provenance: dict[str, Any]

    def as_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {}
        if self.provenance.get("environment") != "prod":
            out["notice"] = notice(self.provenance["environment"])
        out.update(columns=self.columns, rows=self.rows, row_count=len(self.rows), truncated=self.truncated)
        if self.text is not None:
            out["text"] = self.text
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
                    add_limit: bool = True) -> Answer:
        reg = self.settings.register(env, repository)
        form = query_form(query)
        max_rows = max_rows or self.settings.max_rows
        limited = with_limit(query, max_rows + 1) if add_limit and form == "select" else None
        sent = limited or query
        limit_added = limited is not None
        accept = {"select": "application/sparql-results+json", "ask": "application/sparql-results+json",
                  "construct": "text/turtle", "describe": "text/turtle"}[form]
        endpoint = self.settings.endpoint(reg)
        cred = self.settings.credential(reg, self._environ)
        started = time.monotonic()
        response = await self._post(reg, endpoint, sent, accept, cred)
        elapsed = round(time.monotonic() - started, 3)

        columns: list[str] = []
        rows: list[dict[str, Any]] = []
        text = None
        truncated = False
        if form == "select":
            data = response.json()
            columns = data["head"].get("vars", [])
            rows = [{k: _binding(v) for k, v in b.items()} for b in data["results"]["bindings"]]
            truncated = len(rows) > max_rows
            rows = rows[:max_rows]
        elif form == "ask":
            columns, rows = ["boolean"], [{"boolean": response.json().get("boolean")}]
        else:
            text = response.text
            limit_chars = max_rows * 200
            truncated = len(text) > limit_chars
            text = text[:limit_chars]
        provenance = {
            "environment": reg.env,
            "repository": reg.repository,
            "endpoint": endpoint,
            "authenticated": cred is not None,
            "query": sent,
            "limit_added": limit_added,
            "elapsed_s": elapsed,
            "measured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "workbench": self.workbench_link(reg, sent) if not reg.closed else None,
        }
        return Answer(form, columns, rows, text, truncated, provenance)

    async def _post(self, reg: Register, endpoint: str, query: str, accept: str,
                    cred: credentials.Credential | None) -> httpx.Response:
        auth = None
        if cred is not None:
            if urlsplit(endpoint).scheme != "https":
                raise EndpointError("refused", f"credentials are only sent over HTTPS, not to {endpoint}")
            auth = httpx.BasicAuth(cred.user, cred.password.reveal())
        headers = {"Accept": accept, "User-Agent": USER_AGENT}
        data = {"query": query, "infer": "false"}
        secret = cred.password if cred else None
        last: Exception | None = None
        for attempt in range(2):
            try:
                async with self._limit:
                    async with httpx.AsyncClient(transport=self._transport, timeout=self.settings.timeout_s,
                                                 follow_redirects=cred is None) as http:
                        r = await http.post(endpoint, data=data, headers=headers, auth=auth)
            except httpx.TimeoutException:
                last = EndpointError("timeout", f"{reg.key()} did not answer within {self.settings.timeout_s:g} s")
            except httpx.HTTPError as e:
                last = EndpointError("error", credentials.redact(f"{reg.key()} could not be reached: {e}", secret))
            else:
                if r.status_code == 200:
                    return r
                if r.status_code in (401, 403):
                    if cred is None and reg.closed:
                        hint = _credential_hint(reg, self.settings)
                    elif cred is None:
                        hint = "the register refused anonymous access; it may have closed since it was last checked"
                    else:
                        hint = f"the configured user {cred.user!r} ({cred.source}) was refused"
                    raise EndpointError("unauthorised", f"{reg.key()} answered {r.status_code}: {hint}", r.status_code)
                body = credentials.redact(r.text[:500], secret)
                if r.status_code == 400:  # GraphDB's MALFORMED QUERY: the query is wrong, not the endpoint
                    raise EndpointError("bad_request", f"{reg.key()} refused the query: {body}", 400)
                last = EndpointError("error", f"{reg.key()} answered {r.status_code}: {body}", r.status_code)
                if r.status_code < 500:
                    raise last
            if attempt == 0:
                await asyncio.sleep(1.0)
        assert last is not None
        raise last


def _credential_hint(reg: Register, settings: Settings) -> str:
    env = reg.env.upper()
    repo = reg.repository.upper().replace("-", "_")
    if settings.transport != "stdio" and not settings.allow_shared_credentials:
        return ("it needs credentials, and this server runs over HTTP, where every client would share them: "
                "they are disabled unless ERA_ALLOW_SHARED_CREDENTIALS=1")
    return (f"it needs credentials: set ERA_{env}_{repo}_USER and ERA_{env}_{repo}_PASSWORD "
            f"(or ERA_{env}_USER / ERA_{env}_PASSWORD, a …_PASSWORD_FILE, or the keychain) in the "
            f"environment the server starts in")
