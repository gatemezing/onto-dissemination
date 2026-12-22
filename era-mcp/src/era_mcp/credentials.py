"""Credentials for the closed registers (EVR-KG on every host, ERADIS-KG on PROD).

Where a credential comes from, in this order:

1. ``ERA_<ENV>_<REPO>_USER`` and ``ERA_<ENV>_<REPO>_PASSWORD`` (or ``…_PASSWORD_FILE``), for one
   repository, e.g. ``ERA_UAT_EVR_KG_USER``;
2. ``ERA_<ENV>_USER`` and ``ERA_<ENV>_PASSWORD`` (or ``…_PASSWORD_FILE``), for every closed
   repository of one environment, e.g. ``ERA_UAT_USER``;
3. with a user from 1 or 2 but no password, the OS keychain, if the optional ``keyring`` package is
   installed: service ``era-mcp``, account ``<env>:<user>``.

``…_PASSWORD_FILE`` names a file holding only the password, as container secrets are mounted.

The password is held in a :class:`Secret`, which never prints. It is sent only to the closed
repository it belongs to, only over HTTPS, and is never logged, returned or written to disk.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping

KEYRING_SERVICE = "era-mcp"


class Secret:
    """A string that does not show itself."""

    __slots__ = ("_value",)

    def __init__(self, value: str):
        self._value = value

    def reveal(self) -> str:
        return self._value

    def __repr__(self) -> str:
        return "Secret('***')"

    __str__ = __repr__

    def __bool__(self) -> bool:
        return bool(self._value)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Secret) and other._value == self._value

    def __hash__(self) -> int:
        return hash(self._value)


@dataclass(frozen=True)
class Credential:
    user: str
    password: Secret = field(repr=False)
    source: str  # where it came from, for diagnostics: never the value

    def describe(self) -> dict:
        return {"user": self.user, "source": self.source}


def _key(text: str) -> str:
    return re.sub(r"[^A-Z0-9]+", "_", text.upper()).strip("_")


def _password(prefix: str, env: Mapping[str, str]) -> tuple[Secret | None, str | None]:
    if env.get(f"{prefix}_PASSWORD"):
        return Secret(env[f"{prefix}_PASSWORD"]), f"{prefix}_PASSWORD"
    path = env.get(f"{prefix}_PASSWORD_FILE")
    if path:
        p = Path(path).expanduser()
        try:
            value = p.read_text(encoding="utf-8").strip()
        except OSError as e:
            raise CredentialError(f"{prefix}_PASSWORD_FILE cannot be read: {e.strerror}") from None
        if value:
            return Secret(value), f"{prefix}_PASSWORD_FILE"
    return None, None


def _keychain(env_name: str, user: str) -> Secret | None:
    try:
        import keyring  # optional extra: era-mcp[keychain]
    except ImportError:
        return None
    try:
        value = keyring.get_password(KEYRING_SERVICE, f"{env_name}:{user}")
    except Exception:  # a locked or missing keychain is not an error here
        return None
    return Secret(value) if value else None


class CredentialError(RuntimeError):
    pass


def resolve(env_name: str, repository: str, environ: Mapping[str, str] | None = None) -> Credential | None:
    """The credential for one closed repository, or None when none is configured."""
    environ = os.environ if environ is None else environ
    for prefix in (f"ERA_{_key(env_name)}_{_key(repository)}", f"ERA_{_key(env_name)}"):
        user = environ.get(f"{prefix}_USER")
        if not user:
            continue
        password, source = _password(prefix, environ)
        if password is None:
            password = _keychain(env_name, user)
            source = f"keychain {KEYRING_SERVICE}/{env_name}:{user}" if password else None
        if password is None:
            raise CredentialError(
                f"{prefix}_USER is set but no password was found: set {prefix}_PASSWORD, "
                f"{prefix}_PASSWORD_FILE, or store it in the keychain (service {KEYRING_SERVICE}, "
                f"account {env_name}:{user})")
        return Credential(user=user, password=password, source=f"{prefix}_USER + {source}")
    return None


def redact(text: str, *secrets: Secret | None) -> str:
    """Remove any secret value from a text before it leaves the server."""
    for s in secrets:
        if s:
            text = text.replace(s.reveal(), "***")
    return text
