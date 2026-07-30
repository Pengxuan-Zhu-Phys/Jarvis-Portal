# Testing

Tests live under `tests/` and use `pytest`.

Current test files cover:

- registry registration, lookup, duplicate handling, missing adapter errors, and **V1 vs V2 surface** format allow-lists
- JSON nested write/read behavior
- CSV/TSV/DAT table write/read behavior
- Wolfram adapter write/read behavior and `wolframdict` serialization
- SLHA adapter write/read (shared adapter; used by V2 surface), including the SPheno GM spectrum fixture
- xSLHA adapter output reads (blocks, `DECAY`, `DECAY1L`) on the same SPheno GM fixture
- format example directories and YAML shape checks (including `slha` / `xslha`)
- CLI YAML parsing, output rendering, version output, and error handling

## Running Tests

Run all tests:

```bash
python -m pytest
```

Core dependencies include `pyslha` and `xslha`, so the full suite (including SLHA tests) runs with `pip install -e ".[dev]"` alone.

Run a single file:

```bash
python -m pytest tests/test_json_adapter.py
```

Run a single test with `path::test_name` when needed.

## Unit Test Structure

Prefer one focused test file per adapter:

```text
tests/test_registry.py
tests/test_json_adapter.py
tests/test_table_adapters.py
tests/test_wolfram_adapter.py
tests/test_wolframdict.py
tests/test_text_adapter.py
tests/test_slha_adapter.py
tests/test_xslha_adapter.py
tests/test_format_examples.py
tests/test_cli.py
```

The SPheno Georgi-Machacek spectrum fixture lives at
`examples/formats/xslha/SPheno.spc.GM@SPhenoGM` and is shared by SLHA and xSLHA tests.

When asserting default formats, pin the surface:

- top-level / V1: `from jarvis_portal import create_default_registry`
- V2 (includes SLHA/xSLHA): `from jarvis_portal.v2 import create_default_registry`

Keep tests close to observable behavior:

- registry input and output lookup
- written file content
- returned output dictionaries
- missing dependency errors when a library is absent at call time
- invalid spec errors where the adapter owns validation

## Required Tests For Every Adapter

Every adapter should have tests for:

- registration and lookup through `IORegistry` or the relevant surface's `create_default_registry`
- a format example directory under `examples/formats/<format>/`
- valid `jarvis-hep.yaml` and `adapter-spec.yaml` example files
- at least one successful `write_input` case when the adapter supports input
- at least one successful `read_output` case when the adapter supports output
- path handling through `IOContext`
- clear behavior for missing or unsupported fields that the adapter owns
- missing dependency behavior, if the adapter lazy-imports a format library

For output-only adapters, test that `write_input` raises the documented error if the method is intentionally unsupported.

## Dependency Strategy

`pyslha` and `xslha` are **core** package dependencies. Do not skip SLHA tests with `importorskip` under normal CI.

If a future format keeps a true optional dependency, use:

```python
pytest.importorskip("optional_package")
```

and keep lightweight tests that cover the installation-hint error path when the package is missing.

Base CI installs `.[dev]`, which pulls core runtime deps via the editable install.

## Temporary Files

Use the `tmp_path` fixture for adapter file IO:

```python
def test_adapter_writes_file(tmp_path):
    path = tmp_path / "input.dat"
```

Do not write test artifacts into the repository root. Keep generated files in `tmp_path` unless a test specifically needs packaged fixture data.

## Async Adapter Testing

Adapter methods are async. Current tests call them with `asyncio.run`:

```python
import asyncio

result = asyncio.run(adapter.read_output(context, spec))
```

Keep using `asyncio.run` for simple unit tests. Add an async pytest plugin only if the test suite grows enough to justify the dependency.

## CI Expectations

The GitHub Actions CI workflow runs on pushes to `main` and on pull requests.

It currently:

- tests Python 3.10, 3.11, 3.12, and 3.13
- installs `.[dev]`
- runs `ruff check .`
- runs `python -m pytest`
- runs `python -m build`

Changes should pass the same commands locally when possible:

```bash
ruff check .
python -m pytest
python -m build
```
