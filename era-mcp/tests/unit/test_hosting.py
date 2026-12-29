"""Hosting over Streamable HTTP: bind address, rate limits, and OAuth in front of the closed registers.

No network and no real identity provider: the signing keys are generated here, the issuer's metadata
and JWKS are served by an httpx.MockTransport, and so are ERA's SPARQL endpoints. The MCP requests go
through the whole ASGI app (Starlette, the SDK's Streamable HTTP transport, the server middleware).
"""
import contextlib
import json
import logging
import time

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec, rsa

from era_mcp import auth, ratelimit
from era_mcp.config import Settings
from era_mcp.server import build, hosting_middleware, http_app, main
from era_mcp.sparql import Client

ISSUER = "https://idp.example"
PUBLIC_URL = "https://era-mcp.example/mcp"
SCOPE = "era-mcp:closed-registers"
PASSWORD = "evr-Pa55-for-tests"
ENVIRON = {"ERA_UAT_EVR_KG_USER": "reader", "ERA_UAT_EVR_KG_PASSWORD": PASSWORD}
SELECT_JSON = {"head": {"vars": ["x"]}, "results": {"bindings": [{"x": {"type": "literal", "value": "1"}}]}}
LEGACY = "2025-11-25"


@pytest.fixture(scope="module")
def keys():
    good = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = jwt.algorithms.RSAAlgorithm.to_jwk(good.public_key(), as_dict=True)
    jwk.update(kid="k1", use="sig", alg="RS256")
    return {"good": good, "other": other, "jwks": {"keys": [jwk]}}


class IdP:
    """The issuer's metadata (RFC 8414) and JWKS, counted."""

    def __init__(self, jwks):
        self.jwks = jwks
        self.calls: list[str] = []

    def transport(self):
        def handler(request: httpx.Request) -> httpx.Response:
            self.calls.append(request.url.path)
            if request.url.path == "/.well-known/oauth-authorization-server":
                return httpx.Response(200, json={"issuer": ISSUER, "jwks_uri": f"{ISSUER}/jwks"})
            if request.url.path == "/jwks":
                return httpx.Response(200, json=self.jwks)
            return httpx.Response(404)
        return httpx.MockTransport(handler)


def mint(key, *, kid="k1", alg="RS256", typ="at+jwt", **claims):
    now = int(time.time())
    body = {"iss": ISSUER, "aud": PUBLIC_URL, "sub": "user-1", "client_id": "client-1", "iat": now,
            "exp": now + 300, "scope": SCOPE}
    body.update(claims)
    body = {k: v for k, v in body.items() if v is not None}
    return jwt.encode(body, key, algorithm=alg, headers={"kid": kid, "typ": typ})


def hosted(**kw):
    base = dict(transport="streamable-http", auth_issuer=ISSUER, public_url=PUBLIC_URL, auth_scope=SCOPE)
    base.update(kw)
    return Settings(**base)


class Endpoints:
    """ERA's SPARQL endpoints, recorded: nothing leaves the test."""

    def __init__(self):
        self.seen: list[httpx.Request] = []

    def transport(self):
        def handler(request: httpx.Request) -> httpx.Response:
            self.seen.append(request)
            body = request.content.decode()
            return httpx.Response(200, json={"head": {}, "boolean": True} if "ASK" in body else SELECT_JSON)
        return httpx.MockTransport(handler)

    def to(self, repo):
        return [r for r in self.seen if r.url.path.endswith("/" + repo)]


@contextlib.asynccontextmanager
async def serve(settings, keys, endpoints=None, idp=None):
    endpoints = endpoints or Endpoints()
    idp = idp or IdP(keys["jwks"])
    client = Client(settings, transport=endpoints.transport(), environ=ENVIRON)
    verifier = auth.JWTVerifier.from_settings(settings, transport=idp.transport()) if auth.enabled(settings) else None
    app = http_app(build(settings, client), settings, verifier=verifier)
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1:8000") as http:
            yield http


def messages(r: httpx.Response) -> list[dict]:
    if r.headers.get("content-type", "").startswith("application/json"):
        return [r.json()]
    return [json.loads(line[5:]) for line in r.text.splitlines() if line.startswith("data:") and line[5:].strip()]


