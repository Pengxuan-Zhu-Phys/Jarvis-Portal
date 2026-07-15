from __future__ import annotations

from pathlib import Path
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
        content = path.read_text(encoding=spec.get("encoding", "utf-8"))
        document = pyslha.readSLHA(content)
        observables: dict[str, Any] = {}

        # V1-style actions (Replace / SLHA) and Portal operations.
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
                document = pyslha.readSLHA(content)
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

        for operation in spec.get("operations", []):
            value = operation.get("value", data.get(operation.get("name")))
            if operation.get("op") == "replace_text":
                content = content.replace(str(operation["placeholder"]), str(value))
                document = pyslha.readSLHA(content)
                continue
            block = operation.get("block")
            entry = operation.get("entry")
            if block is None or entry is None:
                continue
            key = tuple(entry) if isinstance(entry, list) else entry
            document.blocks[block][key] = value

        path.parent.mkdir(parents=True, exist_ok=True)
        text = pyslha.writeSLHA(document, ignorenobr=True)
        path.write_text(text, encoding=spec.get("encoding", "utf-8"))
        saved = _save_copy_if_requested(context, spec, path, text)
        if saved and "name" in spec and bool(spec.get("save", False)):
            observables[str(spec["name"])] = saved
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
        saved = _save_copy_if_requested(
            context, spec, path, source, output_default_temp=True
        )
        if saved and "name" in spec and bool(spec.get("save", False)):
            observables[str(spec["name"])] = saved
        elif saved and "name" in spec:
            observables[str(spec["name"])] = saved
        return observables


def _save_copy_if_requested(
    context: IOContext,
    spec: dict[str, Any],
    source_path: Path,
    content: str,
    *,
    output_default_temp: bool = False,
) -> str | None:
    save = bool(spec.get("save", False))
    if not save and not output_default_temp:
        return None
    if context.sample_save_dir is None:
        if save:
            logger = getattr(context, "logger", None)
            if logger is not None and hasattr(logger, "warning"):
                logger.warning(
                    "IO save:true ignored: sample_save_dir is not set "
                    "(Sample not materialized). File: %s",
                    source_path,
                )
        return None
    base_dir = Path(context.sample_save_dir)
    if not save and output_default_temp:
        base_dir = base_dir / ".temp"
    base_dir.mkdir(parents=True, exist_ok=True)
    module = context.module or spec.get("module")
    filename = source_path.name if module is None else f"{source_path.name}@{module}"
    target = base_dir / filename
    target.write_text(content, encoding="utf-8")
    return str(target)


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
