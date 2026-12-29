"""Environments, registers and limits, from environment variables."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Mapping

from era_mcp import auth, credentials

HOSTS = {
    "prod": "https://graph.data.era.europa.eu",
    "uat": "https://graph.uat.data.test-era.europa.eu",
    "tst": "https://graph.tst.data.test-era.europa.eu",
    "dev": "https://graph.dev.data.test-era.europa.eu",
}


@dataclass(frozen=True)
class Register:
    env: str
    repository: str
    title: str
    closed: bool = False  # needs credentials
    explicit_env: bool = False  # a call must name its environment: no fall-back to the default

    def key(self) -> str:
        return f"{self.env}/{self.repository}"


# What each host serves, measured from /rest/security/free-access (the repositories open to anonymous
# reads): PROD, UAT and TST on 2026-12-22, dev on 2026-12-29. EVR-KG answers 401 on every host, and so does
# dev's ERATV-KG. Dev's other repositories (drafts, samples, non-disclosed graphs) are left out.
REGISTERS = [
    Register("prod", "rinf-plus", "RINF: lines, sections, operational points, tracks"),
    Register("prod", "OCR-KG", "Organisation Codes Register"),
    Register("prod", "ERA-Onto", "ERA ontology, SKOS code lists, SHACL shapes"),
    Register("prod", "era-lex", "Legal acts (ELI)"),
    Register("prod", "ERADIS-KG", "ERADIS: EC declarations and certificates", closed=True),
    Register("prod", "EVR-KG", "European Vehicle Register", closed=True, explicit_env=True),
    Register("uat", "rinf-plus", "RINF, acceptance copy"),
    Register("uat", "OCR-KG", "Organisation Codes Register, acceptance copy"),
    Register("uat", "ERA-Onto", "ERA ontology, SKOS and shapes, release candidate"),
    Register("uat", "era-lex", "Legal acts, acceptance copy"),
    Register("uat", "ERATV-KG", "ERATV: authorised vehicle types"),
    Register("uat", "ERADIS-KG", "ERADIS: EC declarations and certificates"),
    Register("uat", "VKM-KG", "Vehicle Keeper Markings"),
    Register("uat", "iss-onto", "ISS ontology"),
    Register("uat", "EVR-KG", "European Vehicle Register", closed=True, explicit_env=True),
    Register("tst", "rinf-plus", "RINF, test data (not official)"),
    Register("tst", "OCR-KG", "Organisation Codes Register, test data (not official)"),
    Register("tst", "ERA-Onto", "ERA ontology, test data (not official)"),
    Register("tst", "era-lex", "Legal acts, test data (not official)"),
    Register("tst", "ERATV-KG", "ERATV+, test data (not official)"),
    Register("tst", "ERADIS-KG", "ERADIS, test data (not official)"),
    Register("tst", "VKM-KG", "Vehicle Keeper Markings, test data (not official)"),
    Register("tst", "EVR-KG", "European Vehicle Register, test data (not official)", closed=True, explicit_env=True),
    Register("dev", "rinf-plus", "RINF, development copy"),
    Register("dev", "OCR-KG", "Organisation Codes Register, development copy"),
    Register("dev", "ERA-Onto", "ERA ontology, development copy"),
    Register("dev", "era-lex", "Legal acts, development copy"),
    Register("dev", "ERADIS-KG", "ERADIS, development copy"),
    Register("dev", "VKM-KG", "Vehicle Keeper Markings, development copy"),
    Register("dev", "ERATV-KG", "ERATV, development copy", closed=True),
    Register("dev", "EVR-KG", "European Vehicle Register (development)", closed=True, explicit_env=True),
]


@dataclass(frozen=True)
class Settings:
    default_env: str = "prod"
    hosts: Mapping[str, str] = field(default_factory=lambda: dict(HOSTS))
    max_rows: int = 200
    max_bytes: int = 4_000_000  # read of one answer, at most; past it the answer is cut and says so
    timeout_s: float = 110.0  # httpx's timeout, per read
    deadline_s: float = 115.0  # one call in total: the wait for a slot, the query, a retry, the read
    concurrency: int = 6
    transport: str = "stdio"
    port: int = 8000
    allow_shared_credentials: bool = False
    cache_dir: str = "~/.cache/era-mcp"
    registers: tuple[Register, ...] = tuple(REGISTERS)
    # hosting (phase 3): bind address, OAuth in front of the closed registers, rate limits; see auth.py
    host: str = "127.0.0.1"
    public_url: str | None = None
    auth_issuer: str | None = None
    auth_audience: str | None = None
    auth_jwks_url: str | None = None
    auth_scope: str = "era-mcp:closed-registers"
    rate_limit: int = 60
    rate_window_s: float = 60.0
    allowed_origins: tuple[str, ...] = ()

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> "Settings":
        e = os.environ if environ is None else environ
        hosts = {name: e.get(f"ERA_ENDPOINT_{name.upper()}", url).rstrip("/") for name, url in HOSTS.items()}
        return cls(
            default_env=e.get("ERA_ENV", "prod").lower(),
            hosts=hosts,
            max_rows=int(e.get("ERA_MAX_ROWS", 200)),
            max_bytes=int(e.get("ERA_MAX_BYTES", 4_000_000)),
            timeout_s=float(e.get("ERA_TIMEOUT_S", 110)),
            deadline_s=float(e.get("ERA_DEADLINE_S", 115)),
            concurrency=int(e.get("ERA_CONCURRENCY", 6)),
            transport=e.get("ERA_TRANSPORT", "stdio").lower(),
            port=int(e.get("ERA_PORT", 8000)),
            allow_shared_credentials=e.get("ERA_ALLOW_SHARED_CREDENTIALS", "") == "1",
            cache_dir=e.get("ERA_CACHE_DIR") or "~/.cache/era-mcp",
            host=e.get("ERA_HOST") or "127.0.0.1",
            public_url=e.get("ERA_PUBLIC_URL") or None,
            auth_issuer=e.get("ERA_AUTH_ISSUER") or None,
            auth_audience=e.get("ERA_AUTH_AUDIENCE") or None,
            auth_jwks_url=e.get("ERA_AUTH_JWKS_URL") or None,
            auth_scope=e.get("ERA_AUTH_SCOPE", "era-mcp:closed-registers").strip(),
            rate_limit=int(e.get("ERA_RATE_LIMIT", 60)),
            rate_window_s=float(e.get("ERA_RATE_WINDOW_S", 60)),
            allowed_origins=tuple(o.strip() for o in e.get("ERA_ALLOWED_ORIGINS", "").split(",") if o.strip()),
        )

    def register(self, env: str, repository: str) -> Register:
        env = env.lower()
        if env not in self.hosts:
            raise ValueError(f"unknown environment {env!r}: use one of {', '.join(self.hosts)}")
        for r in self.registers:
            if r.env == env and r.repository.lower() == repository.lower():
                return r
        known = ", ".join(r.repository for r in self.registers if r.env == env)
        raise ValueError(f"no repository {repository!r} on {env}: {known}")

    def needs_env(self, repository: str) -> bool:
        """True for a register a call must name the environment of (EVR-KG: decision of 29 December 2026)."""
        return any(r.explicit_env and r.repository.lower() == repository.strip().lower() for r in self.registers)

    def endpoint(self, reg: Register) -> str:
        return f"{self.hosts[reg.env]}/repositories/{reg.repository}"

    def credential(self, reg: Register, environ: Mapping[str, str] | None = None) -> credentials.Credential | None:
        """The credential for a closed register; None for an open one, or when none is configured.

        Over stdio the person who starts the server is its only client. Over Streamable HTTP a closed
        register's credential is used only for a request whose bearer token is valid and carries
        ERA_AUTH_SCOPE (auth.require raises NotAuthorised otherwise, before anything is sent). With no
        ERA_AUTH_ISSUER, closed registers are off over HTTP, unless ERA_ALLOW_SHARED_CREDENTIALS=1 says
        that something in front of the server authenticates every client. With an issuer set, the
        token is checked whatever ERA_ALLOW_SHARED_CREDENTIALS says (and the server refuses to start
        with both).
        """
        if not reg.closed:
            return None
        if self.transport == "stdio":
            return credentials.resolve(reg.env, reg.repository, environ)
        if auth.enabled(self):
            auth.require(reg, self)
            cred = credentials.resolve(reg.env, reg.repository, environ)
            if cred is None:
                raise credentials.CredentialError(
                    f"{reg.key()}: the token is accepted, but no credential for this register is configured "
                    "where the server runs")
            return cred
        if self.allow_shared_credentials:
            return credentials.resolve(reg.env, reg.repository, environ)
        return None
