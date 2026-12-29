"""Typed input bindings shared by text and structured templates."""

from __future__ import annotations

import math
import os
import re
import stat
import tempfile
from collections import Counter
from pathlib import Path

from jarvis_portal.context import IOContext

_MARKER = re.compile(r">{3,}[^<>\r\n]+<{3,}")


def atomic_write(path: Path, content: str, encoding: str = "utf-8") -> None:
    """Only replace the private template once rendering and encoding succeed."""
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Expected a regular template file: {path}")
    payload = content.encode(encoding)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        staged = Path(tmp.name)
        try:
            tmp.write(payload)
            tmp.close()
            staged.chmod(stat.S_IMODE(path.stat().st_mode))
            os.replace(staged, path)
        finally:
            staged.unlink(missing_ok=True)


def native(value):
    """Only accept finite, serializable data. Never silently stringify keys."""
    if isinstance(value, dict):
        if not all(isinstance(k, str) for k in value):
            raise TypeError("Template mapping keys must be strings")
        return {k: native(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [native(v) for v in value]
    if hasattr(value, "tolist"):
        return native(value.tolist())
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError("Non-finite template value")
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise TypeError(f"Unsupported template value: {type(value).__name__}")


class Bindings:
    """Bind a batch exactly once, then verify matches against the original template."""

    def __init__(self, context: IOContext, spec: dict, data: dict):
        self.values = {}
        self.observables = {}
        self.expected = {}
        self.matches = Counter()
        names = set()
        for action in spec["actions"]:
            if action["type"].lower() != "replace" or action.get("mode") != "typed":
                raise ValueError("Typed Replace cannot be mixed with other actions")
            if not action.get("variables"):
                raise ValueError("Typed Replace needs variables")
            for var in action["variables"]:
                name, token = var["name"], var["placeholder"]
                count = var.get("count", 1)
                if type(count) is not int or count < 1:
                    raise ValueError(f"Invalid match count for {name}")
                if (
                    not isinstance(token, str)
                    or not token
                    or token in self.values
                    or not name
                    or name in names
                ):
                    raise ValueError(f"Empty or duplicate name/placeholder: {name}, {token!r}")
                names.add(name)
                if "expression" in var:
                    if context.evaluate_expression is None:
                        raise ValueError("Replace needs IOContext.evaluate_expression")
                    value = native(context.evaluate_expression(str(var["expression"]), data))
                    self.observables[name] = value
                else:
                    if name not in data:
                        raise ValueError(f"Missing input variable: {name}")
                    value = native(data[name])
                self.values[token] = value
                self.expected[token] = count
        if not self.values:
            raise ValueError("No template bindings")

    def verify(self):
        for token, count in self.expected.items():
            if self.matches[token] != count:
                raise ValueError(
                    f"Placeholder {token!r}: expected {count}, found {self.matches[token]}"
                )

    def render_text(self, source: str) -> str:
        # Collect matches before substitution. Never scan a replacement as a new token.
        edits = []
        for token, value in self.values.items():
            if not isinstance(value, (int, float, str, bool)):
                raise TypeError(f"Expected a scalar for text placeholder {token!r}")
            text = str(value)
            if re.search(r"[\x00\r\n\v\f\x1c-\x1e\x85\u2028\u2029]", text):
                raise ValueError(f"Invalid multiline or NUL replacement for {token!r}")
            for match in re.finditer(re.escape(token), source):
                self.matches[token] += 1
                edits.append((*match.span(), text))
        for marker in _MARKER.findall(source):
            if marker not in self.values:
                raise ValueError(f"Undeclared placeholder {marker}")
        self.verify()
        return splice(source, edits)


def splice(source: str, edits: list[tuple[int, int, str]]) -> str:
    chunks = []
    cursor = 0
    for start, end, text in sorted(edits):
        if start < cursor:
            raise ValueError("Overlapping template placeholders")
        chunks.extend((source[cursor:start], text))
        cursor = end
    chunks.append(source[cursor:])
    return "".join(chunks)
