"""Release files and published files: the ontology version, the release-file cache, the RINF parameter
catalogue and the verified query sets.

- The ontology version is the owl:versionInfo of an environment's graph/ontology, read at most once an hour.
- Release-bound graphs (ontology, SKOS, shapes) are cached on disk by environment and version. Register
  data is never cached.
- The catalogue and the query sets are files of this repository: read from the checkout the server runs
  from, or fetched from the published main branch when era-mcp is installed elsewhere.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import re
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

from era_mcp.config import HOSTS, Settings
from era_mcp.sparql import USER_AGENT, Client, EndpointError, notice

log = logging.getLogger("era_mcp")

GRAPH = "http://data.europa.eu/949/graph/"
RELEASE_GRAPHS = ("ontology", "skos", "shacl")

RAW = "https://raw.githubusercontent.com/gatemezing/onto-dissemination/main/"
PAGES_EXPLORER = "https://gatemezing.github.io/onto-dissemination/values.html"
CATALOGUE = "rinf-value-source/src/data/catalog.generated.js"
QUERY_SETS = {"rcc": "scripts/assets/rcc", "routebook": "scripts/assets/routebook"}

VERSION_TTL = 3600.0   # a release is loaded a few times a year
RETRY_AFTER = 60.0     # after a version that could not be read
VERSION_WAIT = 10.0    # an answer is not held back longer than this for its version
RELEASE_MAX_BYTES = 64_000_000  # graph/skos is 17.6 MB of Turtle (29 December 2026)
FILE_TTL = 6 * 3600.0  # published files: the catalogue is rebuilt nightly

_TABLE_ROW = re.compile(r"^\|\s*`([\w-]+)\.rq`\s*\|(.*?)\|(.*?)\|\s*$", re.M)


def checkout_root() -> Path | None:
    """The repository this package runs from; None when era-mcp is installed elsewhere."""
    parents = Path(__file__).resolve().parents
    if len(parents) > 3 and (parents[3] / "era-mcp" / "pyproject.toml").is_file():
        return parents[3]
    return None


def safe_name(text: str) -> str:
    """One path component from text the endpoint sent: no separator, no leading dot."""
    return re.sub(r"[^A-Za-z0-9._-]+", "_", text).strip("._")[:80] or "unknown"


def write_atomically(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=path.parent, prefix=".part-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def parse_catalogue(text: str) -> dict[str, Any]:
    """The `const NAME = <json>;` lines of catalog.generated.js (or of the page that embeds it)."""
    blocks = {}
    for name in ("META", "COUNTRIES", "DEPRECATED", "CATALOG"):
        m = re.search(rf"^const {name} = (.*);\s*$", text, re.M)
        if not m:
            raise ValueError(f"no `const {name}` line in the catalogue")
        blocks[name] = json.loads(m.group(1))
    meta = blocks["META"]
    keys = {"u": "property", "n": "name", "i": "numbers", "l": "label", "k": "kind", "d": "comment",
            "s": "statements", "v": "distinct_values", "r": "subjects", "lit": "literal_share", "loc": "hop"}
    return {"snapshot": meta.get("snapshot"), "endpoint": meta.get("endpoint"), "datasets": meta.get("datasets"),
            "countries": [{"country": c["c"], "label": c["l"], "graphs": c["g"]} for c in blocks["COUNTRIES"]],
            "graph_prefix": meta.get("graphPrefix"),
            "deprecated_still_published": blocks["DEPRECATED"],
            "parameters": [{keys.get(k, k): v for k, v in p.items()} for p in blocks["CATALOG"]]}


class ReleaseFiles:
    def __init__(self, settings: Settings, client: Client, root: Path | None = None,
                 transport: httpx.AsyncBaseTransport | None = None, use_checkout: bool = True):
        self.settings = settings
        self.client = client
        self.root = (root or checkout_root()) if use_checkout else None
        self._transport = transport
        self._versions: dict[str, tuple[float, str | None]] = {}  # env -> (expires, version)
        self._locks: dict[str, asyncio.Lock] = {}
        self._files: dict[str, tuple[float, str]] = {}            # url -> (expires, text)

    # ------------------------------------------------------------ ontology version

    def known_version(self, env: str) -> str | None:
        """The version already read, without asking the endpoint."""
        return self._versions.get(env, (0.0, None))[1]

    async def version(self, env: str) -> str | None:
        """owl:versionInfo of the environment's graph/ontology; None when it cannot be read."""
        if env not in self.settings.hosts:
            return None
        async with self._locks.setdefault(env, asyncio.Lock()):
            expires, value = self._versions.get(env, (0.0, None))
            if time.monotonic() < expires:
                return value
            query = (f"SELECT DISTINCT ?v WHERE {{ GRAPH <{GRAPH}ontology> {{ "
                     "?o a <http://www.w3.org/2002/07/owl#Ontology> ; "
                     "<http://www.w3.org/2002/07/owl#versionInfo> ?v } } ORDER BY ?v")
            try:
                a = await asyncio.wait_for(self.client.query(env, "ERA-Onto", query, max_rows=10), VERSION_WAIT)
                found = [str(r["v"]["value"] if isinstance(r["v"], dict) else r["v"]) for r in a.rows if "v" in r]
                value = " | ".join(found) or None
            except Exception as e:  # the version must never cost the answer it belongs to
                log.warning("ontology version of %s not read: %s", env, type(e).__name__)
                value = None
            self._versions[env] = (time.monotonic() + (VERSION_TTL if value else RETRY_AFTER), value)
            return value

    async def stamp(self, out: dict[str, Any], env: str | None) -> dict[str, Any]:
        """Name the ontology version in an answer's provenance (design rule 5).

        Each provenance entry gets the version of its own environment. An answer without provenance gets
        one. An answer that is a refused request or an unreachable endpoint asks nothing more: it names
        the version already read, or none.
        """
        prov = out.get("provenance")
        entries = [p for p in (prov if isinstance(prov, list) else [prov]) if isinstance(p, dict)]
        ask = not (out.get("gap") in ("bad_request", "not_reachable") and not entries)

        async def read(e: str) -> str | None:
            return await self.version(e) if ask else self.known_version(e)

        if entries:
            for p in entries:
                e = p.get("environment") or env
                p["ontology_version"] = await read(e) if e else None
        elif env:
            out["provenance"] = {"environment": env, "ontology_version": await read(env)}
        else:  # an answer about every environment (the registers)
            envs = list(self.settings.hosts)
            found = await asyncio.gather(*(read(e) for e in envs))
            out["provenance"] = {"ontology_versions": dict(zip(envs, found))}
        return out

    # ------------------------------------------------------------ release-file cache

    def cache_dir(self, env: str, version: str) -> Path:
        host = self.settings.hosts[env]
        name = env  # an overridden endpoint gets its own directory: its files are not the public ones
        if host != HOSTS.get(env):
            name += "-" + hashlib.sha256(host.encode()).hexdigest()[:8]
        return Path(self.settings.cache_dir).expanduser() / safe_name(name) / safe_name(version)

    async def graph(self, env: str, name: str) -> str:
        """A release-bound graph of ERA-Onto as Turtle, from the cache when its version and size match.

        The size is in the file name because a version does not identify a load: release candidates have
        been published under the same owl:versionInfo.
        """
        if name not in RELEASE_GRAPHS:
            raise ValueError(f"release graphs are {', '.join(RELEASE_GRAPHS)}, not {name!r}")
        self.settings.register(env, "ERA-Onto")  # refuses an unknown environment
        where = f"GRAPH <{GRAPH}{name}> {{ ?s ?p ?o }}"
        version = await self.version(env)
        path = None
        if version:
            a = await self.client.query(env, "ERA-Onto", f"SELECT (COUNT(*) AS ?n) WHERE {{ {where} }}", max_rows=1)
            size = int(a.rows[0]["n"])
            path = self.cache_dir(env, version) / f"{name}-{size}.ttl"
            try:
                return path.read_text(encoding="utf-8")
            except OSError:
                pass
        a = await self.client.query(env, "ERA-Onto", f"CONSTRUCT {{ ?s ?p ?o }} WHERE {{ {where} }}",
                                    max_rows=2_000_000, max_bytes=RELEASE_MAX_BYTES)
        if a.truncated or not (a.text or "").strip():
            raise EndpointError("error", f"graph/{name} of {env} came back {'cut' if a.truncated else 'empty'}")
        if path:
            try:
                write_atomically(path, a.text)
                for old in path.parent.glob(f"{name}-*.ttl"):
                    if old != path:
                        old.unlink(missing_ok=True)
            except OSError as e:
                log.warning("release file not cached: %s", e.strerror)
        return a.text

    async def turtle(self, env: str, name: str) -> str:
        """The graph with a first line saying where it was read and which version it is."""
        env = env.lower()
        text = await self.graph(env, name)
        head = f"# ERA-Onto graph/{name}, {env}, ontology version {await self.version(env) or 'not read'}"
        if env != "prod":
            head = f"# {notice(env)}\n{head}"
        return f"{head}\n{text}"

    # ------------------------------------------------------------ files of the repository

    async def _fetch(self, url: str) -> str:
        expires, text = self._files.get(url, (0.0, ""))
        if time.monotonic() < expires:
            return text
        try:
            async with httpx.AsyncClient(transport=self._transport, timeout=30, follow_redirects=True) as http:
                r = await http.get(url, headers={"User-Agent": USER_AGENT})
                r.raise_for_status()
        except httpx.HTTPError as e:
            if text:
                log.warning("%s not refreshed: serving the copy already fetched", url)
                return text
            raise ValueError(f"not reachable: {url} ({type(e).__name__})") from e
        self._files[url] = (time.monotonic() + FILE_TTL, r.text)
        return r.text

    async def _file(self, path: str) -> tuple[str, str]:
        """A file of the repository as (text, where it was read)."""
        if self.root and (self.root / path).is_file():
            return (self.root / path).read_text(encoding="utf-8"), f"checkout: {path}"
        return await self._fetch(RAW + path), RAW + path

    async def catalogue(self) -> dict[str, Any]:
        """The RINF parameter catalogue the nightly job builds."""
        try:
            text, source = await self._file(CATALOGUE)
            data = parse_catalogue(text)
        except ValueError:
            # The published explorer embeds the same block, should the data file move.
            text, source = await self._fetch(PAGES_EXPLORER), PAGES_EXPLORER
            data = parse_catalogue(text)
        return {"source": source, "read_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), **data}

    async def query_index(self) -> dict[str, Any]:
        """The verified query sets, with what each query does and the time measured (from their READMEs)."""
        sets = {}
        for name, folder in QUERY_SETS.items():
            readme, source = await self._file(f"{folder}/README.md")
            measured = re.search(r"[Mm]easurements against|run against", readme)
            date = re.search(r"\bon (\d{4}-\d{2}-\d{2})", readme[measured.start():]) if measured else None
            sets[name] = {
                "readme": f"era://queries/{name}/README", "source": source,
                "measured_on": date.group(1) if date else None,
                "queries": [{"name": q, "uri": f"era://queries/{name}/{q}",
                             "does": what.strip().replace("**", ""), "measured": how.strip().replace("**", "")}
                            for q, what, how in _TABLE_ROW.findall(readme)],
            }
        return {"sets": sets}

    async def query_text(self, set_name: str, name: str) -> str:
        """One query of a set, or its README (the measurements and why the query is shaped that way)."""
        if set_name not in QUERY_SETS:
            raise ValueError(f"query sets are {', '.join(QUERY_SETS)}, not {set_name!r}")
        name = name.removesuffix(".rq")
        if name in ("README", "README.md"):
            return (await self._file(f"{QUERY_SETS[set_name]}/README.md"))[0]
        known = [q["name"] for q in (await self.query_index())["sets"][set_name]["queries"]]
        if name not in known:  # only listed names reach a path or a URL
            raise ValueError(f"no query {name!r} in {set_name}: {', '.join(known)}")
        return (await self._file(f"{QUERY_SETS[set_name]}/{name}.rq"))[0]
