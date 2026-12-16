# SPDX-License-Identifier: Apache-2.0
"""Command line: ``declperm audit``, ``declperm diff`` and ``declperm stats``."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict

from . import __version__
from .diff import WIDER, diff_entries, diff_text
from .loaders import load_path
from .report import findings_json, findings_sarif, findings_text, stats, stats_text
from .rules import ERROR, check_entries


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="declperm",
        description=(
            "Check what agent tool integrations declare about their own "
            "permissions: network confinement in catalog entries and the "
            "behaviour hints published with each tool."
        ),
    )
    parser.add_argument("-V", "--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)

    audit = sub.add_parser("audit", help="list findings for a file or a folder")
    audit.add_argument("path", help="catalog entry, tools list, or a folder of them")
    audit.add_argument("--format", choices=("text", "json", "sarif"), default="text")
    audit.add_argument(
        "--fail-on",
        choices=("error", "review", "none"),
        default="error",
        help="exit 1 when a finding of this severity or worse exists "
        "[default: error]",
    )
    audit.add_argument(
        "--rule",
        action="append",
        default=[],
        metavar="ID",
        help="only report this rule (repeatable)",
    )

    diff = sub.add_parser("diff", help="report declarations that got wider")
    diff.add_argument("old", help="the snapshot to compare against")
    diff.add_argument("new", help="the current file or folder")
    diff.add_argument("--format", choices=("text", "json"), default="text")
    diff.add_argument(
        "--fail-on",
        choices=("wider", "none"),
        default="wider",
        help="exit 1 when a declaration got wider [default: wider]",
    )

    summary = sub.add_parser("stats", help="count what a set of entries declares")
    summary.add_argument("path")
    summary.add_argument("--format", choices=("text", "json"), default="text")
    return parser


def _diff(args: argparse.Namespace) -> int:
    sides = []
    for root in (args.old, args.new):
        entries, skipped = load_path(root)
        for message in skipped:
            print(f"skipped: {message}", file=sys.stderr)
        # A file that cannot be read must not look like "nothing changed".
        if skipped or not entries:
            print(f"declperm: could not read all of {root}", file=sys.stderr)
            return 2
        sides.append(entries)
    changes = diff_entries(*sides)
    if args.format == "json":
        print(json.dumps([asdict(c) for c in changes], indent=2))
    else:
        print(diff_text(changes))
    wider = any(c.kind == WIDER for c in changes)
    return 1 if wider and args.fail_on == "wider" else 0


def main(argv: list[str] | None = None) -> int:
    """Run the CLI. Returns the process exit code."""
    args = _parser().parse_args(argv)
    if args.command == "diff":
        return _diff(args)
    entries, skipped = load_path(args.path)
    for message in skipped:
        print(f"skipped: {message}", file=sys.stderr)
    if not entries:
        print(f"declperm: nothing to check under {args.path}", file=sys.stderr)
        return 2

    findings = check_entries(entries)

    if args.command == "stats":
        data = stats(entries, findings)
        print(json.dumps(data, indent=2) if args.format == "json" else stats_text(data))
        return 0

    if args.rule:
        wanted = {r.upper() for r in args.rule}
        findings = [f for f in findings if f.rule in wanted]
    if args.format == "json":
        print(findings_json(findings))
    elif args.format == "sarif":
        print(findings_sarif(findings))
    else:
        print(findings_text(findings))

    if args.fail_on == "none":
        return 0
    if args.fail_on == "review":
        return 1 if findings else 0
    return 1 if any(f.severity == ERROR for f in findings) else 0


if __name__ == "__main__":
    sys.exit(main())
