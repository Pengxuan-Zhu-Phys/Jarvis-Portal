from __future__ import annotations

from typing import Any

from jarvis_portal.context import IOContext


class SLHAAdapter:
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
        pyslha = _import_pyslha()
        path = context.path(spec["path"])
        encoding = spec.get("encoding", "utf-8")
        content = path.read_text(encoding=encoding)
        observables: dict[str, Any] = {}

        # V1-style actions (Replace / SLHA / File) and Portal operations.
        # The card is parsed only for structured edits, so a text-only write keeps
        # the original layout and comments and works on input cards that pyslha
        # cannot parse yet (for example a template that still holds placeholders).
        for action in spec.get("actions") or []:
            if not isinstance(action, dict):
                continue
            action_type = str(action.get("type") or "").strip()
            if action_type == "Replace":
                for var in action.get("variables") or []:
                    if not isinstance(var, dict):
                        continue
                    value = var.get("value", data.get(var.get("name")))
                    if context.evaluate_expression is not None and var.get("expression"):
                        value = context.evaluate_expression(str(var["expression"]), data)
                        if var.get("name"):
                            observables[str(var["name"])] = value
                    placeholder = var.get("placeholder")
                    if placeholder is not None and value is not None:
                        content = content.replace(str(placeholder), f"{float(value):.8E}")
            elif action_type == "SLHA":
                document = pyslha.readSLHA(content)
                for var in action.get("variables") or []:
                    if not isinstance(var, dict) or "block" not in var:
                        continue
                    value = var.get("value", data.get(var.get("name")))
                    if context.evaluate_expression is not None and var.get("expression"):
                        value = context.evaluate_expression(str(var["expression"]), data)
                        if var.get("name"):
                            observables[str(var["name"])] = value
                    entry = var.get("entry")
                    key = tuple(entry) if isinstance(entry, list) else entry
                    document.blocks[var["block"]][key] = (
                        f"{float(value):.8E}" if value is not None else value
                    )
                content = pyslha.writeSLHA(document, ignorenobr=True)
            elif action_type == "File":
                source_name = action.get("source")
                source_value = data.get(source_name)
                source = context.path(source_value) if source_value else None
                if source is None or not source.is_file():
                    context.log_warning(
                        f"SLHA input source file is not found: '{source_name}' -> {source_value}"
                    )
                    continue
                content = source.read_text(encoding=encoding)
                # File replacement is terminal, matching Jarvis-HEP's SLHA File action.
                break

        document = None
        for operation in spec.get("operations", []):
            value = operation.get("value", data.get(operation.get("name")))
            if operation.get("op") == "replace_text":
                if document is not None:
                    content = pyslha.writeSLHA(document, ignorenobr=True)
                    document = None
                content = content.replace(str(operation["placeholder"]), str(value))
                continue
            block = operation.get("block")
            entry = operation.get("entry")
            if block is None or entry is None:
                continue
            if document is None:
                document = pyslha.readSLHA(content)
            key = tuple(entry) if isinstance(entry, list) else entry
            document.blocks[block][key] = value
        if document is not None:
            content = pyslha.writeSLHA(document, ignorenobr=True)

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
