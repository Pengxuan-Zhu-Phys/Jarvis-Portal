# Architecture

Jarvis-Portal is the standalone IO adapter and registry package for the Jarvis ecosystem.

Its main purpose is to provide a small, stable layer that Jarvis-HEP can call when it needs format-specific file reads and writes. Jarvis-Portal is not a full workflow runtime.

## Package Goals

- Provide a lightweight IO adapter registry.
- Define a small adapter interface for input writing and output reading.
- Provide runtime context objects that let callers pass path resolution, logging, and blocking-work execution behavior into adapters.
- Ship built-in adapters only after their behavior is tested.
- Expose formats only through the product surface (`v1` or `v2`) that is ready for that consumer.
- Leave room for future adapters for ROOT, HepMC, LHE, YODA, SPheno, MadGraph cards, and other HEP calculator formats.
- Serve YAML-driven Jarvis workflows through Jarvis-HEP without taking ownership of YAML parsing or runtime semantics.

## Ownership Boundary With Jarvis-HEP

Jarvis-HEP owns runtime and workflow semantics:

- YAML IO block parsing
- runtime path markers such as `&J`, `@PackID`, `@SampleID`, and `@Sdir`
- expression evaluation such as `x * Pi`
- sample and runtime context construction
- save, copy, and archive policy
- logger and IO manager integration
- deciding which variables are written or read

Jarvis-Portal owns format behavior:

- adapter registration and lookup
- adapter interface definitions
- format-specific read and write behavior
- JSON nested entry assignment and lookup
- tested format-specific parsing/writing
- future format-specific HEP IO logic

Jarvis-HEP should prepare concrete adapter specs and data values, then call Jarvis-Portal. Jarvis-Portal should not parse Jarvis-HEP YAML blocks or infer workflow policy.

Adapters perform variable-level read/write for their format only. They must not implement sample save/copy/archive side effects; that policy stays in Jarvis-HEP.

## Product Surfaces (V1 / V2)

Adapters are shared under `jarvis_portal.adapters`. Interface factories are versioned so Jarvis-HEP V1 and V2 can pin different format allow-lists without sharing process-local registry state.

| Surface | Import | Default formats |
|---------|--------|-----------------|
| **V1** (top-level and `jarvis_portal.v1`) | `from jarvis_portal import create_entry_point_registry` | JSON, CSV, TSV, DAT, Wolfram, Text (input) |
| **V2** | `from jarvis_portal.v2 import create_entry_point_registry` | above **+ SLHA, xSLHA** |

Layout:

- `jarvis_portal.core.registry`: shared `IORegistry` container, entry-point discovery, `IOAdapter` protocol
- `jarvis_portal.v1`: V1 builtins and factories (`EXPOSED_FORMATS` without SLHA/xSLHA)
- `jarvis_portal.v2`: V2 builtins and factories (`EXPOSED_FORMATS` includes SLHA/xSLHA)
- `jarvis_portal` top-level: re-exports the **V1** factories for backward compatibility
- `jarvis_portal.manual_cards`: declarative per-format manual content (one YAML resource per format) loaded by the CLI through `importlib.resources`

Do not call V1 factory functions from V2 code (or vice versa).

## Registry Architecture

The registry container is `jarvis_portal.core.registry.IORegistry` (also re-exported as `jarvis_portal.IORegistry`).

Adapters are registered by format name and direction:

```python
registry.register("JSON", JsonAdapter(), "both")
```

Format lookup is case-insensitive. Direction lookup accepts:

- `input`
- `output`
- `both`

When a direction-specific adapter is not found, the registry falls back to a `both` adapter for the same format. If no adapter is found, `MissingAdapterError` reports the requested format and the available formats for that direction.

`create_default_registry()` returns a fresh registry populated by the surface's `register_builtins()`. `create_entry_point_registry()` returns a fresh registry populated by built-ins plus installed `jarvishep.io` entry points allowed by that surface's `EXPOSED_FORMATS`. Broken entry points are skipped with a warning by default; strict callers can pass `on_error="raise"`.

Jarvis-HEP should use the entry-point registry for the surface it targets (`jarvis_portal` / V1, or `jarvis_portal.v2`). Newly developed formats must be added to the appropriate surface's `EXPOSED_FORMATS` (and builtins) before that consumer can see them.

Module-level helpers such as `get()`, `register()`, and `available_formats()` use a process-local default registry **for that surface only**.

## IOContext Role

`IOContext` is the runtime-owned object passed into every adapter call.

It currently carries:

- optional logger
- optional IO manager
- sample and package identifiers
- sample save directory
- project root
- module name
- optional path resolver
- optional expression evaluator
- runtime values

