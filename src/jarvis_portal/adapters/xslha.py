from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any

from jarvis_portal.context import IOContext


class XSLHAAdapter:
    format_name = "xSLHA"
    direction = "output"

    async def write_input(
        self,
        context: IOContext,
        spec: dict[str, Any],
        data: dict[str, Any],
    ) -> dict[str, Any]:
        raise NotImplementedError("xSLHA input writing is not currently supported.")

    async def read_output(self, context: IOContext, spec: dict[str, Any]) -> dict[str, Any]:
        return await context.run_blocking(self._read_sync, context, spec)

    def _read_sync(self, context: IOContext, spec: dict[str, Any]) -> dict[str, Any]:
        xslha = _import_xslha()
        path = context.path(spec["path"])
        source = path.read_text(encoding=spec.get("encoding", "utf-8")) if path.exists() else ""
        document = xslha.read(str(path))
        observables: dict[str, Any] = {}
        for variable in spec.get("variables", []):
            name = variable["name"]
            block = str(variable.get("block", "")).upper()
            entry = variable.get("entry")
            value = _read_xslha_value(document, block, entry)
            if isinstance(value, list):
                observables[f"Re[{name}]"] = value[0]
                observables[f"Im[{name}]"] = value[1]
            else:
                observables[name] = value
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


def _read_xslha_value(document: Any, block: str, entry: Any) -> Any:
    if block == "DECAY":
        if isinstance(entry, int):
            return document.widths[entry]
        decays = document.br[entry[0]]
        return decays.get(tuple(sorted(deepcopy(entry[1:]))), 0.0)
    if block == "DECAY1L":
        if isinstance(entry, int):
            return document.widths1L[entry]
        decays = document.br1L[entry[0]]
        return decays.get(tuple(sorted(deepcopy(entry[1:]))), 0.0)
    key = str(entry) if isinstance(entry, int) else ",".join(map(str, entry))
    return document.blocks[block][key]


def _import_xslha():
    try:
        import xslha
    except ImportError as exc:
        raise ImportError(
            "xSLHA support requires xslha (a core dependency of Jarvis-HEP-Portal). "
            "Reinstall with `pip install -U Jarvis-HEP-Portal`."
        ) from exc
    return xslha
