"""OAuth 2.1 resource server for the closed registers, over Streamable HTTP only.

How a request reaches a closed register (EVR-KG, PROD ERADIS-KG):

1. :class:`OptionalBearer` (a Starlette authentication backend, in front of ``/mcp``) reads the
   ``Authorization: Bearer`` header. No token: the request goes on anonymously, and the open registers
   answer it. A token: :class:`JWTVerifier` checks it, and a token that fails is answered with HTTP 401
   (``invalid_token``, RFC 6750 section 3.1), never downgraded to anonymous.
2. :func:`bind_principal` (server middleware) puts the verified token of *this* HTTP request in a context
   variable for the duration of the MCP message. It is read off the request each time, never off the
   session, so a token's scopes and expiry are those of the request that carries it.
3. ``Settings.credential`` calls :func:`require` when it is about to pick a closed register's
   credential: no token, an expired one, or one without ``ERA_AUTH_SCOPE`` raises :class:`NotAuthorised`,
   and nothing is sent to the register.

Tokens are JWT access tokens (RFC 9068), verified against the issuer's JWKS: signature (asymmetric
algorithms only), ``iss``, ``aud``, ``exp``, ``nbf``, ``sub``. JWT rather than RFC 7662 introspection,
because it needs no call to the identity provider per request and no client secret for this server,
and because common providers (Entra ID, Keycloak) issue JWT access tokens for an API. The cost is
that a revoked token stays valid until it expires, so keep access tokens short-lived. An
introspection verifier would implement the SDK's ``TokenVerifier`` protocol (``verify_token``) like
:class:`JWTVerifier`, and plug in at :func:`era_mcp.server.http_app`; it is not built.

The token is never logged, returned or forwarded: only the reason it was refused is logged, and
only the issuer, subject, client and scopes are kept from its claims.
"""
from __future__ import annotations

import asyncio
import contextvars
import logging
import time
from typing import TYPE_CHECKING, Any
from urllib.parse import urlsplit

import httpx
import jwt
from mcp.server.auth.middleware.bearer_auth import AuthenticatedUser
from mcp.server.auth.provider import AccessToken
from mcp.server.auth.routes import build_resource_metadata_url, create_protected_resource_routes
from pydantic import AnyHttpUrl
from starlette.authentication import AuthCredentials, AuthenticationBackend, AuthenticationError
from starlette.requests import HTTPConnection
from starlette.responses import JSONResponse, Response

from era_mcp.credentials import CredentialError

if TYPE_CHECKING:
    from era_mcp.config import Register, Settings

log = logging.getLogger("era_mcp.auth")

# Asymmetric algorithms only: an HMAC key would have to be shared with the issuer, and "none" signs nothing.
ALGORITHMS = {"RS256": "RSA", "RS384": "RSA", "RS512": "RSA", "PS256": "RSA", "PS384": "RSA", "PS512": "RSA",
              "ES256": "EC", "ES384": "EC", "ES512": "EC", "EdDSA": "OKP"}
ACCESS_TOKEN_TYPES = {"at+jwt", "application/at+jwt", "jwt"}  # RFC 9068 section 2.1; Entra ID sends "JWT"
MAX_TOKEN_BYTES = 16_384
MAX_DOCUMENT_BYTES = 1_000_000  # JWKS and issuer metadata
USER_AGENT = "era-mcp/0.1 (OAuth resource server)"
LOOPBACK = {"127.0.0.1", "localhost", "::1"}

# The verified token of the MCP message being handled; None for an anonymous request. Set by bind_principal.
current: contextvars.ContextVar[AccessToken | None] = contextvars.ContextVar("era_mcp_access_token", default=None)


class NotAuthorised(CredentialError):
    """A closed register was asked for without a valid token that carries the scope."""


class InvalidToken(Exception):
    """The bearer token was refused. ``reason`` is for the log; clients get a generic description."""

    def __init__(self, reason: str, expired: bool = False):
        super().__init__(reason)
        self.reason = reason
        self.expired = expired


class VerifierUnavailable(Exception):
    """The issuer's keys could not be fetched, so no token can be checked now."""


# ------------------------------------------------------------ settings

def enabled(settings: Settings) -> bool:
    return bool(settings.auth_issuer)


def audience(settings: Settings) -> str:
    return settings.auth_audience or settings.public_url or ""


def metadata_url(settings: Settings) -> str | None:
    return str(build_resource_metadata_url(AnyHttpUrl(settings.public_url))) if settings.public_url else None


