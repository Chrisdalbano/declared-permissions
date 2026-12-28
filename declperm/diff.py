# SPDX-License-Identifier: Apache-2.0
"""Compare two snapshots and report declarations that got wider."""

from __future__ import annotations

from dataclasses import dataclass

from .model import (
    NET_ALLOW_ALL,
    NET_ALLOWLIST,
    NET_DISABLED,
    NET_NO_HOSTS,
    NET_UNDECLARED,
    Entry,
    Tool,
)
from .schema import NARROWER, REVIEW, WIDER, compare, descriptions

ADDED = "added"
REMOVED = "removed"

# An undeclared network is ranked as open: nothing in the file limits it.
_NET_RANK = {
    NET_DISABLED: 0,
    NET_NO_HOSTS: 0,
    NET_ALLOWLIST: 1,
    NET_UNDECLARED: 2,
    NET_ALLOW_ALL: 2,
}
# The MCP specification's defaults for hints a tool leaves out, and the value
# of each hint that asks a client for more caution.
_HINT_DEFAULT = {
    "readOnlyHint": False,
    "destructiveHint": True,
    "idempotentHint": False,
    "openWorldHint": True,
}
_CAUTIOUS = {
    "readOnlyHint": False,
    "destructiveHint": True,
    "openWorldHint": True,
}


@dataclass(frozen=True)
class Change:
    """One difference between the two snapshots."""

    kind: str
    entry: str
    tool: str
    message: str


def _effective(tool: Tool, key: str) -> bool:
    return tool.hints.get(key, _HINT_DEFAULT[key])


def _network_changes(old: Entry, new: Entry) -> list[Change]:
    changes = []
    if old.network in _NET_RANK and new.network in _NET_RANK:
        before, after = _NET_RANK[old.network], _NET_RANK[new.network]
        if before != after:
            changes.append(
                Change(
                    WIDER if after > before else NARROWER,
                    new.name,
                    "",
                    f"network: {old.network} -> {new.network}",
                )
            )
        elif old.network == new.network == NET_ALLOWLIST:
            for host in sorted(set(new.hosts) - set(old.hosts)):
                changes.append(Change(WIDER, new.name, "", f"host added: {host}"))
            for host in sorted(set(old.hosts) - set(new.hosts)):
                changes.append(Change(NARROWER, new.name, "", f"host removed: {host}"))
    for volume in sorted(set(new.volumes) - set(old.volumes)):
        changes.append(Change(WIDER, new.name, "", f"volume added: {volume}"))
    for volume in sorted(set(old.volumes) - set(new.volumes)):
        changes.append(Change(NARROWER, new.name, "", f"volume removed: {volume}"))
    return changes


def _tool_changes(old: Entry, new: Entry) -> list[Change]:
    if not (old.tools_known and new.tools_known):
        return []
    before = {t.name: t for t in old.tools}
    after = {t.name: t for t in new.tools}
    changes = []
    for name in sorted(after.keys() - before.keys()):
        writes = not _effective(after[name], "readOnlyHint")
        changes.append(
            Change(
                WIDER if writes else ADDED,
                new.name,
                name,
                "new tool, " + ("not declared read-only" if writes else "read-only"),
            )
        )
    for name in sorted(before.keys() - after.keys()):
        changes.append(Change(REMOVED, new.name, name, "tool removed"))
    for name in sorted(before.keys() & after.keys()):
        for key, cautious in _CAUTIOUS.items():
            was, now = _effective(before[name], key), _effective(after[name], key)
            if was != now:
                changes.append(
                    Change(
                        WIDER if now == cautious else NARROWER,
                        new.name,
                        name,
                        f"{key}: {str(was).lower()} -> {str(now).lower()}",
                    )
                )
        changes += _input_changes(new.name, before[name], after[name])
    return changes


def _input_changes(entry: str, old: Tool, new: Tool) -> list[Change]:
    changes = []
    if old.input_schema is not None and new.input_schema is not None:
        for kind, message in compare(old.input_schema, new.input_schema):
            changes.append(Change(kind, entry, new.name, message))
        before = descriptions(old.input_schema)
        after = descriptions(new.input_schema)
        for path in sorted(before.keys() & after.keys()):
            if before[path] != after[path]:
                message = f"input {path}: description changed"
                changes.append(Change(REVIEW, entry, new.name, message))
    if None not in (old.description, new.description):
        if old.description != new.description:
            changes.append(Change(REVIEW, entry, new.name, "description changed"))
    return changes


def diff_entries(old: list[Entry], new: list[Entry]) -> list[Change]:
    """Compare two snapshots. Single entries are paired even if renamed."""
    if len(old) == len(new) == 1:
        pairs = [(old[0], new[0])]
        added: list[Entry] = []
        removed: list[Entry] = []
    else:
        before = {(e.catalog, e.name): e for e in old}
        after = {(e.catalog, e.name): e for e in new}
        pairs = [(before[k], after[k]) for k in sorted(before.keys() & after.keys())]
        added = [after[k] for k in sorted(after.keys() - before.keys())]
        removed = [before[k] for k in sorted(before.keys() - after.keys())]
    changes = [Change(ADDED, e.name, "", "new entry") for e in added]
    changes += [Change(REMOVED, e.name, "", "entry removed") for e in removed]
    for a, b in pairs:
        changes += _network_changes(a, b) + _tool_changes(a, b)
    return changes


def diff_text(changes: list[Change]) -> str:
    """One line per change, then the count that decides the exit code."""
    lines = [
        f"{c.kind:<8} {c.entry}" + (f" :: {c.tool}" if c.tool else "") + f" - {c.message}"
        for c in changes
    ]
    wider = sum(1 for c in changes if c.kind == WIDER)
    review = sum(1 for c in changes if c.kind == REVIEW)
    lines.append(f"{len(changes)} change(s), {wider} wider, {review} to review")
    return "\n".join(lines)
