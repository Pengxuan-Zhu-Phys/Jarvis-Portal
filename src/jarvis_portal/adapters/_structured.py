"""Structured values, lossless template edits and common output selection."""

from __future__ import annotations

import json
import re
from typing import Any

import yaml

from jarvis_portal.adapters._template import _MARKER, Bindings, atomic_write, native, splice


def select(payload: Any, variables: list, *, strict: bool = True) -> dict:
    result = {}
    for variable in variables:
        name = variable["name"]
        entry = variable.get("entry", name)
        parts = (
            entry
            if isinstance(entry, list)
            else (entry.split(".") if "entry" in variable else [name])
        )
        if not strict and isinstance(entry, str):
            parts = [part for part in parts if part]
        if not parts or (not isinstance(entry, list) and "" in parts):
            raise ValueError(f"Empty selector in {entry!r}")
        if strict and name in result:
            raise ValueError(f"Duplicate output name: {name}")
        current = payload
        for key in parts:
            if isinstance(current, dict) and isinstance(key, str) and key in current:
                current = current[key]
            elif isinstance(current, list) and type(key) is int and 0 <= key < len(current):
                current = current[key]
            elif strict:
                raise ValueError(f"Missing field for {name!r} at {entry!r}")
            else:
                break
        else:
            result[name] = current
    return result


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if not isinstance(key, str) or key in result:
            raise ValueError(f"Duplicate or non-string mapping key: {key!r}")
        result[key] = value
    return result


def strict_json(text: str):
    return native(json.loads(text, object_pairs_hook=_unique))


def _check_scalar(value, bindings):
    if isinstance(value, str):
        if value in bindings.values:
            bindings.matches[value] += 1
            return bindings.values[value]
        if _MARKER.search(value):
            raise ValueError(f"Undeclared or partial placeholder: {value!r}")
    return value


def _replace_json(payload, bindings):
    if isinstance(payload, list):
        return [_replace_json(item, bindings) for item in payload]
    if isinstance(payload, dict):
        if any(_MARKER.search(key) or key in bindings.values for key in payload):
            raise ValueError("Cannot replace a mapping key")
        return {key: _replace_json(value, bindings) for key, value in payload.items()}
    return _check_scalar(payload, bindings)


class _Loader(yaml.SafeLoader):
    """Only accept unambiguous, tree-shaped YAML documents."""

    def compose_node(self, parent, index):
        event = self.peek_event()
        if event.anchor is not None or event.tag is not None:
            raise ValueError("YAML anchors, aliases and explicit tags are unsupported")
        return super().compose_node(parent, index)

    def construct_mapping(self, node, deep=False):
        return _unique(self.construct_pairs(node, deep=deep))


def read_yaml(text: str):
    return native(yaml.load(text, Loader=_Loader))


def _flow(value):
    # JSON flow syntax quotes all keys/strings. YAML 1.1 needs a decimal point
    # before an exponent to keep a small float from becoming a string.
    if isinstance(value, dict):
        return "{" + ", ".join(f"{_flow(k)}: {_flow(v)}" for k, v in value.items()) + "}"
    if isinstance(value, list):
        return "[" + ", ".join(_flow(v) for v in value) + "]"
    if isinstance(value, float):
        return re.sub(r"^(-?\d+)e", r"\1.0e", repr(value))
    text = json.dumps(value, ensure_ascii=False, allow_nan=False)
    # These characters are line breaks in YAML but literal data in JSON.
    for line_break in ("\x85", "\u2028", "\u2029"):
        text = text.replace(line_break, f"\\u{ord(line_break):04x}")
    return text


def _replace_yaml(source, bindings):
    edits = []

    def visit(node):
        if isinstance(node, yaml.MappingNode):
            for key, child in node.value:
                if _MARKER.search(key.value) or key.value in bindings.values:
                    raise ValueError("Cannot replace a mapping key")
                visit(child)
        elif isinstance(node, yaml.SequenceNode):
            for child in node.value:
                visit(child)
        elif node.tag == "tag:yaml.org,2002:str":
            if node.value in bindings.values:
                if node.style in ("|", ">"):
                    raise ValueError("Block scalar placeholders are unsupported")
                value = _check_scalar(node.value, bindings)
                edits.append((node.start_mark.index, node.end_mark.index, _flow(value)))
            else:
                _check_scalar(node.value, bindings)

    loader = _Loader(source)
    try:
        root = loader.get_single_node()
        if root is None:
            raise ValueError("Empty YAML template")
        native(loader.construct_document(root))
        visit(root)
    finally:
        loader.dispose()
    rendered = splice(source, edits)
    read_yaml(rendered)
    return rendered


def replace_document(context, spec, data, *, is_yaml: bool):
    path = context.path(spec["path"])
    source = path.read_bytes().decode("utf-8")
    bindings = Bindings(context, spec, data)
    if is_yaml:
        rendered = _replace_yaml(source, bindings)
    else:
        result = _replace_json(strict_json(source), bindings)
        rendered = json.dumps(result, indent=4, ensure_ascii=False, allow_nan=False)
    bindings.verify()
    atomic_write(path, rendered)
    return bindings.observables
