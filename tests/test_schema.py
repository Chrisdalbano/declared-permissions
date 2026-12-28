# SPDX-License-Identifier: Apache-2.0
"""Tests for the input comparison behind ``declperm diff``."""

import unittest

from declperm.diff import diff_entries
from declperm.loaders import _tools_from
from declperm.model import Entry
from declperm.schema import compare


def obj(required=(), **properties):
    return {"type": "object", "properties": properties, "required": list(required)}


TEXT = {"type": "string"}


class CompareTests(unittest.TestCase):
    def check(self, old, new, *expected):
        """``expected`` going forward; wider and narrower swap going back."""
        self.assertEqual([k for k, _ in compare(old, new)], list(expected))
        swap = {"wider": "narrower", "narrower": "wider", "review": "review"}
        back = [k for k, _ in compare(new, old)]
        self.assertEqual(sorted(back), sorted(swap[k] for k in expected))

    def test_same(self):
        schema = obj(["a"], a=TEXT, b={"type": "array", "items": TEXT})
        self.check(schema, schema)

    def test_new_argument(self):
        self.assertEqual(
            compare(obj(path=TEXT), obj(path=TEXT, force={"type": "boolean"})),
            [("wider", "input added: force")],
        )
        self.check(obj(), obj(a=TEXT), "wider")

    def test_types(self):
        self.check(obj(a=TEXT), obj(a={"type": ["string", "null"]}), "wider")
        self.check(obj(a={"type": "integer"}), obj(a={"type": "number"}), "wider")
        self.check(obj(a=TEXT), obj(a={}), "wider")

    def test_replaced_type_is_wider_both_ways(self):
        for x, y in (("string", "object"), ("object", "string")):
            found = compare(obj(a={"type": x}), obj(a={"type": y}))
            self.assertEqual([k for k, _ in found], ["wider"])

    def test_values(self):
        one = obj(a={"type": "string", "enum": ["x"]})
        self.check(one, obj(a={"type": "string", "enum": ["x", "y"]}), "wider")
        self.check(one, obj(a=TEXT), "wider")
        self.check(obj(a={"const": "x"}), obj(a={"enum": ["x", "y"]}), "wider")

    def test_limits(self):
        low = obj(n={"type": "integer", "maximum": 10, "minimum": 5})
        high = obj(n={"type": "integer", "maximum": 99, "minimum": 1})
        self.check(low, high, "wider", "wider")
        self.check(low, obj(n={"type": "integer"}), "wider", "wider")
        self.check(obj(a={"type": "string", "pattern": "^a"}), obj(a=TEXT), "wider")

    def test_changed_pattern_needs_review(self):
        a, b = ({"type": "string", "pattern": p} for p in ("^a", "^b"))
        self.check(obj(a=a), obj(a=b), "review")

    def test_required(self):
        found = compare(obj(["a"], a=TEXT), obj(a=TEXT))
        self.assertEqual([k for k, _ in found], ["review"])
        found = compare(obj(a=TEXT), obj(["a"], a=TEXT))
        self.assertEqual([k for k, _ in found], ["narrower"])

    def test_unlisted_inputs(self):
        self.check({**obj(), "additionalProperties": False}, obj(), "wider")
        self.check(obj(), {**obj(), "additionalProperties": True})
        self.check(obj(), {**obj(), "additionalProperties": {}})

    def test_nested(self):
        old = obj(a={"type": "array", "items": obj(x=TEXT)})
        new = obj(a={"type": "array", "items": obj(x=TEXT, y=TEXT)})
        self.assertEqual(compare(old, new), [("wider", "input added: a[].y")])

    def test_references_and_nullable(self):
        direct = obj(a=obj(x=TEXT))
        ref = {**obj(a={"$ref": "#/$defs/A"}), "$defs": {"A": obj(x=TEXT)}}
        self.check(direct, ref)
        either = {"anyOf": [TEXT, {"type": "null"}], "default": None}
        self.check(obj(a={"type": ["string", "null"]}), obj(a=either))
        self.check(obj(a=TEXT), obj(a=either), "wider")

    def test_recursive_schema_ends(self):
        node = {"$defs": {"N": obj(next={"$ref": "#/$defs/N"})}, "$ref": "#/$defs/N"}
        self.check(node, node)

    def test_one_of_several_shapes(self):
        shape = {**obj(id=TEXT), "additionalProperties": False}
        either = {"description": "note", "anyOf": [shape, TEXT]}
        self.assertEqual(
            compare(obj(a=shape), obj(a=either)),
            [("wider", "input a: accepts another shape")],
        )
        self.check(obj(a=shape), obj(a=either), "wider")
        noted = {"oneOf": [{**shape, "title": "Id"}, {**TEXT, "description": "d"}]}
        self.check(obj(a=either), obj(a=noted))

    def test_unranked_keyword_is_not_dropped(self):
        self.check(obj(a={"not": TEXT}), obj(a={"not": {}}), "review")

    def test_replaced_shape_needs_review(self):
        a = obj(a={"anyOf": [TEXT, {"type": "integer"}]})
        b = obj(a={"anyOf": [TEXT, {"type": "object"}]})
        self.check(a, b, "review")

    def test_malformed_schema_does_not_crash(self):
        for bad in (
            {"properties": []}, {"required": None}, {"type": 3}, {"enum": 1},
            {"properties": {"a": True}}, {"$ref": "#/nowhere"}, {"maximum": "x"},
        ):  # fmt: skip
            compare(bad, obj(a=TEXT))
            compare(obj(a=TEXT), bad)


class DiffInputTests(unittest.TestCase):
    def kinds(self, old, new):
        sides = [
            Entry("s", "t", "x", tools=_tools_from([t]), tools_known=True)
            for t in (old, new)
        ]
        return [(c.kind, c.message) for c in diff_entries([sides[0]], [sides[1]])]

    def test_same_name_new_argument(self):
        old = {"name": "t", "inputSchema": obj()}
        new = {"name": "t", "inputSchema": obj(cmd=TEXT)}
        self.assertEqual(self.kinds(old, new), [("wider", "input added: cmd")])

    def test_missing_schema_is_not_compared(self):
        self.assertEqual(self.kinds({"name": "t"}, {"name": "t", "inputSchema": obj()}), [])

    def test_descriptions_are_for_review(self):
        def tool(top, arg):
            schema = obj(a={"type": "string", "description": arg})
            return {"name": "t", "description": top, "inputSchema": schema}

        self.assertEqual(
            self.kinds(tool("x", "p"), tool("y", "q")),
            [("review", "input a: description changed"), ("review", "description changed")],
        )


if __name__ == "__main__":
    unittest.main()
