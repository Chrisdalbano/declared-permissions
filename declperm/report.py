# SPDX-License-Identifier: Apache-2.0
"""Output: text, JSON, SARIF 2.1.0 for findings; a summary table for stats."""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import asdict
from typing import Any

from . import __version__
from .model import (
    HINT_KEYS,
    NET_ALLOW_ALL,
    NET_ALLOWLIST,
    NET_DISABLED,
    NET_NO_HOSTS,
    NET_UNDECLARED,
    Entry,
)
from .rules import RULES, Finding


def findings_text(findings: list[Finding]) -> str:
    """One line per finding, grep-friendly."""
    lines = []
    for f in findings:
        where = f"{f.catalog}/{f.entry}" + (f" :: {f.tool}" if f.tool else "")
        lines.append(f"{f.severity:<6} {f.rule} {where} - {f.message}")
    counts = Counter(f.severity for f in findings)
    lines.append(
        f"{len(findings)} finding(s): {counts.get('error', 0)} error, "
        f"{counts.get('review', 0)} review"
    )
    return "\n".join(lines)


def findings_json(findings: list[Finding]) -> str:
    """Findings as a JSON array."""
    return json.dumps([asdict(f) for f in findings], indent=2)


def findings_sarif(findings: list[Finding]) -> str:
    """Findings as SARIF 2.1.0, for code-scanning upload in CI."""
    level = {"error": "error", "review": "warning"}
    rules = [
        {
            "id": rule_id,
            "shortDescription": {"text": title},
            "defaultConfiguration": {"level": level[severity]},
        }
        for rule_id, (severity, title) in sorted(RULES.items())
    ]
    results = []
    for f in findings:
        text = f.message + (f" (tool: {f.tool})" if f.tool else "")
        results.append(
            {
                "ruleId": f.rule,
                "level": level[f.severity],
                "message": {"text": text},
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {"uri": f.path.replace("\\", "/")}
                        }
                    }
                ],
            }
        )
    sarif = {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "declperm",
                        "version": __version__,
                        "rules": rules,
                    }
                },
                "results": results,
            }
        ],
    }
    return json.dumps(sarif, indent=2)


def stats(entries: list[Entry], findings: list[Finding]) -> dict[str, Any]:
    """Counts that describe what a set of entries declares."""
    packages = [e for e in entries if e.kind == "package"]
    with_tools = [e for e in entries if e.tools_known and e.tools]
    tools = [t for e in with_tools for t in e.tools]
    coverage = Counter()
    for entry in with_tools:
        hinted = sum(1 for t in entry.tools if t.has_hints)
        if hinted == len(entry.tools):
            coverage["all tools hinted"] += 1
        elif hinted == 0:
            coverage["no tools hinted"] += 1
        else:
            coverage["some tools hinted"] += 1
    hint_values = Counter()
    for tool in tools:
        for key in HINT_KEYS:
            if key in tool.hints:
                hint_values[f"{key}={str(tool.hints[key]).lower()}"] += 1
    network = Counter(e.network for e in packages)
    return {
        "entries": len(entries),
        "by_kind": dict(Counter(e.kind for e in entries)),
        "package_network": {
            "allow_all": network.get(NET_ALLOW_ALL, 0),
            "allowlist": network.get(NET_ALLOWLIST, 0),
            "disabled": network.get(NET_DISABLED, 0),
            "no_hosts": network.get(NET_NO_HOSTS, 0),
            "undeclared": network.get(NET_UNDECLARED, 0),
        },
        "packages_with_volumes": sum(1 for e in packages if e.volumes),
        "entries_with_tool_data": len(with_tools),
        "tools": len(tools),
        "tools_with_hints": sum(1 for t in tools if t.has_hints),
        "tools_without_hints": sum(1 for t in tools if not t.has_hints),
        "entries_by_hint_coverage": dict(coverage),
        "hint_values": dict(sorted(hint_values.items())),
        "findings_by_rule": dict(sorted(Counter(f.rule for f in findings).items())),
    }


def stats_text(data: dict[str, Any]) -> str:
    """Stats as indented text."""
    lines = []
    for key, value in data.items():
        if isinstance(value, dict):
            lines.append(f"{key}:")
            lines.extend(f"  {k}: {v}" for k, v in value.items())
        else:
            lines.append(f"{key}: {value}")
    return "\n".join(lines)
