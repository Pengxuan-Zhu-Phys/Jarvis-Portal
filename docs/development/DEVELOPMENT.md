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

## Optional Extras

Jarvis-Portal keeps HEP format dependencies optional so the built-in adapters and registry layers can be used without heavier format packages. JSON, CSV, TSV, DAT, and Wolfram are registered and exposed to Jarvis-HEP with no optional dependencies; SLHA and xSLHA remain hidden until their behavior is tested.

Available extras:

```bash
python -m pip install -e ".[slha]"
python -m pip install -e ".[xslha]"
python -m pip install -e ".[all]"
```

For full local development:

```bash
python -m pip install -e ".[dev,all]"
```

## Working Without Optional HEP Dependencies

Optional adapter code imports its dependencies only when used directly:

- `SLHAAdapter` requires `pyslha` and raises an installation hint if it is missing.
- `XSLHAAdapter` requires `xslha` and raises an installation hint if it is missing.

You can run the registry and all built-in adapter tests with only:

```bash
python -m pip install -e ".[dev]"
python -m pytest
```

Do not make optional HEP packages required for importing `jarvis_portal` or constructing the default registry.

## Running Tests

Run all tests:

```bash
python -m pytest
```

Run one test file:

```bash
python -m pytest tests/test_json_adapter.py
```

Run one test:

```bash
python -m pytest tests/test_registry.py::test_default_registry_contains_builtin_formats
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
python -m pip install -e ".[dev,all]"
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

Jarvis-Portal owns format-specific behavior, adapter registration and lookup, JSON nested entry behavior, and future format-specific HEP IO logic. Untested format code must not be registered or exposed to Jarvis-HEP.
