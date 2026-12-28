# SPDX-License-Identifier: Apache-2.0
"""Neutral data model for what an agent integration declares about itself.

The model is deliberately independent of any one catalog or protocol. A
loader turns a catalog entry (or a plain list of tools) into an ``Entry``;
the rules only ever look at ``Entry`` and ``Tool``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

# Network declaration states.
NET_ALLOW_ALL = "allow-all"  # the entry explicitly opens all outbound traffic
NET_ALLOWLIST = "allowlist"  # the entry lists the hosts it may reach
NET_DISABLED = "disabled"  # the entry explicitly turns the network off
NET_NO_HOSTS = "no-hosts"  # a network block is present and lists no host
NET_UNDECLARED = "undeclared"  # the entry says nothing about the network
NET_NOT_APPLICABLE = "n/a"  # hosted elsewhere; the catalog cannot confine it

HINT_KEYS = ("readOnlyHint", "destructiveHint", "idempotentHint", "openWorldHint")


@dataclass
class Tool:
    """One callable tool, its behaviour hints and what it accepts."""

    name: str
    hints: dict[str, bool] = field(default_factory=dict)
    input_schema: dict[str, Any] | None = None  # None when not published
    description: str | None = None

    @property
    def has_hints(self) -> bool:
        """True when at least one behaviour hint is published."""
        return bool(self.hints)


@dataclass
class Entry:
    """One integration as a catalog describes it."""

    name: str
    catalog: str  # "toolhive", "docker" or "tools-list"
    path: str
    kind: str = "package"  # "package" (runs locally) or "remote"
    repository: str = ""
    network: str = NET_UNDECLARED
    hosts: list[str] = field(default_factory=list)
    volumes: list[str] = field(default_factory=list)
    tools: list[Tool] = field(default_factory=list)
    tools_known: bool = False  # False when the catalog carries no tool data
