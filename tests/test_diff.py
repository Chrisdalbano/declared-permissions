# SPDX-License-Identifier: Apache-2.0
"""Tests for ``declperm diff``."""

import contextlib
import io
import json
import os
import tempfile
import unittest

from declperm import cli
from declperm.diff import diff_entries
from declperm.model import Entry, Tool

READ = {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False}


def entry(name="srv", network="n/a", hosts=(), volumes=(), tools=None):
    return Entry(
        name=name,
        catalog="test",
        path="x",
        network=network,
        hosts=list(hosts),
        volumes=list(volumes),
        tools=list(tools or []),
        tools_known=tools is not None,
    )


def kinds(old, new):
    return [(c.kind, c.tool, c.message) for c in diff_entries([old], [new])]


class DiffTests(unittest.TestCase):
    def test_same_entry_has_no_changes(self):
        e = entry(network="allowlist", hosts=["a"], tools=[Tool("get", READ)])
        self.assertEqual(kinds(e, e), [])

    def test_network_state(self):
        closed, opened = entry(network="disabled"), entry(network="allow-all")
        self.assertEqual(kinds(closed, opened)[0][0], "wider")
        self.assertEqual(kinds(opened, closed)[0][0], "narrower")

    def test_dropping_the_declaration_is_wider(self):
        old = entry(network="allowlist", hosts=["a"])
        self.assertEqual(kinds(old, entry(network="undeclared"))[0][0], "wider")

    def test_hosts_and_volumes(self):
        old = entry(network="allowlist", hosts=["a", "b"])
        new = entry(network="allowlist", hosts=["b", "c"], volumes=["/data"])
        self.assertEqual(
            kinds(old, new),
            [
                ("wider", "", "host added: c"),
                ("narrower", "", "host removed: a"),
                ("wider", "", "volume added: /data"),
            ],
        )

    def test_hint_flip(self):
        old = entry(tools=[Tool("t", READ)])
        new = entry(tools=[Tool("t", {**READ, "readOnlyHint": False})])
        self.assertEqual(
            kinds(old, new), [("wider", "t", "readOnlyHint: true -> false")]
        )

    def test_removing_hints_falls_back_to_the_defaults(self):
        changes = kinds(entry(tools=[Tool("t", READ)]), entry(tools=[Tool("t", {})]))
        self.assertEqual([c[0] for c in changes], ["wider"] * 3)

    def test_stating_a_default_changes_nothing(self):
        old = entry(tools=[Tool("t", {})])
        new = entry(tools=[Tool("t", {"destructiveHint": True})])
        self.assertEqual(kinds(old, new), [])

    def test_new_tools(self):
        new = entry(tools=[Tool("get", READ), Tool("put", {})])
        self.assertEqual(
            [(k, t) for k, t, _ in kinds(entry(tools=[]), new)],
            [("added", "get"), ("wider", "put")],
        )

    def test_unknown_tools_are_not_compared(self):
        self.assertEqual(kinds(entry(), entry(tools=[Tool("put", {})])), [])

    def test_entries_are_paired_by_name(self):
        old = [entry("a"), entry("b")]
        new = [entry("b"), entry("c")]
        self.assertEqual(
            [(c.kind, c.entry) for c in diff_entries(old, new)],
            [("added", "c"), ("removed", "a")],
        )


class CliTests(unittest.TestCase):
    def run_diff(self, old, new, *extra):
        with tempfile.TemporaryDirectory() as folder:
            paths = []
            for name, text in (("old.json", old), ("new.json", new)):
                paths.append(os.path.join(folder, name))
                with open(paths[-1], "w", encoding="utf-8") as handle:
                    handle.write(text)
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
                return cli.main(["diff", *paths, *extra]), out.getvalue()

    def test_exit_codes(self):
        safe = json.dumps({"tools": [{"name": "t", "annotations": READ}]})
        bare = json.dumps({"tools": [{"name": "t"}]})
        self.assertEqual(self.run_diff(safe, safe)[0], 0)
        self.assertEqual(self.run_diff(safe, bare)[0], 1)
        self.assertEqual(self.run_diff(safe, bare, "--fail-on", "none")[0], 0)
        self.assertEqual(self.run_diff(bare, safe)[0], 0)
        self.assertEqual(self.run_diff(safe, "{broken")[0], 2)
