# SPDX-License-Identifier: Apache-2.0
"""Loaders: catalog files on disk -> ``Entry`` objects.

Supported inputs:

* ToolHive catalog ``server.json`` (stacklok/toolhive-catalog). Permissions and
  the captured tool definitions live under the publisher-provided ``_meta``.
* Docker MCP catalog ``server.yaml`` (docker/mcp-registry). Confinement lives
  under ``run`` (``allowHosts``, ``disableNetwork``, ``volumes``).
* A plain ``tools/list`` result: ``{"tools": [...]}`` or a bare list of tools.
  This is the protocol-neutral path: anything that can print its tools with
  their hints as JSON can be audited.
"""

from __future__ import annotations

import json
import os
from typing import Any, Iterator

from .model import (
    HINT_KEYS,
    NET_ALLOW_ALL,
    NET_ALLOWLIST,
    NET_DISABLED,
    NET_NO_HOSTS,
    NET_NOT_APPLICABLE,
    NET_UNDECLARED,
    Entry,
    Tool,
)

_PUBLISHER_KEY = "io.modelcontextprotocol.registry/publisher-provided"


class LoadError(ValueError):
    """Raised when a file is not one of the supported inputs."""


def _tools_from(raw: Any) -> list[Tool]:
    tools: list[Tool] = []
    for item in raw or []:
        if not isinstance(item, dict) or not isinstance(item.get("name"), str):
            continue
        annotations = item.get("annotations")
        hints = {}
        if isinstance(annotations, dict):
            hints = {
                key: annotations[key]
                for key in HINT_KEYS
                if isinstance(annotations.get(key), bool)
            }
        schema = item.get("inputSchema")
        text = item.get("description")
        tools.append(
            Tool(
                name=item["name"],
                hints=hints,
                input_schema=schema if isinstance(schema, dict) else None,
                description=text if isinstance(text, str) else None,
            )
        )
    return tools


def _toolhive_entries(data: dict[str, Any], path: str) -> list[Entry]:
    name = os.path.basename(os.path.dirname(os.path.abspath(path))) or data.get(
        "name", path
    )
    repository = (data.get("repository") or {}).get("url", "") or ""
    remote = bool(data.get("remotes")) and not data.get("packages")
    publisher = (data.get("_meta") or {}).get(_PUBLISHER_KEY) or {}
    entries: list[Entry] = []
    for namespace in publisher.values():
        if not isinstance(namespace, dict):
            continue
        for meta in namespace.values():
            if not isinstance(meta, dict):
                continue
            entry = Entry(
                name=name,
                catalog="toolhive",
                path=path,
                kind="remote" if remote else "package",
                repository=repository,
            )
            network = (meta.get("permissions") or {}).get("network")
            outbound = (network or {}).get("outbound") or {}
            if remote:
                entry.network = NET_NOT_APPLICABLE
            elif outbound.get("insecure_allow_all") is True:
                entry.network = NET_ALLOW_ALL
            elif outbound.get("allow_host"):
                entry.network = NET_ALLOWLIST
                entry.hosts = [str(h) for h in outbound["allow_host"]]
            elif isinstance(network, dict):
                # A network block that lists no outbound host. The catalog's
                # guide says to add hosts only when the server needs them.
                entry.network = NET_NO_HOSTS
            else:
                entry.network = NET_UNDECLARED
            if "tool_definitions" in meta:
                entry.tools = _tools_from(meta.get("tool_definitions"))
                entry.tools_known = True
            entries.append(entry)
    if not entries:
        raise LoadError(f"{path}: no ToolHive publisher metadata found")
    return entries


def _docker_entries(data: dict[str, Any], path: str) -> list[Entry]:
    run = data.get("run") or {}
    kind = "remote" if data.get("type") == "remote" else "package"
    entry = Entry(
        name=str(data.get("name") or path),
        catalog="docker",
        path=path,
        kind=kind,
        repository=str((data.get("source") or {}).get("project") or ""),
        volumes=[str(v) for v in run.get("volumes") or []],
    )
    if kind == "remote":
        entry.network = NET_NOT_APPLICABLE
    elif run.get("disableNetwork") is True:
        entry.network = NET_DISABLED
    elif run.get("allowHosts"):
        entry.network = NET_ALLOWLIST
        entry.hosts = [str(h) for h in run["allowHosts"]]
    else:
        entry.network = NET_UNDECLARED
    return [entry]


def load_file(path: str) -> list[Entry]:
    """Load one file. Raises ``LoadError`` when the shape is not recognised."""
    lower = path.lower()
    if lower.endswith((".yaml", ".yml")):
        try:
            import yaml  # optional dependency, only for Docker catalog files
        except ImportError as exc:  # pragma: no cover - environment specific
            raise LoadError("PyYAML is needed to read YAML files") from exc
        with open(path, encoding="utf-8") as handle:
            data = yaml.safe_load(handle)
        if isinstance(data, dict) and "image" in data or (
            isinstance(data, dict) and data.get("type") in ("server", "remote", "poci")
        ):
            return _docker_entries(data, path)
        raise LoadError(f"{path}: not a Docker MCP catalog server.yaml")

    with open(path, encoding="utf-8") as handle:
        try:
            data = json.load(handle)
        except json.JSONDecodeError as exc:
            raise LoadError(f"{path}: not valid JSON ({exc.msg})") from exc

    if isinstance(data, dict) and _PUBLISHER_KEY in (data.get("_meta") or {}):
        return _toolhive_entries(data, path)
    raw_tools = data.get("tools") if isinstance(data, dict) else data
    if isinstance(data, dict) and isinstance(data.get("result"), dict):
        raw_tools = data["result"].get("tools")  # a raw JSON-RPC response
    if isinstance(raw_tools, list):
        name = os.path.splitext(os.path.basename(path))[0]
        return [
            Entry(
                name=name,
                catalog="tools-list",
                path=path,
                network=NET_NOT_APPLICABLE,
                tools=_tools_from(raw_tools),
                tools_known=True,
            )
        ]
    raise LoadError(f"{path}: not a supported catalog entry or tools list")


def iter_files(root: str) -> Iterator[str]:
    """Yield catalog files under ``root`` (or ``root`` itself if a file)."""
    if os.path.isfile(root):
        yield root
        return
    for folder, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in (".git", "node_modules"))
        for filename in sorted(files):
            if filename in ("server.json", "server.yaml", "server.yml"):
                yield os.path.join(folder, filename)


def load_path(root: str) -> tuple[list[Entry], list[str]]:
    """Load every catalog file under ``root``. Returns (entries, skipped)."""
    entries: list[Entry] = []
    skipped: list[str] = []
    for path in iter_files(root):
        try:
            entries.extend(load_file(path))
        except (LoadError, OSError, UnicodeDecodeError) as exc:
            skipped.append(str(exc))
    return entries, skipped
