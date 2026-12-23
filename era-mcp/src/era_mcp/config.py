"""Environments, registers and limits, from environment variables."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Mapping

from era_mcp import credentials

HOSTS = {
    "prod": "https://graph.data.era.europa.eu",
    "uat": "https://graph.uat.data.test-era.europa.eu",
    "tst": "https://graph.tst.data.test-era.europa.eu",
}


@dataclass(frozen=True)
class Register:
    env: str
    repository: str
    title: str
    closed: bool = False  # needs credentials

    def key(self) -> str:
        return f"{self.env}/{self.repository}"


# What each host serves, measured on 2026-12-22 from /rest/security/free-access (the repositories
# open to anonymous reads); EVR-KG answers 401 on all three hosts.
REGISTERS = [
    Register("prod", "rinf-plus", "RINF: lines, sections, operational points, tracks"),
    Register("prod", "OCR-KG", "Organisation Codes Register"),
    Register("prod", "ERA-Onto", "ERA ontology, SKOS code lists, SHACL shapes"),
    Register("prod", "era-lex", "Legal acts (ELI)"),
    Register("prod", "ERADIS-KG", "ERADIS: EC declarations and certificates", closed=True),
    Register("prod", "EVR-KG", "European Vehicle Register", closed=True),
    Register("uat", "rinf-plus", "RINF, acceptance copy"),
    Register("uat", "OCR-KG", "Organisation Codes Register, acceptance copy"),
    Register("uat", "ERA-Onto", "ERA ontology, SKOS and shapes, release candidate"),
    Register("uat", "era-lex", "Legal acts, acceptance copy"),
    Register("uat", "ERATV-KG", "ERATV: authorised vehicle types"),
    Register("uat", "ERADIS-KG", "ERADIS: EC declarations and certificates"),
    Register("uat", "VKM-KG", "Vehicle Keeper Markings"),
    Register("uat", "iss-onto", "ISS ontology"),
    Register("uat", "EVR-KG", "European Vehicle Register", closed=True),
    Register("tst", "rinf-plus", "RINF, test copy"),
    Register("tst", "OCR-KG", "Organisation Codes Register, test copy"),
    Register("tst", "ERA-Onto", "ERA ontology, test copy"),
    Register("tst", "era-lex", "Legal acts, test copy"),
    Register("tst", "ERATV-KG", "ERATV+ (test)"),
    Register("tst", "ERADIS-KG", "ERADIS, test copy"),
    Register("tst", "VKM-KG", "Vehicle Keeper Markings, test copy"),
    Register("tst", "EVR-KG", "European Vehicle Register (test)", closed=True),
]


@dataclass(frozen=True)
class Settings:
    default_env: str = "prod"
    hosts: Mapping[str, str] = field(default_factory=lambda: dict(HOSTS))
    max_rows: int = 200
    timeout_s: float = 110.0
    concurrency: int = 6
    transport: str = "stdio"
    port: int = 8000
    allow_shared_credentials: bool = False
    registers: tuple[Register, ...] = tuple(REGISTERS)

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> "Settings":
        e = os.environ if environ is None else environ
        hosts = {name: e.get(f"ERA_ENDPOINT_{name.upper()}", url).rstrip("/") for name, url in HOSTS.items()}
        return cls(
            default_env=e.get("ERA_ENV", "prod").lower(),
            hosts=hosts,
            max_rows=int(e.get("ERA_MAX_ROWS", 200)),
            timeout_s=float(e.get("ERA_TIMEOUT_S", 110)),
            concurrency=int(e.get("ERA_CONCURRENCY", 6)),
            transport=e.get("ERA_TRANSPORT", "stdio").lower(),
            port=int(e.get("ERA_PORT", 8000)),
            allow_shared_credentials=e.get("ERA_ALLOW_SHARED_CREDENTIALS", "") == "1",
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

    def endpoint(self, reg: Register) -> str:
        return f"{self.hosts[reg.env]}/repositories/{reg.repository}"

    def credential(self, reg: Register, environ: Mapping[str, str] | None = None) -> credentials.Credential | None:
        """The credential for a closed register; None for an open one, or when none is configured.

        Over Streamable HTTP every client would use the operator's credential, so it is refused there
        unless ERA_ALLOW_SHARED_CREDENTIALS=1 (put authentication in front of the server first).
        """
        if not reg.closed:
            return None
        if self.transport != "stdio" and not self.allow_shared_credentials:
            return None
        return credentials.resolve(reg.env, reg.repository, environ)
