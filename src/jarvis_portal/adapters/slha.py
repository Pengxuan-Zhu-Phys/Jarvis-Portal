from __future__ import annotations

import math
import re
from typing import Any

from jarvis_portal.adapters._slha_scale import block_scale, scale_number
from jarvis_portal.context import IOContext
from jarvis_portal.core.schema import BuiltinSchema


class SLHAAdapter(BuiltinSchema):
    format_name = "SLHA"
    direction = "both"

    async def write_input(
        self,
        context: IOContext,
        spec: dict[str, Any],
        data: dict[str, Any],
    ) -> dict[str, Any]:
        return await context.run_blocking(self._write_sync, context, spec, data)

    async def read_output(self, context: IOContext, spec: dict[str, Any]) -> dict[str, Any]:
        return await context.run_blocking(self._read_sync, context, spec)

    def _write_sync(
        self,
        context: IOContext,
        spec: dict[str, Any],
        data: dict[str, Any],
    ) -> dict[str, Any]:
        path = context.path(spec["path"])
        encoding = spec.get("encoding", "utf-8")
        content: str | None = None
        observables: dict[str, Any] = {}

        # Only load the destination when an action needs its original contents.
        # A leading File action can supply the contents of a fresh input.
        for action in spec.get("actions") or []:
            if not isinstance(action, dict):
                continue
            action_type = str(action.get("type") or "").strip()
            if action_type == "File":
                source_name = action.get("source")
                source_value = data.get(source_name)
                source = context.path(source_value) if source_value else None
                if source is None or not source.is_file():
                    context.log_warning(
                        f"SLHA input source file is not found: '{source_name}' -> {source_value}"
                    )
                    continue
                content = source.read_text(encoding=encoding)
                continue
            if action_type not in ("Replace", "SLHA", "WriteBlock", "ConvertToSLHA1"):
                continue
            if content is None:
                content = path.read_text(encoding=encoding)
            if action_type == "Replace":
                for var in action.get("variables") or []:
                    if not isinstance(var, dict):
                        continue
                    value = _write_value(var, context, data, observables)
                    placeholder = var.get("placeholder")
                    if placeholder is not None and value is not None:
                        content = content.replace(str(placeholder), f"{float(value):.8E}")
            elif action_type == "SLHA":
                changes: dict[str, dict[tuple[int, ...], str]] = {}
                for var in action.get("variables") or []:
                    if not isinstance(var, dict) or "block" not in var:
                        continue
                    name = var["block"].strip().upper()
                    value = _write_value(var, context, data, observables)
                    entry = var.get("entry")
                    key = () if entry is None else (entry,)
                    if isinstance(entry, list):
                        key = tuple(entry)
                    if any(type(index) is not int for index in key):
                        raise ValueError(f"SLHA {name}: entry must contain integer indices")
                    entries = changes.setdefault(name, {})
                    entries[key] = _block_number(value, f"SLHA {name}", "value")
                for name, entries in changes.items():
                    span = _block_span(content, name, "SLHA")
                    if span is None:
                        raise KeyError(name)
                    start, end = span
                    block = _edit_entries(content[start:end], entries, name)
                    content = content[:start] + block + content[end:]
            elif action_type == "WriteBlock":
                content = _write_block(content, action, context, data, observables)
            elif action_type == "ConvertToSLHA1":
                if str(action.get("model") or "").strip().upper() != "MSSM":
                    raise ValueError("ConvertToSLHA1 input action requires model: MSSM")
                from jarvis_portal.adapters.mssm_slha1 import project_mssm_slha1

                content = project_mssm_slha1(content)

        if content is None:
            content = path.read_text(encoding=encoding)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding=encoding)
        # SAMPLE save/copy is HEP FileOperation-owned (not Portal).
        return observables

    def _read_sync(self, context: IOContext, spec: dict[str, Any]) -> dict[str, Any]:
        pyslha = _import_pyslha()
        path = context.path(spec["path"])
        source = path.read_text(encoding=spec.get("encoding", "utf-8"))
        document = pyslha.readSLHA(source)
        observables: dict[str, Any] = {}
        for variable in spec.get("variables", []):
            name = variable["name"]
            block = variable.get("block")
            entry = variable.get("entry")
            if block == "DECAY":
                observables[name] = _read_decay(document, entry)
            else:
                key = tuple(entry) if isinstance(entry, list) else entry
                observables[name] = document.blocks[block][key]
        # SAMPLE save/.temp is HEP FileOperation-owned (not Portal).
        return observables


def _write_value(
    variable: dict[str, Any],
    context: IOContext,
    data: dict[str, Any],
    observables: dict[str, Any],
) -> Any:
    name = variable.get("name")
    value = variable["value"] if "value" in variable else data.get(name)
    if "expression" in variable:
        if context.evaluate_expression is None:
            raise ValueError("SLHA expression needs IOContext.evaluate_expression")
        value = context.evaluate_expression(str(variable["expression"]), data)
        if name:
            observables[str(name)] = value
    return value


_BLOCK_NAME = re.compile(r"[A-Za-z0-9_]+")
_SECTION_HEADER = re.compile(
    r"^[ \t]*(?:BLOCK[ \t]+(?P<block>[^ \t\r\n#]+)|DECAY(?:1L)?\b|XSECTION\b)",
    re.IGNORECASE | re.MULTILINE,
)


