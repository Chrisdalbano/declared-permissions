# SPDX-License-Identifier: Apache-2.0
"""Compare two tool input schemas and say which inputs got wider.

This covers the parts of JSON Schema that tool servers commonly publish. A
change it cannot rank is returned as ``REVIEW``, never dropped.
"""

from __future__ import annotations

import json
from typing import Any

WIDER = "wider"
NARROWER = "narrower"
REVIEW = "review"

_MAX_DEPTH = 12
_UPPER = ("maximum", "exclusiveMaximum", "maxLength", "maxItems", "maxProperties")
_LOWER = ("minimum", "exclusiveMinimum", "minLength", "minItems", "minProperties")
_TEXT = ("pattern", "format")
_TYPES = {"string", "number", "integer", "boolean", "object", "array", "null"}
_HANDLED = {
    *_UPPER, *_LOWER, *_TEXT,
    "type", "enum", "const", "properties", "required", "items",
    "additionalProperties", "anyOf", "oneOf", "$ref",
}  # fmt: skip
# Keywords that do not limit what a caller may send.
_NOTES = {
    "title", "description", "default", "examples", "example", "$schema", "$id",
    "$comment", "$defs", "definitions", "deprecated", "readOnly", "writeOnly",
}  # fmt: skip


def _key(value: Any) -> str:
    return json.dumps(value, sort_keys=True)


def _expand(node: Any, root: Any) -> dict[str, Any]:
    """Follow local references and fold the usual "X or null" shape."""
    if not isinstance(node, dict):
        return {}
    node = dict(node)
    for _ in range(_MAX_DEPTH):
        ref = node.get("$ref")
        if not isinstance(ref, str) or not ref.startswith("#/"):
            break
        target: Any = root
        for part in ref[2:].split("/"):
            part = part.replace("~1", "/").replace("~0", "~")
            target = target.get(part) if isinstance(target, dict) else None
        if not isinstance(target, dict):
            break
        node = {**target, **{k: v for k, v in node.items() if k != "$ref"}}
    for word in ("anyOf", "oneOf"):
        branches = node.get(word)
        if not isinstance(branches, list):
            continue
        real = [b for b in branches if b != {"type": "null"}]
        if len(real) == 1 and len(branches) == 2:
            rest = {k: v for k, v in node.items() if k != word}
            inner = _expand(real[0], root)
            types = _types(inner)
            if types is not None and not (rest.keys() & inner.keys() - _NOTES):
                node = {**inner, **rest, "type": sorted(types | {"null"})}
                if "enum" in inner:
                    node["enum"] = [*inner["enum"], None]
    return node


def _types(node: dict[str, Any]) -> set[str] | None:
    """The accepted types, or None when any type is accepted."""
    raw = node.get("type")
    if isinstance(raw, str):
        raw = [raw]
    if not isinstance(raw, list):
        return None
    types = {t for t in raw if isinstance(t, str) and t in _TYPES}
    if "number" in types:
        types.add("integer")
    return types or None


def _values(node: dict[str, Any]) -> dict[str, Any] | None:
    if "const" in node:
        return {_key(node["const"]): node["const"]}
    if isinstance(node.get("enum"), list):
        return {_key(v): v for v in node["enum"]}
    return None


def _show(types: set[str] | None) -> str:
    if types is None:
        return "any"
    return "|".join(sorted(types - {"integer"} if "number" in types else types))


def _plain(node: Any, root: Any, depth: int = 0) -> Any:
    """The schema without titles, descriptions and other notes."""
    if not isinstance(node, dict) or depth > _MAX_DEPTH:
        return node
    result: dict[str, Any] = {}
    for word, value in _expand(node, root).items():
        if word in _NOTES:
            continue
        if word == "properties" and isinstance(value, dict):
            value = {k: _plain(v, root, depth + 1) for k, v in value.items()}
        elif word in ("anyOf", "oneOf", "allOf") and isinstance(value, list):
            value = [_plain(v, root, depth + 1) for v in value]
        elif word in ("items", "additionalProperties"):
            value = _plain(value, root, depth + 1)
        elif word == "required" and isinstance(value, list):
            value = sorted(value, key=str)
        result[word] = value
    return result


def _shapes(node: dict[str, Any], root: Any) -> set[str] | None:
    """The alternatives of an anyOf or oneOf, or None for a single shape."""
    for word in ("anyOf", "oneOf"):
        if isinstance(node.get(word), list) and node[word]:
            rest = {k: v for k, v in node.items() if k != word}
            return {
                _key(_plain({**rest, **b} if isinstance(b, dict) else b, root))
                for b in node[word]
            }
    return None


def _properties(node: dict[str, Any]) -> dict[str, Any]:
    found = node.get("properties")
    return found if isinstance(found, dict) else {}


def _number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def compare(old: Any, new: Any) -> list[tuple[str, str]]:
    """Return ``(kind, message)`` for every input difference found."""
    changes: list[tuple[str, str]] = []
    _walk(old, new, old, new, "", 0, changes)
    return changes