def _https_or_loopback(url: str, what: str) -> None:
    parts = urlsplit(url)
    if parts.scheme == "https" or (parts.scheme == "http" and parts.hostname in LOOPBACK):
        if not parts.hostname:
            raise ValueError(f"{what} has no host: {url!r}")
        return
    raise ValueError(f"{what} must be an https:// URL (http:// only on loopback): {url!r}")


def check(settings: Settings) -> list[str]:
    """Refuse a hosting configuration that would expose a closed register; return warnings to log."""
    warnings: list[str] = []
    if enabled(settings):
        if settings.allow_shared_credentials:
            raise ValueError("ERA_ALLOW_SHARED_CREDENTIALS=1 and ERA_AUTH_ISSUER are both set: the first would "
                             "let any client use the closed registers without a token. Set one or the other")
        if not settings.public_url:
            raise ValueError("ERA_AUTH_ISSUER needs ERA_PUBLIC_URL, the URL clients reach /mcp at "
                             "(the token audience and the protected-resource metadata are derived from it)")
        if not settings.auth_scope or any(c.isspace() for c in settings.auth_scope):
            raise ValueError("ERA_AUTH_SCOPE must be one scope, with no spaces")
        _https_or_loopback(settings.auth_issuer, "ERA_AUTH_ISSUER")
        _https_or_loopback(settings.public_url, "ERA_PUBLIC_URL")
        if settings.auth_jwks_url:
            _https_or_loopback(settings.auth_jwks_url, "ERA_AUTH_JWKS_URL")
    elif settings.allow_shared_credentials:
        warnings.append("ERA_ALLOW_SHARED_CREDENTIALS=1: every HTTP client uses the closed registers with the "
                        "operator's credentials; only safe when something in front of the server authenticates "
                        "every client")
    if settings.host not in LOOPBACK and not enabled(settings) and not settings.allow_shared_credentials:
        warnings.append(f"listening on {settings.host}: open registers only (closed registers need ERA_AUTH_ISSUER)")
    return warnings


# ------------------------------------------------------------ the decision, at the credential

def require(reg: Register, settings: Settings) -> None:
    """Raise NotAuthorised unless the current request's token is unexpired and carries the scope."""
    token = current.get()
    if token is None:
        where = metadata_url(settings)
        raise NotAuthorised(
            f"{reg.key()} is a closed register: call this server with a bearer token from "
            f"{settings.auth_issuer} that carries the scope {settings.auth_scope!r}"
            + (f" (see {where})" if where else ""))
    if token.expires_at is not None and token.expires_at <= time.time():
        raise NotAuthorised(f"{reg.key()}: the bearer token has expired; get a new one and call again")
    if settings.auth_scope not in token.scopes:
        raise NotAuthorised(f"{reg.key()} needs the scope {settings.auth_scope!r}, which this bearer token does "
                            "not carry")


def principal(request: Any) -> AccessToken | None:
    """The verified token of an HTTP request, or None (anonymous, or not HTTP)."""
    scope = getattr(request, "scope", None)
    user = scope.get("user") if isinstance(scope, dict) else None
    return user.access_token if isinstance(user, AuthenticatedUser) else None


async def bind_principal(ctx: Any, call_next: Any) -> Any:
    """Server middleware: the token of this message's HTTP request, for require(), while it is handled."""
    reset = current.set(principal(ctx.request))
    try:
        return await call_next(ctx)
    finally:
        current.reset(reset)


# ------------------------------------------------------------ JWT verification

def _scopes(claims: dict[str, Any]) -> list[str]:
    out: list[str] = []
    for name in ("scope", "scp"):  # RFC 9068 / RFC 8693 "scope"; Entra ID "scp"
        v = claims.get(name)
        if isinstance(v, str):
            out += v.split()
        elif isinstance(v, list):
            out += [s for s in v if isinstance(s, str)]
    return sorted(set(out))


