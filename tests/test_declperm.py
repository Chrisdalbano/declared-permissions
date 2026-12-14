# SPDX-License-Identifier: Apache-2.0
"""Tests for loaders, rules, reports and the CLI."""

import contextlib
import io
import json
import os
import unittest

from declperm import cli
from declperm.loaders import LoadError, load_file, load_path
from declperm.report import findings_sarif, stats
from declperm.rules import check_entries

DATA = os.path.join(os.path.dirname(__file__), "data")


def path(*parts):
    return os.path.join(DATA, *parts)


def rules_for(entries):
    return sorted((f.rule, f.tool) for f in check_entries(entries))


class LoaderTests(unittest.TestCase):
    def test_toolhive_network_states(self):
        states = {}
        for name in ("alpha", "beta", "gamma", "delta"):
            (entry,) = load_file(path("toolhive", name, "server.json"))
            states[name] = (entry.kind, entry.network)
        self.assertEqual(states["alpha"], ("package", "allow-all"))
        self.assertEqual(states["beta"], ("package", "allowlist"))
        self.assertEqual(states["gamma"], ("package", "no-hosts"))
        self.assertEqual(states["delta"], ("remote", "n/a"))

    def test_toolhive_tools_and_hints(self):
        (entry,) = load_file(path("toolhive", "alpha", "server.json"))
        self.assertTrue(entry.tools_known)
        self.assertEqual(len(entry.tools), 5)
        # "title" is an annotation but not a behaviour hint.
        self.assertEqual(
            entry.tools[4].hints, {"readOnlyHint": True, "destructiveHint": False}
        )
        (gamma,) = load_file(path("toolhive", "gamma", "server.json"))
        self.assertFalse(gamma.tools_known)

    def test_docker_network_states(self):
        one = load_file(path("docker", "one", "server.yaml"))[0]
        two = load_file(path("docker", "two", "server.yaml"))[0]
        three = load_file(path("docker", "three", "server.yaml"))[0]
        self.assertEqual((one.network, one.hosts), ("allowlist", ["api.example.com:443"]))
        self.assertEqual((two.network, len(two.volumes)), ("disabled", 1))
        self.assertEqual(three.network, "undeclared")

    def test_tools_list_shapes(self):
        (plain,) = load_file(path("tools_list.json"))
        (rpc,) = load_file(path("tools_list_rpc.json"))
        self.assertEqual([t.name for t in plain.tools], ["read_file", "write_file"])
        self.assertEqual([t.name for t in rpc.tools], ["drop_table"])

    def test_unknown_file_is_rejected(self):
        with self.assertRaises(LoadError):
            load_file(path("not_a_catalog.json"))

    def test_folder_walk_only_takes_catalog_files(self):
        entries, skipped = load_path(DATA)
        self.assertEqual(len(entries), 7)  # 4 toolhive + 3 docker
        self.assertEqual(skipped, [])


class RuleTests(unittest.TestCase):
    def test_alpha_hits_every_hint_rule_once(self):
        entries = load_file(path("toolhive", "alpha", "server.json"))
        self.assertEqual(
            rules_for(entries),
            [
                ("HINT001", "make_thing"),
                ("HINT002", "list_things"),
                ("HINT003", "list_items"),
                ("HINT004", "delete_thing"),
                ("NET001", ""),
            ],
        )

    def test_clean_entries_have_no_findings(self):
        for name in ("beta", "gamma", "delta"):
            entries = load_file(path("toolhive", name, "server.json"))
            self.assertEqual(rules_for(entries), [], name)

    def test_docker_undeclared_network_is_review(self):
        entries, _ = load_path(path("docker"))
        findings = check_entries(entries)
        self.assertEqual([(f.rule, f.entry, f.severity) for f in findings],
                         [("NET002", "three", "review")])

    def test_remove_name_marked_read_only(self):
        entries = load_file(path("tools_list_rpc.json"))
        self.assertEqual(rules_for(entries), [("HINT004", "drop_table")])

    def test_name_rules_match_prefix_only(self):
        entries = load_file(path("tools_list.json"))
        # read_file has readOnlyHint only: no contradiction, no finding.
        self.assertEqual(rules_for(entries), [("HINT001", "write_file")])


class ReportTests(unittest.TestCase):
    def test_stats_counts(self):
        entries, _ = load_path(path("toolhive"))
        data = stats(entries, check_entries(entries))
        self.assertEqual(data["entries"], 4)
        self.assertEqual(
            data["package_network"],
            {"allow_all": 1, "allowlist": 1, "disabled": 0, "no_hosts": 1,
             "undeclared": 0},
        )
        self.assertEqual((data["tools"], data["tools_without_hints"]), (6, 1))

    def test_sarif_shape(self):
        entries, _ = load_path(path("toolhive"))
        sarif = json.loads(findings_sarif(check_entries(entries)))
        run = sarif["runs"][0]
        self.assertEqual(sarif["version"], "2.1.0")
        self.assertEqual(len(run["results"]), 5)
        self.assertEqual({r["level"] for r in run["results"]}, {"error", "warning"})


class CliTests(unittest.TestCase):
    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_exit_codes(self):
        self.assertEqual(self.run_cli("audit", path("toolhive", "alpha"))[0], 1)
        self.assertEqual(self.run_cli("audit", path("toolhive", "beta"))[0], 0)
        self.assertEqual(self.run_cli("audit", path("docker"))[0], 0)
        self.assertEqual(
            self.run_cli("audit", path("docker"), "--fail-on", "review")[0], 1
        )
        self.assertEqual(
            self.run_cli("audit", path("toolhive", "alpha"), "--fail-on", "none")[0], 0
        )
        self.assertEqual(self.run_cli("audit", path("not_a_catalog.json"))[0], 2)

    def test_rule_filter_and_json(self):
        code, out, _ = self.run_cli(
            "audit", path("toolhive"), "--format", "json", "--rule", "hint002"
        )
        self.assertEqual(code, 1)
        self.assertEqual([f["tool"] for f in json.loads(out)], ["list_things"])

    def test_stats_json(self):
        code, out, _ = self.run_cli("stats", path("docker"), "--format", "json")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["package_network"]["undeclared"], 1)


if __name__ == "__main__":
    unittest.main()