class Session:
    """A legacy (2025-11-25) Streamable HTTP session, as most clients open one today."""

    def __init__(self, http, token=None, headers=None):
        self.http = http
        self.headers = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json",
                        **(headers or {})}
        if token:
            self.headers["Authorization"] = f"Bearer {token}"
        self.id = 1

    async def open(self) -> httpx.Response:
        r = await self.http.post("/mcp", headers=self.headers, json={
            "jsonrpc": "2.0", "id": 0, "method": "initialize",
            "params": {"protocolVersion": LEGACY, "capabilities": {}, "clientInfo": {"name": "test", "version": "0"}}})
        if r.status_code == 200:
            self.headers.update({"mcp-session-id": r.headers["mcp-session-id"], "mcp-protocol-version": LEGACY})
            await self.http.post("/mcp", headers=self.headers, json={"jsonrpc": "2.0", "method": "notifications/initialized"})
        return r

    async def call(self, tool, **arguments) -> dict:
        self.id += 1
        r = await self.http.post("/mcp", headers=self.headers, json={
            "jsonrpc": "2.0", "id": self.id, "method": "tools/call", "params": {"name": tool, "arguments": arguments}})
        assert r.status_code == 200, r.text
        result = messages(r)[-1]["result"]
        text = json.loads(result["content"][0]["text"])
        return {"is_error": result.get("isError", False), **text}


EVR = dict(query="ASK { ?s ?p ?o }", repository="EVR-KG", env="uat")
VKM = dict(query="ASK { ?s ?p ?o }", repository="VKM-KG", env="uat")


# ------------------------------------------------------------ bind address

def test_bind_address_is_loopback_unless_set():
    assert Settings().host == "127.0.0.1"
    assert Settings.from_env({}).host == "127.0.0.1"
    assert Settings.from_env({"ERA_HOST": ""}).host == "127.0.0.1"
    assert Settings.from_env({"ERA_HOST": "0.0.0.0"}).host == "0.0.0.0"


