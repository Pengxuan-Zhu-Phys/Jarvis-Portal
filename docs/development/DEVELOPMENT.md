# Development

Jarvis-Portal is a small Python package with source code under `src/jarvis_portal` and tests under `tests`.

## Python Versions

`pyproject.toml` requires Python `>=3.10`.

The CI matrix currently runs:

- Python 3.10
- Python 3.11
- Python 3.12
- Python 3.13

Use one of those versions for local development.

## Local Setup

From the repository root:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
```

Install the package in editable mode with development tools:

```bash
python -m pip install -e ".[dev]"
```

This installs the package plus the current development tools declared in `pyproject.toml`: `pytest`, `ruff`, `build`, and `twine`.

Core runtime dependencies (`PyYAML`, `rich`, `pyslha`, `xslha`) are installed with the package. No separate HEP extras are required for SLHA/xSLHA.

## Dependencies And Extras

Core dependencies (always installed):

- `PyYAML` — YAML used by the CLI, examples, and manual card resources
- `rich` — panel/table rendering for `jportal -h` and `jportal man`
- `pyslha` — SLHA adapter
- `xslha` — xSLHA adapter

Development extra:

```bash
python -m pip install -e ".[dev]"
```

Legacy empty extras (no-op aliases for older install lines):

```bash
python -m pip install -e ".[slha]"   # no-op; pyslha is a core dep
python -m pip install -e ".[xslha]"  # no-op; xslha is a core dep
python -m pip install -e ".[all]"    # no-op
```

Prefer `pip install -e ".[dev]"` for day-to-day work.

## Product Surfaces During Development

| Surface | Import | Formats on default registry |
|---------|--------|-----------------------------|
| **V1** (top-level) | `from jarvis_portal import create_default_registry` | JSON, CSV, TSV, DAT, Wolfram, Text (input) |
| **V2** | `from jarvis_portal.v2 import create_default_registry` | above + SLHA, xSLHA |

When testing HEP formats, import from `jarvis_portal.v2`. Top-level factories stay on the historical V1 surface for Jarvis-HEP V1 compatibility.

## Running Tests

Run all tests:

```bash
python -m pytest
```

The full suite (including SLHA registry and adapter tests) runs with `.[dev]` only, because `pyslha` and `xslha` are core dependencies.

Run one test file:

```bash
python -m pytest tests/test_json_adapter.py
```

Run one test:

```bash
python -m pytest tests/test_registry.py::test_v2_default_registry_includes_slha_and_xslha
```

## Linting

Run Ruff if installed:

```bash
ruff check .
```

CI installs the `dev` extra and runs Ruff. If Ruff is not installed locally, install `.[dev]` or leave linting to CI.

## Building

Build source and wheel distributions:

```bash
python -m build
```

The build output is written to `dist/`.

Check built distributions before release:

```bash
twine check dist/*
```

## Common Commands

```bash
python -m pip install -e ".[dev]"
jportal -v
jportal file
jportal man
jportal man json
python -m pytest
ruff check .
python -m build
twine check dist/*
```

## CLI

The package installs a small command line tool:

```bash
jportal file
```

`jportal file` is the only supported business CLI shape. It prints the observable dictionary itself as JSON. Utility exceptions are `jportal man`, `jportal man <format>`, `-h/--help`, and `-v/--version`. Do not add other CLI options or alternate modes without an explicit design decision.

The CLI is intentionally narrow. It does not parse full Jarvis-HEP workflow cards, expand runtime markers, evaluate expressions, or run calculators.

## Jarvis-HEP Integration Boundary

Jarvis-Portal is intended to be called by Jarvis-HEP and other Jarvis runtime components, but it should not grow Jarvis-HEP runtime responsibilities.

Jarvis-HEP owns YAML IO block parsing, runtime path markers, expression evaluation, sample context construction, save/copy/archive policy, logging integration, IO manager integration, and deciding which variables are read or written.

Jarvis-Portal owns format-specific behavior, adapter registration and lookup, nested entry behavior for JSON/Wolfram, table IO, and SLHA/xSLHA format logic on the V2 surface. Untested format code must not be added to a surface's `EXPOSED_FORMATS` or default builtins until tests and examples exist.
