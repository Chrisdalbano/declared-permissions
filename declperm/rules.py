# SPDX-License-Identifier: Apache-2.0
"""Rules over what an entry declares.

Two severities:

* ``error``: the declaration itself is unrestricted or self-contradictory. No
  judgement about the tool's real behaviour is needed to see the problem.
* ``review``: the declaration disagrees with the tool's name. Names can
  mislead, so a person has to look before calling it wrong.

Nothing here inspects what a tool actually does. These rules check the
declaration, which is the only thing a client or a catalog reader sees.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .model import NET_ALLOW_ALL, NET_UNDECLARED, Entry

ERROR = "error"
REVIEW = "review"

# Prefix-only matches keep the name rules conservative: "list_users" matches,
# "browser_select_option" and "find_dropped_events" do not.
_READ_PREFIX = re.compile(r"^(list|get|read|search|describe)[_\-]", re.IGNORECASE)
_REMOVE_PREFIX = re.compile(r"^(delete|remove|drop|destroy|purge)[_\-]", re.IGNORECASE)

RULES: dict[str, tuple[str, str]] = {
    "NET001": (ERROR, "Outbound network access is declared as unrestricted"),
    "NET002": (REVIEW, "A locally run server declares no network confinement"),
    "HINT001": (REVIEW, "Tool publishes no behaviour hints"),
    "HINT002": (ERROR, "Tool is declared both read-only and destructive"),
    "HINT003": (REVIEW, "Read-style tool name, but declared destructive and not read-only"),
    "HINT004": (REVIEW, "Remove-style tool name, but declared read-only or non-destructive"),
}


@dataclass(frozen=True)
class Finding:
    """One rule hit on one entry (and, for hint rules, one tool)."""

    rule: str
    severity: str
    entry: str
    catalog: str
    path: str
    tool: str
    message: str


def _finding(rule: str, entry: Entry, tool: str, detail: str) -> Finding:
    severity, title = RULES[rule]
    message = f"{title}: {detail}" if detail else title
    return Finding(rule, severity, entry.name, entry.catalog, entry.path, tool, message)


def check_entry(entry: Entry) -> list[Finding]:
    """Return every finding for one entry."""
    findings: list[Finding] = []

    if entry.kind == "package":
        if entry.network == NET_ALLOW_ALL:
            findings.append(_finding("NET001", entry, "", "insecure_allow_all is true"))
        elif entry.network == NET_UNDECLARED:
            findings.append(
                _finding("NET002", entry, "", "no host allowlist and network not disabled")
            )

    for tool in entry.tools:
        hints = tool.hints
        if not tool.has_hints:
            findings.append(_finding("HINT001", entry, tool.name, ""))
            continue
        read_only = hints.get("readOnlyHint")
        destructive = hints.get("destructiveHint")
        if read_only is True and destructive is True:
            findings.append(
                _finding(
                    "HINT002",
                    entry,
                    tool.name,
                    "readOnlyHint and destructiveHint are both true",
                )
            )
        elif (
            _READ_PREFIX.match(tool.name)
            and read_only is not True
            and destructive is True
        ):
            findings.append(
                _finding(
                    "HINT003",
                    entry,
                    tool.name,
                    f"readOnlyHint={_show(read_only)}, destructiveHint=true",
                )
            )
        if _REMOVE_PREFIX.match(tool.name) and (
            read_only is True or destructive is False
        ):
            findings.append(
                _finding(
                    "HINT004",
                    entry,
                    tool.name,
                    f"readOnlyHint={_show(read_only)}, "
                    f"destructiveHint={_show(destructive)}",
                )
            )
    return findings


def _show(value: bool | None) -> str:
    return "unset" if value is None else str(value).lower()


def check_entries(entries: list[Entry]) -> list[Finding]:
    """Return findings for all entries, in a stable order."""
    findings: list[Finding] = []
    for entry in entries:
        findings.extend(check_entry(entry))
    return sorted(findings, key=lambda f: (f.catalog, f.entry, f.rule, f.tool))