def _block_span(content: str, name: str, action: str, scale: Any = None) -> tuple[int, int] | None:
    sections = list(_SECTION_HEADER.finditer(content))
    matches = [i for i, m in enumerate(sections) if (m["block"] or "").upper() == name]
    if len(matches) > 1:
        if scale is not None:
            requested = scale_number(scale)
            matches = [
                i
                for i in matches
                if (token := block_scale(content[sections[i].start() :].partition("\n")[0]))
                and scale_number(token) == requested
            ]
        if len(matches) != 1:
            raise ValueError(f"{action} {name}: ambiguous block name")
    if not matches:
        return None
    i = matches[0]
    start = sections[i].start()
    end = sections[i + 1].start() if i + 1 < len(sections) else len(content)
    lines = content[start:end].splitlines(keepends=True)
    while len(lines) > 1 and not lines[-1].split("#", 1)[0].strip():
        end -= len(lines.pop())
    return start, end


def _edit_entries(block: str, changes: dict[tuple[int, ...], str], name: str) -> str:
    lines = block.splitlines(keepends=True)
    seen = set()
    for i in range(1, len(lines)):
        fields = list(re.finditer(r"\S+", lines[i].partition("#")[0]))
        if not fields:
            continue
        # Leading integer tokens are indices. A value can span several tokens
        # (e.g. a generator name in SPINFO); always leave one token for it.
        indices = []
        for field in fields[:-1]:
            try:
                indices.append(int(field[0]))
            except ValueError:
                break
        key = tuple(indices)
        if key in changes:
            if key in seen:
                raise ValueError(f"SLHA {name}: duplicate entry {key}")
            seen.add(key)
            start, end = fields[len(key)].start(), fields[-1].end()
            lines[i] = lines[i][:start] + changes[key] + lines[i][end:]
    for key, value in changes.items():
        if key not in seen:
            if not lines[-1].endswith("\n"):
                lines.append("\n")
            lines.append("  " + "  ".join((*map(str, key), value)) + "\n")
    return "".join(lines)


def _write_block(
    content: str,
    action: dict[str, Any],
    context: IOContext,
    data: dict[str, Any],
    observables: dict[str, Any],
) -> str:
    raw_name = action.get("block")
    if not isinstance(raw_name, str) or not _BLOCK_NAME.fullmatch(raw_name.strip()):
        raise ValueError("WriteBlock action requires a valid block name")
    name = raw_name.strip().upper()
    span = _block_span(content, name, "WriteBlock", action.get("scale"))
    existing_scale = block_scale(content[span[0] :].partition("\n")[0]) if span else None
    scale = f" Q= {existing_scale}" if existing_scale else ""
    if "scale" in action:
        value = _block_number(action["scale"], f"WriteBlock {name}", "scale")
        if not existing_scale or scale_number(action["scale"]) != scale_number(existing_scale):
            scale = f" Q= {value}"

    variables = action.get("variables")
    if not isinstance(variables, (list, tuple)) or not variables:
        raise ValueError(f"WriteBlock {name}: variables must be a nonempty list")
    lines = [f"BLOCK {name}{scale}\n"]
    entries: set[tuple[int, ...]] = set()
    for variable in variables:
        if not isinstance(variable, dict):
            raise ValueError(f"WriteBlock {name}: each variable must be a mapping")
        var_name = variable.get("name")
        if var_name is not None and not isinstance(var_name, str):
            raise ValueError(f"WriteBlock {name}: variable name must be a string")
        entry = variable.get("entry")
        if entry is None:
            indices = ()
        else:
            indices = tuple(entry) if isinstance(entry, list) else (entry,)
            if not indices or any(type(index) is not int for index in indices):
                raise ValueError(f"WriteBlock {name}: entry must be an integer or list of integers")
        if indices in entries:
            raise ValueError(f"WriteBlock {name}: duplicate entry {entry!r}")
        if not indices and len(variables) != 1:
            raise ValueError(f"WriteBlock {name}: an unindexed scalar must be the only variable")
        entries.add(indices)
        value = _write_value(variable, context, data, observables)
        field = var_name or f"entry {entry!r}"
        number = _block_number(value, f"WriteBlock {name}", field)
        columns = [*(str(index) for index in indices), number]
        lines.append(f"  {'  '.join(columns)}\n")

    block_text = "".join(lines)
    if span is None:
        separator = "\n" if content and not content.endswith("\n") else ""
        return content + separator + block_text

    start, end = span
    return content[:start] + block_text + content[end:]


def _block_number(value: Any, block: str, field: str) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        raise ValueError(f"{block}: {field} requires a finite numeric value") from None
    if not math.isfinite(number):
        raise ValueError(f"{block}: {field} requires a finite numeric value")
    return f"{number:.8E}"


def _read_decay(document: Any, entry: Any) -> Any:
    if isinstance(entry, int):
        return float(document.decays[entry].__dict__["totalwidth"])
    decays = document.decays[entry[0]].__dict__["decays"]
    for decay in decays:
        if set(entry[1:]) == set(decay.ids):
            return decay.br
    return 0.0


def _import_pyslha():
    try:
        import pyslha
    except ImportError as exc:
        raise ImportError(
            "SLHA support requires pyslha (a core dependency of Jarvis-HEP-Portal). "
            "Reinstall with `pip install -U Jarvis-HEP-Portal`."
        ) from exc
    return pyslha
