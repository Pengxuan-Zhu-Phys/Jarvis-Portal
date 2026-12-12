from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from jarvis_portal.context import IOContext
from jarvis_portal.core.schema import BuiltinSchema

_MISSING = object()


class JsonAdapter(BuiltinSchema):
    format_name = "JSON"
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
        payload = _read_json_document(path, context=context, allow_missing=True)
        observables: dict[str, Any] = {}

        for operation in _iter_write_operations(
            spec,
            data,
            context=context,
        ):
            value = _to_json_compatible(operation.get("value"))
            entry = operation.get("entry")
            name = operation.get("name")
            if operation.get("observable") and name:
                observables[str(name)] = value
            if entry:
                _set_nested(payload, str(entry), value)
            elif name:
                payload[str(name)] = value

        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(_to_json_compatible(payload), indent=4),
            encoding="utf-8",
        )
        # SAMPLE save/copy is HEP FileOperation-owned (not Portal).
        return observables

    def _read_sync(self, context: IOContext, spec: dict[str, Any]) -> dict[str, Any]:
        path = context.path(spec["path"])
        payload = _read_json_document(path, context=context)
        observables: dict[str, Any] = {}
        for variable in spec.get("variables", []):
            name = variable["name"]
            entry = variable.get("entry")
            value = _get_nested(payload, str(entry)) if entry else payload.get(name, _MISSING)
            if value is not _MISSING:
                observables[name] = value
        # SAMPLE save/.temp is HEP FileOperation-owned (not Portal).
        return observables


def _read_json_document(
    path: Path,
    *,
    context: IOContext | None = None,
    allow_missing: bool = False,
) -> dict[str, Any]:
    if not path.exists():
        message = f"File not found: {path}"
        if allow_missing:
            _log_warning(context, message)
        else:
            _log_error(context, message)
        return {}
    text = path.read_text(encoding="utf-8")
    if not text.strip():
        return {}
    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        _log_error(context, f"Error decoding JSON from file: {path}")
        return {}
    if not isinstance(payload, dict):
        raise TypeError(f"JSON document must be an object: {path}")
    return payload


def _iter_write_operations(
    spec: dict[str, Any],
    data: dict[str, Any],
    *,
    context: IOContext,
) -> Iterable[dict[str, Any]]:
    for action in spec.get("actions", []):
        if action.get("type") != "Dump":
            continue
        for variable in action.get("variables", []):
            yield _operation_from_variable(
                variable,
                data,
                context=context,
            )


def _operation_from_variable(
    variable: dict[str, Any],
    data: dict[str, Any],
    *,
    context: IOContext,
) -> dict[str, Any]:
    name = variable["name"]
    observable = False
    if "expression" in variable:
        value = _evaluate_expression(context, str(variable["expression"]), data)
        observable = True
    else:
        value = data.get(name, "MISSING_VALUE")

    item = {"name": name, "value": value, "observable": observable}
    if "entry" in variable:
        item["entry"] = variable["entry"]
    return item


def _evaluate_expression(context: IOContext, expression: str, data: dict[str, Any]) -> Any:
    if context.evaluate_expression is None:
        raise ValueError(
            "JSON input variable uses 'expression', but IOContext.evaluate_expression is not set."
        )
    return context.evaluate_expression(expression, data)


def _set_nested(payload: dict[str, Any], entry: str, value: Any) -> None:
    parts = [part for part in entry.split(".") if part]
    if not parts:
        raise ValueError("JSON entry path must not be empty.")
    current = payload
    for part in parts[:-1]:
        next_value = current.setdefault(part, {})
        if not isinstance(next_value, dict):
            raise ValueError(f"JSON entry '{entry}' crosses non-object key '{part}'.")
        current = next_value
    current[parts[-1]] = value


def _get_nested(payload: dict[str, Any], entry: str) -> Any:
    current: Any = payload
    for part in [part for part in entry.split(".") if part]:
        if not isinstance(current, dict) or part not in current:
            return _MISSING
        current = current[part]
    return current


def _to_json_compatible(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): _to_json_compatible(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_to_json_compatible(item) for item in value]
    if hasattr(value, "tolist") and callable(value.tolist):
        return _to_json_compatible(value.tolist())
    if hasattr(value, "item") and callable(value.item):
        try:
            return value.item()
        except ValueError:
            return value
    return value



def _log_error(context: IOContext | None, message: str) -> None:
    logger = getattr(context, "logger", None)
    if logger is not None and hasattr(logger, "error"):
        logger.error(message)


def _log_warning(context: IOContext | None, message: str) -> None:
    logger = getattr(context, "logger", None)
    if logger is not None and hasattr(logger, "warning"):
        logger.warning(message)