Adapters should use `context.path(value)` for file paths. If Jarvis-HEP supplies a resolver, `IOContext` delegates path handling to it. Otherwise, relative paths can be resolved against `project_root`.

Adapters should use `context.run_blocking(...)` around synchronous file or parser work. If a caller provides an IO manager with `run_blocking`, that manager is used. Otherwise, work is dispatched through the active event loop executor.

`IOContext` can carry an expression evaluator for runtime integration, but current adapters should not use it to interpret Jarvis-HEP expressions unless that behavior has been explicitly assigned to Jarvis-Portal.

## Adapter Interface Role

The adapter protocol is `jarvis_portal.core.registry.IOAdapter` (re-exported as `jarvis_portal.IOAdapter`).

Adapters expose:

- `format_name`: human-readable format name, such as `JSON`
- `direction`: `input`, `output`, or `both`
- `async write_input(context, spec, data) -> dict`
- `async read_output(context, spec) -> dict`

`write_input` writes input files for external tools. `read_output` reads output files and returns observable values.

The registry does not enforce inheritance. Any object with the expected attributes and methods can be registered.

## Built-In Adapters

Base formats (V1 and V2), registered via `jarvis_portal.v1.builtins` / `jarvis_portal.v2.builtins`:

- `JSON`: reads and writes JSON documents. Supports nested entries using dot-separated paths such as `settings.model.mass`.
- `CSV`: reads and writes comma-separated tables with optional header rows and column/row addressing.
- `TSV`: reads and writes tab-separated tables with the same table contract as CSV.
- `DAT`: reads and writes whitespace-separated tables; supports explicit `columns` and a `comment` character for headerless files.
- `Wolfram`: reads and writes Wolfram Language Association (`.wl`) documents. Supports the same dotted entry paths as JSON, plus numeric list indexing.
- `Text`: input only. Does not parse a structured format; supports Jarvis-HEP-style `Replace` placeholders and a terminal `File` action that copies an upstream runtime file byte-for-byte.

HEP formats (V2 only):

- `SLHA`: input and output via `pyslha` (core dependency). Supports Jarvis-HEP-style `Replace`/`SLHA`/`File` actions and block/entry variables. The card is parsed only for structured edits, so text-only writes preserve layout and work on templates `pyslha` cannot parse.
- `xSLHA`: output-only via `xslha` (core dependency). Reads blocks, decays, and related values; `write_input` is unsupported.

`pyslha` and `xslha` ship as core package dependencies. Legacy install extras `[slha]` / `[xslha]` / `[all]` remain as empty aliases for older install lines.

Adapter modules are always importable from `jarvis_portal.adapters`; only the product surface decides whether they appear on the default registry.

## CLI Role

The `jportal` command is a lightweight utility entry point.

Current behavior:

- `jportal file` is the only supported CLI shape.
- `jportal man`, `jportal man <format>`, `jportal -h`, and `jportal -v` are the only utility exceptions.
- stdout is the observable dictionary itself encoded as JSON.
- the observable dictionary is flat and contains `name: value` items.
- help and manual pages render through Rich panels (`rich`, core dependency); the layout contract is [CLI Help Style](CLI_HELP_STYLE.md) and the per-format manual content lives in `jarvis_portal.manual_cards`, not in `cli.py`.

The CLI should stay separate from Jarvis-HEP workflow execution. Do not add options or alternate modes casually; any CLI expansion needs an explicit design decision.

### CLI-Only Exceptions To The Ownership Boundary

Two behaviors exist only so `jportal file` can run example YAML standalone. They are deliberate, narrow exceptions to the ownership boundary above, not precedents for moving Jarvis-HEP semantics into Jarvis-Portal:

- `extract_jarvis_hep_io` in `cli.py` recognizes the outermost `Calculators.Modules[].execution.input/output` lists so `jarvis-hep.yaml` examples can be run directly. It does not expand path markers, evaluate workflow policy, or parse any other part of a Jarvis-HEP card.
- `evaluate_runtime_expression` in `cli.py` evaluates simple arithmetic expressions (names, `Pi`, `+ - * / % **`) for the CLI's own `IOContext`. Adapters still receive expression evaluation only through `IOContext.evaluate_expression`; when Jarvis-HEP is the caller, Jarvis-HEP supplies its own evaluator.

## Non-Goals

Jarvis-Portal should not own:

- Jarvis-HEP YAML IO block parsing
- runtime path marker expansion
- expression evaluation
- sample construction
- workflow scheduling
- calculator execution
- save/copy/archive decisions
- logging policy
- variable selection policy
- a broad application framework around adapters

Keep the package focused on adapter lookup and format-specific IO behavior.
