from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from jarvis_portal.adapters._template import Bindings, atomic_write
from jarvis_portal.context import IOContext
from jarvis_portal.core.schema import BuiltinSchema


class TextAdapter(BuiltinSchema):
    """Plain-text input writer for placeholder and whole-file replacement."""

    format_name = "Text"
    direction = "input"

    async def write_input(
        self,
        context: IOContext,
        spec: dict[str, Any],
        data: dict[str, Any],
    ) -> dict[str, Any]:
        return await context.run_blocking(self._write_sync, context, spec, data)

    async def read_output(self, context: IOContext, spec: dict[str, Any]) -> dict[str, Any]:
        raise NotImplementedError("Text output reading is not supported.")

    def _write_sync(
        self,
        context: IOContext,
        spec: dict[str, Any],
        data: dict[str, Any],
    ) -> dict[str, Any]:
        path = context.path(spec["path"])
        encoding = spec.get("encoding", "utf-8")
        if any("mode" in a for a in spec.get("actions") or []):
            bindings = Bindings(context, spec, data)
            rendered = bindings.render_text(path.read_bytes().decode(encoding))
            atomic_write(path, rendered, encoding)
            return bindings.observables
        content: str | None = None
        observables: dict[str, Any] = {}

        for action in spec.get("actions") or []:
            if not isinstance(action, dict):
                continue
            action_type = str(action.get("type") or "").strip().casefold()

            if action_type == "replace":
                if content is None:
                    content = path.read_text(encoding=encoding)
                for variable in action.get("variables") or []:
                    if not isinstance(variable, dict):
                        continue
                    name = variable.get("name")
                    placeholder = variable.get("placeholder")
                    if name is None or placeholder is None:
                        continue

                    if "expression" in variable:
                        value = _evaluate_expression(context, variable["expression"], data)
                        observables[str(name)] = value
                    else:
                        value = data.get(name, "MISSING_VALUE")

                    replacement = f"{float(value):.8E}" if value != "MISSING_VALUE" else str(value)
                    content = content.replace(str(placeholder), replacement)

            elif action_type == "file":
                source_name = action.get("source")
                source_value = data.get(source_name)
                if not source_value:
                    context.log_warning(
                        f"Text input source '{source_name}' has no runtime file path."
                    )
                    continue

                source = context.path(source_value)
                if not source.is_file():
                    context.log_warning(f"Text input source file is not found: {source}")
                    continue

                path.parent.mkdir(parents=True, exist_ok=True)
                if not _same_file(source, path):
                    shutil.copyfile(source, path)
                # File replacement is terminal, matching Jarvis-HEP's existing
                # SLHA File action semantics.
                return observables

        if content is not None:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding=encoding)

        return observables


def _evaluate_expression(
    context: IOContext,
    expression: Any,
    data: dict[str, Any],
) -> Any:
    if context.evaluate_expression is None:
        raise ValueError(
            "Text input variable uses 'expression', but IOContext.evaluate_expression is not set."
        )
    return context.evaluate_expression(str(expression), data)


def _same_file(source: Path, destination: Path) -> bool:
    try:
        return source.samefile(destination)
    except FileNotFoundError:
        return False