def _walk(
    old: Any, new: Any, old_root: Any, new_root: Any,
    path: str, depth: int, out: list[tuple[str, str]],
) -> None:  # fmt: skip
    a, b = _expand(old, old_root), _expand(new, new_root)
    where = path or "(all inputs)"
    if depth > _MAX_DEPTH:
        # Recursive schemas repeat; compare what is written and stop.
        if _key(old) != _key(new):
            out.append((REVIEW, f"input {where}: too deeply nested to compare"))
        return

    # An input that takes one of several shapes: compare the list of shapes.
    first, second = _shapes(a, old_root), _shapes(b, new_root)
    if first is not None or second is not None:
        first = first or {_key(_plain(a, old_root))}
        second = second or {_key(_plain(b, new_root))}
        if first < second:
            out.append((WIDER, f"input {where}: accepts another shape"))
        elif second < first:
            out.append((NARROWER, f"input {where}: accepts fewer shapes"))
        elif first != second:
            out.append((REVIEW, f"input {where}: accepted shapes changed"))
        return

    before, after = _types(a), _types(b)
    if before != after:
        wider = after is None or (before is not None and bool(after - before))
        out.append(
            (WIDER if wider else NARROWER,
             f"input {where}: type {_show(before)} -> {_show(after)}")
        )  # fmt: skip

    was, now = _values(a), _values(b)
    if was is not None and now is None:
        out.append((WIDER, f"input {where}: fixed list of values removed"))
    elif was is None and now is not None:
        out.append((NARROWER, f"input {where}: limited to a list of values"))
    elif was is not None and now is not None:
        for key in sorted(now.keys() - was.keys()):
            out.append((WIDER, f"input {where}: value added: {key}"))
        for key in sorted(was.keys() - now.keys()):
            out.append((NARROWER, f"input {where}: value removed: {key}"))

    for words, sign in ((_UPPER, 1), (_LOWER, -1)):
        for word in words:
            x, y = a.get(word), b.get(word)
            if x == y:
                continue
            if y is None:
                out.append((WIDER, f"input {where}: {word} {x} removed"))
            elif x is None:
                out.append((NARROWER, f"input {where}: {word} {y} added"))
            elif _number(x) and _number(y):
                kind = WIDER if (y - x) * sign > 0 else NARROWER
                out.append((kind, f"input {where}: {word} {x} -> {y}"))
            else:
                out.append((REVIEW, f"input {where}: {word} changed"))

    for word in _TEXT:
        x, y = a.get(word), b.get(word)
        if x == y:
            continue
        if y is None:
            out.append((WIDER, f"input {where}: {word} removed"))
        elif x is None:
            out.append((NARROWER, f"input {where}: {word} added"))
        else:
            out.append((REVIEW, f"input {where}: {word} changed"))

    left, right = _properties(a), _properties(b)
    prefix = f"{path}." if path else ""
    for name in sorted(right.keys() - left.keys()):
        out.append((WIDER, f"input added: {prefix}{name}"))
    for name in sorted(left.keys() - right.keys()):
        out.append((NARROWER, f"input removed: {prefix}{name}"))
    for name in sorted(left.keys() & right.keys()):
        _walk(left[name], right[name], old_root, new_root,
              f"{prefix}{name}", depth + 1, out)  # fmt: skip

    needed = set(a["required"]) if isinstance(a.get("required"), list) else set()
    needs = set(b["required"]) if isinstance(b.get("required"), list) else set()
    for name in sorted((needed - needs) & left.keys() & right.keys()):
        out.append((REVIEW, f"input {prefix}{name}: no longer required"))
    for name in sorted((needs - needed) & left.keys() & right.keys()):
        out.append((NARROWER, f"input {prefix}{name}: now required"))

    x, y = a.get("additionalProperties", True), b.get("additionalProperties", True)
    if x is False and y is not False:
        out.append((WIDER, f"input {where}: now accepts inputs it does not list"))
    elif y is False and x is not False:
        out.append((NARROWER, f"input {where}: only accepts the inputs it lists"))
    elif isinstance(x, dict) and isinstance(y, dict):
        _walk(x, y, old_root, new_root, f"{prefix}*", depth + 1, out)
    elif x != y and (isinstance(x, dict) or isinstance(y, dict)):
        # {} and True mean the same thing: anything goes.
        loose = [v is True or v == {} for v in (x, y)]
        if loose != [True, True]:
            kind = WIDER if loose[1] else NARROWER
            out.append((kind, f"input {where}: rule for unlisted inputs changed"))

    x, y = a.get("items"), b.get("items")
    if isinstance(x, dict) and isinstance(y, dict):
        _walk(x, y, old_root, new_root, f"{path}[]", depth + 1, out)
    elif x != y:
        if y is None:
            out.append((WIDER, f"input {where}: item rules removed"))
        elif x is None:
            out.append((NARROWER, f"input {where}: item rules added"))
        else:
            out.append((REVIEW, f"input {where}: item rules changed"))

    # Anything left that is not a plain note: say it changed, do not guess.
    rest = (a.keys() | b.keys()) - _NOTES - (_HANDLED - {"$ref"})
    for word in sorted(rest):
        if _key(a.get(word)) != _key(b.get(word)):
            out.append((REVIEW, f"input {where}: {word} changed"))


def descriptions(node: Any, path: str = "", depth: int = 0) -> dict[str, str]:
    """Every input description by path."""
    found: dict[str, str] = {}
    if not isinstance(node, dict) or depth > _MAX_DEPTH:
        return found
    if path and isinstance(node.get("description"), str):
        found[path] = node["description"]
    for name, child in _properties(node).items():
        found.update(descriptions(child, f"{path}.{name}" if path else name, depth + 1))
    if isinstance(node.get("items"), dict):
        found.update(descriptions(node["items"], f"{path}[]", depth + 1))
    return found