def test_main_binds_where_told(monkeypatch):
    import uvicorn
    seen = {}
    monkeypatch.setattr(uvicorn, "run", lambda app, **kw: seen.update(kw))
    for k in ("ERA_HOST", "ERA_AUTH_ISSUER", "ERA_ALLOW_SHARED_CREDENTIALS"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("ERA_TRANSPORT", "http")
    main()
    assert seen["host"] == "127.0.0.1" and seen["access_log"] is False
    monkeypatch.setenv("ERA_HOST", "0.0.0.0")
    main()
    assert seen["host"] == "0.0.0.0"


def test_main_refuses_an_unsafe_configuration(monkeypatch):
    import uvicorn
    monkeypatch.setattr(uvicorn, "run", lambda app, **kw: pytest.fail("must not start"))
    monkeypatch.setenv("ERA_TRANSPORT", "http")
    monkeypatch.setenv("ERA_AUTH_ISSUER", ISSUER)
    monkeypatch.setenv("ERA_PUBLIC_URL", PUBLIC_URL)
    monkeypatch.setenv("ERA_ALLOW_SHARED_CREDENTIALS", "1")
    with pytest.raises(SystemExit):
        main()


def test_configuration_checks():
    assert auth.check(hosted()) == []
    with pytest.raises(ValueError, match="both set"):
        auth.check(hosted(allow_shared_credentials=True))
    with pytest.raises(ValueError, match="ERA_PUBLIC_URL"):
        auth.check(hosted(public_url=None))
    with pytest.raises(ValueError, match="https"):
        auth.check(hosted(auth_issuer="http://idp.example"))
    with pytest.raises(ValueError, match="one scope"):
        auth.check(hosted(auth_scope="a b"))
    assert auth.check(hosted(auth_issuer="http://127.0.0.1:9000")) == []  # a local issuer, for development
    assert any("open registers only" in w for w in auth.check(Settings(transport="http", host="0.0.0.0")))


def test_stdio_is_unchanged():
    assert hosting_middleware(Settings()) == []
    s = Settings(auth_issuer=ISSUER, public_url=PUBLIC_URL)  # stdio: no token is asked for
    assert s.credential(s.register("uat", "EVR-KG"), ENVIRON).user == "reader"


# ------------------------------------------------------------ rate limits

def test_rate_limit_trips_and_refills():
    now = [0.0]
    limiter = ratelimit.RateLimiter(2, 60, clock=lambda: now[0])
    assert limiter.check("a") is None and limiter.check("a") is None
    wait = limiter.check("a")
    assert wait == pytest.approx(30)
    assert limiter.check("b") is None  # another client has its own bucket
    now[0] = 30
    assert limiter.check("a") is None and limiter.check("a") is not None


def test_rate_limiter_keeps_a_bounded_number_of_clients():
    now = [0.0]
    limiter = ratelimit.RateLimiter(1, 60, max_keys=3, clock=lambda: now[0])
    for i in range(10):
        limiter.check(f"client-{i}")
    assert len(limiter._buckets) == 3


async def test_rate_limit_answers_a_clear_error_per_client(keys):
    settings = hosted(rate_limit=2, rate_window_s=60)
    async with serve(settings, keys) as http:
        anon = Session(http)
        await anon.open()
        assert not (await anon.call("lint_sparql", query="ASK {}"))["is_error"]
        assert not (await anon.call("lint_sparql", query="ASK {}"))["is_error"]
        refused = await anon.call("lint_sparql", query="ASK {}")
        assert refused["is_error"] and refused["reason"] == "rate_limited"
        assert refused["retry_after_s"] >= 1 and "2 tool calls per 60 s" in refused["message"]
        # the same address with a verified token is another client: keyed by subject
        signed = Session(http, token=mint(keys["good"]))
        await signed.open()
        assert not (await signed.call("lint_sparql", query="ASK {}"))["is_error"]


# ------------------------------------------------------------ closed registers over HTTP

async def test_closed_register_refused_without_a_token(keys):
    endpoints = Endpoints()
    async with serve(hosted(), keys, endpoints) as http:
        s = Session(http)
        assert (await s.open()).status_code == 200  # anonymous clients are welcome
        d = await s.call("sparql", **EVR)
        assert d["gap"] == "not_reachable" and d["reason"] == "not_authorised"
        assert SCOPE in d["message"] and "/.well-known/oauth-protected-resource/mcp" in d["message"]
        open_answer = await s.call("sparql", **VKM)  # open registers stay usable
        assert open_answer["rows"] == [{"boolean": True}]
    assert endpoints.to("EVR-KG") == []  # nothing was sent to the closed register
    assert "authorization" not in endpoints.to("VKM-KG")[0].headers


async def test_closed_register_refused_with_a_token_lacking_the_scope(keys):
    endpoints = Endpoints()
    async with serve(hosted(), keys, endpoints) as http:
        s = Session(http, token=mint(keys["good"], scope="openid profile"))
        assert (await s.open()).status_code == 200
        d = await s.call("sparql", **EVR)
        assert d["reason"] == "not_authorised" and "does not carry" in d["message"]
    assert endpoints.to("EVR-KG") == []


@pytest.mark.parametrize("make, why", [
    (lambda k: mint(k["good"], exp=int(time.time()) - 120), "expired"),
    (lambda k: mint(k["other"]), "signed by another key"),
    (lambda k: mint(k["good"], aud="https://another-resource.example/mcp"), "issued for another resource"),
    (lambda k: mint(k["good"], iss="https://another-idp.example"), "another issuer"),
    (lambda k: mint(k["good"], kid="unknown"), "unknown key"),
    (lambda k: mint(k["good"], sub=None), "no subject"),
    (lambda k: mint(k["good"], typ="id+jwt"), "not an access token"),
    (lambda k: mint(k["good"], nbf=int(time.time()) + 600), "not yet valid"),
    (lambda k: "not-a-jwt", "garbage"),
])
async def test_bad_tokens_are_refused_with_401(keys, make, why):
    endpoints = Endpoints()
    token = make(keys)
    async with serve(hosted(), keys, endpoints) as http:
        r = await Session(http, token=token).open()
    assert r.status_code == 401, why
    challenge = r.headers["www-authenticate"]
    assert challenge.startswith("Bearer ") and 'error="invalid_token"' in challenge
    assert 'resource_metadata="https://era-mcp.example/.well-known/oauth-protected-resource/mcp"' in challenge
    assert token not in r.text and token not in challenge
    assert endpoints.seen == []


async def test_algorithm_confusion_is_refused(keys):
    # "none", and HMAC with the issuer's public key as the secret: both must fail
    v = auth.JWTVerifier(ISSUER, PUBLIC_URL, transport=IdP(keys["jwks"]).transport())
    claims = {"iss": ISSUER, "aud": PUBLIC_URL, "sub": "u", "exp": int(time.time()) + 300, "scope": SCOPE}
    unsigned = jwt.encode(claims, None, algorithm="none", headers={"kid": "k1"})
    with pytest.raises(auth.InvalidToken):
        await v.verify(unsigned)
    with pytest.raises(auth.InvalidToken):
        await v.verify(mint(b"any-shared-secret-of-32-bytes-at-least!", alg="HS256"))
    ec_key = ec.generate_private_key(ec.SECP256R1())
    with pytest.raises(auth.InvalidToken):  # ES256 header against the RSA key with kid k1
        await v.verify(mint(ec_key, alg="ES256"))


async def test_closed_register_allowed_with_a_valid_token(keys, caplog):
    caplog.set_level(logging.DEBUG)
    endpoints = Endpoints()
    token = mint(keys["good"])
    async with serve(hosted(), keys, endpoints) as http:
        s = Session(http, token=token)
        assert (await s.open()).status_code == 200
        d = await s.call("sparql", **EVR)
        assert "gap" not in d and d["rows"] == [{"boolean": True}] and d["provenance"]["authenticated"] is True
        await s.call("sparql", **VKM)
        listed = await s.call("registers", env="uat")
    [sent] = endpoints.to("EVR-KG")
    assert sent.headers["authorization"].startswith("Basic ")  # the register's own credential, not the token
    assert "authorization" not in endpoints.to("VKM-KG")[0].headers
    for r in endpoints.seen:  # the bearer token never leaves the server
        assert token not in str(r.headers) and token not in r.content.decode()
    assert PASSWORD not in json.dumps(d) and PASSWORD not in json.dumps(listed)
    assert token not in caplog.text and PASSWORD not in caplog.text


async def test_the_token_is_read_per_request_not_per_session(keys):
    # a session opened with a scoped token, then used with a token of the same principal but no scope
    endpoints = Endpoints()
    async with serve(hosted(), keys, endpoints) as http:
        s = Session(http, token=mint(keys["good"]))
        await s.open()
        s.headers["Authorization"] = "Bearer " + mint(keys["good"], scope="openid")
        d = await s.call("sparql", **EVR)
        assert d["reason"] == "not_authorised"
    assert endpoints.to("EVR-KG") == []


async def test_a_session_cannot_change_hands(keys):
    async with serve(hosted(), keys) as http:
        s = Session(http)
        await s.open()
        s.headers["Authorization"] = "Bearer " + mint(keys["good"])
        r = await http.post("/mcp", headers=s.headers, json={"jsonrpc": "2.0", "id": 9, "method": "tools/list"})
        assert r.status_code == 404  # the SDK binds a session to the principal that opened it


async def test_modern_single_exchange_request(keys):
    # protocol 2026-07-28: no session, one POST per request; the token is checked the same way
    endpoints = Endpoints()
    meta = {"io.modelcontextprotocol/protocolVersion": "2026-07-28",
            "io.modelcontextprotocol/clientInfo": {"name": "test", "version": "0"},
            "io.modelcontextprotocol/clientCapabilities": {}}
    headers = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json",
               "MCP-Protocol-Version": "2026-07-28", "Mcp-Method": "tools/call", "Mcp-Name": "sparql"}

    async def call(token=None):
        h = {**headers, **({"Authorization": f"Bearer {token}"} if token else {})}
        r = await http.post("/mcp", headers=h, json={"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                                     "params": {"name": "sparql", "arguments": EVR, "_meta": meta}})
        assert r.status_code == 200, r.text
        return json.loads(messages(r)[-1]["result"]["content"][0]["text"])

    async with serve(hosted(), keys, endpoints) as http:
        assert (await call())["reason"] == "not_authorised"
        assert (await call(mint(keys["good"])))["rows"] == [{"boolean": True}]
    assert len(endpoints.to("EVR-KG")) == 1


def test_require_rechecks_expiry_at_use():
    from mcp.server.auth.provider import AccessToken
    s = hosted()
    reg = s.register("uat", "EVR-KG")
    reset = auth.current.set(AccessToken(token="t", client_id="c", scopes=[SCOPE], expires_at=int(time.time()) - 1))
    try:
        with pytest.raises(auth.NotAuthorised, match="expired"):
            s.credential(reg, ENVIRON)
    finally:
        auth.current.reset(reset)
    with pytest.raises(auth.NotAuthorised):
        s.credential(reg, ENVIRON)  # no token bound at all


def test_without_an_issuer_closed_registers_stay_off_over_http():
    s = Settings(transport="streamable-http")
    assert s.credential(s.register("uat", "EVR-KG"), ENVIRON) is None


# ------------------------------------------------------------ the issuer's keys

async def test_unknown_key_refetches_the_jwks_at_most_once_a_minute(keys):
    now = [1000.0]
    idp = IdP(keys["jwks"])
    v = auth.JWTVerifier(ISSUER, PUBLIC_URL, transport=idp.transport(), clock=lambda: now[0])
    assert (await v.verify(mint(keys["good"]))).subject == "user-1"
    assert idp.calls == ["/.well-known/oauth-authorization-server", "/jwks"]
    for _ in range(5):
        with pytest.raises(auth.InvalidToken):
            await v.verify(mint(keys["good"], kid="rotated"))
    assert idp.calls.count("/jwks") == 1  # within the minute: no refetch per bad token
    now[0] += 61
    rotated = dict(keys["jwks"]["keys"][0], kid="rotated")
    idp.jwks = {"keys": [rotated]}
    assert (await v.verify(mint(keys["good"], kid="rotated"))).subject == "user-1"
    assert idp.calls.count("/jwks") == 2


async def test_issuer_down_is_503_not_anonymous(keys):
    def down(request):
        return httpx.Response(502)
    settings = hosted()
    client = Client(settings, transport=Endpoints().transport(), environ=ENVIRON)
    app = http_app(build(settings, client), settings,
                   verifier=auth.JWTVerifier.from_settings(settings, transport=httpx.MockTransport(down)))
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1:8000") as http:
            r = await Session(http, token=mint(keys["good"])).open()
    assert r.status_code == 503 and r.headers["retry-after"] == "30"


async def test_scopes_from_scope_or_scp(keys):
    v = auth.JWTVerifier(ISSUER, PUBLIC_URL, transport=IdP(keys["jwks"]).transport())
    t = await v.verify(mint(keys["good"], scope=None, scp=f"read {SCOPE}", azp="app-2", client_id=None))
    assert SCOPE in t.scopes and t.client_id == "app-2" and t.claims == {"iss": ISSUER}


# ------------------------------------------------------------ metadata, health, origin

async def test_protected_resource_metadata_and_health(keys):
    async with serve(hosted(), keys) as http:
        r = await http.get("/.well-known/oauth-protected-resource/mcp")
        assert r.status_code == 200
        m = r.json()
        assert m["resource"] == PUBLIC_URL and m["authorization_servers"] == [ISSUER]
        assert m["scopes_supported"] == [SCOPE] and m["bearer_methods_supported"] == ["header"]
        h = await http.get("/healthz")
        assert h.status_code == 200 and h.json() == {"status": "ok"}


async def test_open_bind_checks_the_origin(keys):
    settings = Settings(transport="streamable-http", host="0.0.0.0", allowed_origins=("https://app.example",))
    async with serve(settings, keys) as http:
        assert (await Session(http).open()).status_code == 200  # no Origin: not a browser
        assert (await Session(http, headers={"Origin": "https://app.example"}).open()).status_code == 200
        assert (await Session(http, headers={"Origin": "https://evil.example"}).open()).status_code == 403
        assert (await http.get("/.well-known/oauth-protected-resource/mcp")).status_code == 404  # no OAuth set