class JWTVerifier:
    """Verifies JWT access tokens against an issuer's JWKS. Implements the SDK's TokenVerifier protocol."""

    def __init__(self, issuer: str, audience: str, jwks_url: str | None = None, *,
                 transport: httpx.AsyncBaseTransport | None = None, leeway_s: float = 30,
                 jwks_ttl_s: float = 3600, min_refresh_s: float = 60, clock=time.time):
        if not issuer or not audience:
            raise ValueError("a JWT verifier needs an issuer and an audience")
        self.issuer = issuer
        self.audience = audience
        self.jwks_url = jwks_url
        self._transport = transport
        self.leeway_s = leeway_s
        self.jwks_ttl_s = jwks_ttl_s
        self.min_refresh_s = min_refresh_s
        self._clock = clock
        self._keys: dict[str | None, dict[str, Any]] = {}
        self._fetched_at: float | None = None
        self._failed_at: float | None = None
        self._lock = asyncio.Lock()

    @classmethod
    def from_settings(cls, settings: Settings, **kwargs: Any) -> JWTVerifier:
        return cls(settings.auth_issuer or "", audience(settings), settings.auth_jwks_url, **kwargs)

    async def verify_token(self, token: str) -> AccessToken | None:
        """The SDK's TokenVerifier protocol: None for any refused token."""
        try:
            return await self.verify(token)
        except (InvalidToken, VerifierUnavailable):
            return None

    async def verify(self, token: str) -> AccessToken:
        if len(token) > MAX_TOKEN_BYTES:
            raise InvalidToken("too long")
        try:
            header = jwt.get_unverified_header(token)
        except jwt.InvalidTokenError:
            raise InvalidToken("not a JWT") from None
        alg = header.get("alg")
        if alg not in ALGORITHMS:
            raise InvalidToken(f"algorithm {str(alg)[:20]!r} not accepted")
        typ = header.get("typ")
        if typ is not None and str(typ).lower() not in ACCESS_TOKEN_TYPES:
            raise InvalidToken("not an access token (typ)")
        key = await self._key(header.get("kid"), alg)
        try:
            claims = jwt.decode(token, key=key, algorithms=[alg], audience=self.audience, issuer=self.issuer,
                                leeway=self.leeway_s, options={"require": ["exp", "iss", "aud", "sub"]})
        except jwt.ExpiredSignatureError:
            raise InvalidToken("expired", expired=True) from None
        except jwt.InvalidTokenError as e:
            raise InvalidToken(type(e).__name__) from None
        subject = str(claims["sub"])
        client_id = claims.get("client_id") or claims.get("azp") or claims.get("appid") or subject
        return AccessToken(token=token, client_id=str(client_id), scopes=_scopes(claims),
                           expires_at=int(claims["exp"]), resource=self.audience, subject=subject,
                           claims={"iss": claims["iss"]})

    async def _key(self, kid: str | None, alg: str) -> jwt.PyJWK:
        jwk = await self._find(kid)
        if jwk is None:
            raise InvalidToken("unknown signing key")
        if jwk.get("use") not in (None, "sig"):
            raise InvalidToken("key not for signatures")
        if jwk.get("alg") not in (None, alg) or jwk.get("kty") != ALGORITHMS[alg]:
            raise InvalidToken("key does not match the algorithm")
        try:
            return jwt.PyJWK(jwk, algorithm=alg)
        except jwt.PyJWKError:
            raise InvalidToken("unusable key") from None

    async def _find(self, kid: str | None) -> dict[str, Any] | None:
        now = self._clock()
        if self._fetched_at is None or now - self._fetched_at > self.jwks_ttl_s:
            await self._refresh(force=False)
        found = self._pick(kid)
        if found is None and self._fetched_at is not None and self._clock() - self._fetched_at >= self.min_refresh_s:
            await self._refresh(force=True)  # the issuer may have rotated its keys; at most once a minute
            found = self._pick(kid)
        return found

    def _pick(self, kid: str | None) -> dict[str, Any] | None:
        if kid is not None:
            return self._keys.get(kid)
        return next(iter(self._keys.values())) if len(self._keys) == 1 else None

    async def _refresh(self, force: bool) -> None:
        async with self._lock:
            now = self._clock()
            fresh = self._fetched_at is not None and now - self._fetched_at < (
                self.min_refresh_s if force else self.jwks_ttl_s)
            if fresh:
                return
            if self._failed_at is not None and now - self._failed_at < self.min_refresh_s:
                if self._keys:
                    return
                raise VerifierUnavailable("the issuer's keys could not be fetched")  # no fetch per request
            try:
                url = self.jwks_url or await self._discover()
                doc = await self._get_json(url)
                keys = {k.get("kid"): k for k in doc.get("keys", []) if isinstance(k, dict) and k.get("kty")}
            except (httpx.HTTPError, ValueError, VerifierUnavailable) as e:
                self._failed_at = now
                if self._keys:  # keep the keys we have; try again after min_refresh_s
                    log.warning("the issuer's keys could not be refreshed (%s); keeping the cached ones",
                                type(e).__name__)
                    return
                log.warning("the issuer's keys could not be fetched: %s", type(e).__name__)
                raise VerifierUnavailable("the issuer's keys could not be fetched") from None
            self.jwks_url = url
            self._keys = keys
            self._fetched_at = now
            self._failed_at = None

    async def _discover(self) -> str:
        """jwks_uri from the issuer's metadata (RFC 8414, then OpenID Connect Discovery)."""
        p = urlsplit(self.issuer)
        path = p.path.rstrip("/")
        for url in (f"{p.scheme}://{p.netloc}/.well-known/oauth-authorization-server{path}",
                    f"{self.issuer.rstrip('/')}/.well-known/openid-configuration"):
            try:
                doc = await self._get_json(url)
            except (httpx.HTTPError, ValueError, VerifierUnavailable):
                continue
            if doc.get("issuer") != self.issuer:  # RFC 8414 section 3.3
                log.warning("issuer metadata at %s names another issuer; ignored", url)
                continue
            jwks = doc.get("jwks_uri")
            if isinstance(jwks, str):
                _https_or_loopback(jwks, "the issuer's jwks_uri")
                return jwks
        raise VerifierUnavailable("no jwks_uri in the issuer's metadata")

    async def _get_json(self, url: str) -> dict[str, Any]:
        async with httpx.AsyncClient(transport=self._transport, timeout=10, follow_redirects=False) as http:
            r = await http.get(url, headers={"Accept": "application/json", "User-Agent": USER_AGENT})
        if r.status_code != 200 or len(r.content) > MAX_DOCUMENT_BYTES:
            raise VerifierUnavailable(f"{url} answered {r.status_code}")
        doc = r.json()
        if not isinstance(doc, dict):
            raise ValueError("not a JSON object")
        return doc


