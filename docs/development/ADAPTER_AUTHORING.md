# Adapter Authoring

Adapters are small objects that implement format-specific reads and writes. They should be easy to test in isolation and should not depend on Jarvis-HEP internals.

## Adapter Shape

An adapter should provide these attributes:

- `format_name`: the public format name, for example `JSON`, `SLHA`, or `ROOT`
- `direction`: one of `input`, `output`, or `both`

It should provide these async methods:

```python
async def write_input(
    self,
    context: IOContext,
    spec: dict[str, Any],
    data: dict[str, Any],
) -> dict[str, Any]:
    ...

async def read_output(
    self,
    context: IOContext,
    spec: dict[str, Any],
) -> dict[str, Any]:
    ...
```

`write_input` should create or update files needed by an external program. `read_output` should return a dictionary of values read from files.

Each adapter should also have an independent example directory under `examples/formats/<format>/`. That directory documents the Jarvis-HEP-facing YAML shape and the compact `input` / `output` IO shape accepted by `jportal file`. See the [format catalog](FORMAT_CATALOG.md).

## What Adapters May Do

Adapters may:

- use `context.path(...)` to resolve file paths supplied in the spec
- use `context.run_blocking(...)` for synchronous parser and filesystem work
- parse and serialize their own file format
- create parent directories for files they write
- return format-derived values from `read_output`
- raise clear installation errors if a format library is missing at call time
- accept format-specific fields in `spec`, such as `block`, `entry`, `encoding`, or `operations`

## What Adapters May Not Do

Adapters should not:

- parse Jarvis-HEP YAML IO blocks
- expand Jarvis-HEP path markers such as `&J`, `@PackID`, `@SampleID`, or `@Sdir`
- evaluate expressions such as `x * Pi` (unless the caller passed an evaluator on `IOContext` and the adapter is explicitly designed to use it)
- decide which variables a workflow should read or write
- construct Jarvis-HEP sample contexts
- decide save, copy, or archive policy (no SAMPLE save/copy side effects)
- call Jarvis-HEP loggers or IO managers directly instead of using `IOContext`
- make heavy format libraries required just to import `jarvis_portal` (lazy import at use time is preferred)

## Registering Adapters

Register an adapter on a registry instance:

```python
from jarvis_portal import IORegistry

registry = IORegistry()
registry.register("Example", ExampleAdapter(), "both")
```

Use `override=True` only when intentionally replacing an existing adapter:

```python
registry.register("Example", NewExampleAdapter(), "both", override=True)
```

For the package default registry (**V1** surface at top level):

```python
from jarvis_portal import register

register("Example", ExampleAdapter(), "both")
```

For the **V2** surface:

```python
from jarvis_portal.v2 import register

register("Example", ExampleAdapter(), "both")
```

Built-in adapters are registered by:

- V1: `jarvis_portal.v1.builtins.register_builtins` (also re-exported as `jarvis_portal.builtins`)
- V2: `jarvis_portal.v2.builtins.register_builtins`

## Entry Point Discovery

`pyproject.toml` declares the Python entry point group used by Jarvis-HEP and third-party packages:

```toml
[project.entry-points."jarvishep.io"]
json = "jarvis_portal.adapters.json:JsonAdapter"
csv = "jarvis_portal.adapters.csv:CsvAdapter"
tsv = "jarvis_portal.adapters.tsv:TsvAdapter"
dat = "jarvis_portal.adapters.dat:DatAdapter"
wolfram = "jarvis_portal.adapters.wolfram:WolframAdapter"
slha = "jarvis_portal.adapters.slha:SLHAAdapter"
xslha = "jarvis_portal.adapters.xslha:XSLHAAdapter"
```

Only formats that are ready for discovery should be listed here. Adapter code may exist in the repository before it is exposed via a surface's allow-list.

Jarvis-Portal exposes discovery helpers per product surface:

```python
# V1 (default top-level) — base formats only
from jarvis_portal import create_entry_point_registry

registry = create_entry_point_registry()

# V2 — base formats + SLHA/xSLHA
from jarvis_portal.v2 import create_entry_point_registry as create_v2_registry

v2_registry = create_v2_registry()
```

`create_entry_point_registry()` returns a fresh registry with that surface's built-ins plus installed adapter entry points from `jarvishep.io` whose entry point names are listed in that surface's `EXPOSED_FORMATS`. `discover_entry_points(registry)` (from `jarvis_portal.core.registry`) loads entry points into an existing registry.

`EXPOSED_FORMATS` is the public allow-list for a product surface:

| Surface | Location | Formats |
|---------|----------|---------|
| V1 | `jarvis_portal.v1.registry.EXPOSED_FORMATS` | `json`, `csv`, `tsv`, `dat`, `wolfram`, `text` |
| V2 | `jarvis_portal.v2.registry.EXPOSED_FORMATS` | above + `slha`, `xslha` |

Add a format to a surface's `EXPOSED_FORMATS` and builtins only after its adapter behavior is tested, and keep this document in sync when the constants change.

Discovery defaults to `on_error="warn"`: broken or stale entry points are skipped with a `RuntimeWarning` instead of preventing Jarvis-HEP from starting. Use `on_error="raise"` in strict tests.

Development tools can pass `allowed_formats=None` to load every installed entry point, including experimental ones. Jarvis-HEP should use the default for its target surface (V1 or V2).

Jarvis-HEP V1 should keep using top-level `create_entry_point_registry()`. Jarvis-HEP V2 should import from `jarvis_portal.v2`. Keep Jarvis-HEP-owned formats such as `File` registered on the Jarvis-HEP side.

Third-party packages should use the same entry point group.

## Example Adapter

This adapter writes and reads a simple `key=value` text format:

```python
from __future__ import annotations

from typing import Any

from jarvis_portal import IOContext


class KeyValueAdapter:
    format_name = "KeyValue"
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
        keys = spec.get("keys", data.keys())
        lines = [f"{key}={data[key]}" for key in keys if key in data]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(lines) + "\n", encoding=spec.get("encoding", "utf-8"))
        return {}

    def _read_sync(self, context: IOContext, spec: dict[str, Any]) -> dict[str, Any]:
        path = context.path(spec["path"])
        raw = path.read_text(encoding=spec.get("encoding", "utf-8"))
        values = {}
        for line in raw.splitlines():
            if not line.strip() or "=" not in line:
                continue
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip()
        return {item["name"]: values.get(item["name"]) for item in spec.get("variables", [])}
```

Register it:

```python
registry.register("KeyValue", KeyValueAdapter(), "both")
```
