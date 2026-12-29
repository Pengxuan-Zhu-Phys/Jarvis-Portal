"""Shared IO for read-only scientific metadata adapters."""

from __future__ import annotations

import gzip
import math
import re

from jarvis_portal.adapters._structured import select
from jarvis_portal.core.schema import BuiltinSchema


def finite(raw: str) -> float:
    value = float(raw.replace("D", "e").replace("d", "e"))
    if not math.isfinite(value):
        raise ValueError(f"Non-finite number {raw!r}")
    return value


class XMLStream:
    """Remove terminal SGR sequences from generator headers, including gzip inputs."""

    def __init__(self, stream):
        self.lines = iter(stream)

    def read(self, size=-1):
        chunks = []
        length = 0
        for line in self.lines:
            if "<!DOCTYPE" in line or "<!ENTITY" in line:
                raise ValueError("Unexpected XML declaration")
            if "\x1b" in line:
                line = re.sub(r"\x1b\[[0-9;]*m", "", line)
            chunks.append(line)
            length += len(line)
            if 0 < size <= length:
                break
        return "".join(chunks)


class MetadataAdapter(BuiltinSchema):
    direction = "output"
    flat_keys = False

    async def write_input(self, context, spec, data):
        raise NotImplementedError(f"{self.format_name} is output only")

    async def read_output(self, context, spec):
        return await context.run_blocking(self._read, context.path(spec["path"]), spec)

    def _read(self, path, spec):
        opener = gzip.open if path.suffix.lower() == ".gz" else open
        try:
            with opener(path, "rt", encoding="utf-8") as stream:
                fields = self.parse(stream, spec)
            variables = spec.get("variables", [])
            if self.flat_keys:
                variables = [dict(v, entry=[v["entry"].casefold()]) for v in variables]
            return select(fields, variables)
        except (ValueError, EOFError, gzip.BadGzipFile) as exc:
            raise ValueError(f"{self.format_name} {path}: {exc}") from exc