# ------------------------------------------------------------ HTTP: optional bearer authentication

class _Refused(AuthenticationError):
    def __init__(self, status: int, error: str, description: str):
        super().__init__(description)
        self.status, self.error, self.description = status, error, description


class OptionalBearer(AuthenticationBackend):
    """No token: anonymous. A token: verified, or the request is refused (never downgraded)."""

    def __init__(self, verifier: JWTVerifier):
        self.verifier = verifier

    async def authenticate(self, conn: HTTPConnection):
        header = conn.headers.get("authorization")
        if not header:
            return None
        scheme, _, token = header.partition(" ")
        if scheme.lower() != "bearer":
            return None  # another scheme is not ours to judge; the request is anonymous
        token = token.strip()
        try:
            access = await self.verifier.verify(token)
        except InvalidToken as e:
            log.info("bearer token refused: %s", e.reason)
            raise _Refused(401, "invalid_token",
                           "The access token has expired" if e.expired else "The access token is not valid") from None
        except VerifierUnavailable:
            raise _Refused(503, "temporarily_unavailable", "Access tokens cannot be checked now") from None
        return AuthCredentials(access.scopes), AuthenticatedUser(access)


def challenge(settings: Settings):
    """The AuthenticationMiddleware on_error: 401 with a Bearer challenge (RFC 6750, RFC 9728), or 503."""
    where = metadata_url(settings)

    def on_error(conn: HTTPConnection, exc: AuthenticationError) -> Response:
        if not isinstance(exc, _Refused):
            exc = _Refused(401, "invalid_token", "The access token is not valid")
        if exc.status == 503:
            return JSONResponse({"error": exc.error, "error_description": exc.description}, status_code=503,
                                headers={"Retry-After": "30"})
        parts = [f'error="{exc.error}"', f'error_description="{exc.description}"']
        if where:
            parts.append(f'resource_metadata="{where}"')
        return JSONResponse({"error": exc.error, "error_description": exc.description}, status_code=exc.status,
                            headers={"WWW-Authenticate": "Bearer " + ", ".join(parts)})

    return on_error


def metadata_routes(settings: Settings):
    """RFC 9728 protected-resource metadata, at /.well-known/oauth-protected-resource{path of ERA_PUBLIC_URL}."""
    # Strings, not AnyHttpUrl: the metadata model keeps "https://idp.example" as written, and an issuer
    # is compared character by character (RFC 8414 section 3.3), so a slash added here would break it.
    return create_protected_resource_routes(
        resource_url=settings.public_url,  # type: ignore[arg-type]
        authorization_servers=[settings.auth_issuer],  # type: ignore[list-item]
        scopes_supported=[settings.auth_scope],
        resource_name="ERA knowledge graph (era-mcp); the scope is needed only for closed registers",
    )
