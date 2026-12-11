# Jarvis-Portal

Jarvis-Portal is the standalone IO adapter and registry package for the Jarvis ecosystem.

It provides format-specific read/write behavior for scientific file formats used by Jarvis-HEP and related tools.

**Versioned product surfaces** (adapters are shared; interface factories are not):

| Surface | Import | Default formats |
|---------|--------|-----------------|
| **V1** (top-level / `jarvis_portal.v1`) | `from jarvis_portal import create_entry_point_registry` | JSON, CSV, TSV, DAT, Wolfram, Text (input) |
| **V2** | `from jarvis_portal.v2 import create_entry_point_registry` | above **+ SLHA, xSLHA** |

Shared IO implementations live under `jarvis_portal.adapters`. Do not call V1 factory
functions from V2 code (or vice versa).

Jarvis-Portal is intended to serve YAML-driven Jarvis workflows through Jarvis-HEP. It does not own Jarvis-HEP YAML parsing or runtime workflow semantics.

## Scope

Jarvis-Portal owns:

- format adapter registration and lookup
- JSON and Wolfram nested entry reads/writes
- CSV, TSV, and DAT table reads/writes. DAT requires a complete table after all
  `Dump` actions: unfilled cells raise an error before writing, preserving the
  existing file. No implicit zeros are inserted; later actions may fill gaps.
- plain-text input placeholder replacement and upstream-file copying
- future adapters for ROOT, HepMC, LHE, YODA, SPheno, MadGraph cards, and related HEP formats

Jarvis-HEP owns:

- YAML IO block parsing
- runtime path markers such as `&J`, `@PackID`, `@SampleID`, and `@Sdir`
- expression evaluation
- sample/runtime context
- save/copy/archive policy
- logger and IO manager integration
- deciding which variables are written or read
- plain file copy/save helpers that do not require format parsing

## Quick Install

```bash
pip install Jarvis-HEP-Portal
```

Core dependencies include **PyYAML**, **rich**, **pyslha**, and **xslha** (no optional extras
needed for SLHA/xSLHA). Legacy install tags `[slha]` / `[xslha]` / `[all]` remain as empty aliases.

## Development

```bash
python -m pip install -e ".[dev]"
python -m pytest
ruff check .
python -m build
```

## Basic Usage

CLI:

```bash
jportal file
jportal man
jportal man json
jportal -h
jportal -v
```

`jportal file` prints the observable dictionary as JSON. Use `jportal man` or
`jportal man <format>` for format documentation and `-h/--help` for command help.
`-v`, `-V` and `--version` print the distribution name and version. Add
`--json` to read the version in a script.

Python:

```python
from jarvis_portal import IOContext, create_default_registry

registry = create_default_registry()
adapter = registry.get("JSON", "input")

def evaluate_expression(expression, values):
    if expression == "x * 2":
        return values["x"] * 2
    raise ValueError(expression)

context = IOContext(evaluate_expression=evaluate_expression)
observables = await adapter.write_input(
    context,
    {
        "name": "params",
        "path": "input.json",
        "type": "JSON",
        "actions": [
            {
                "type": "Dump",
                "variables": [
                    {"name": "nested", "entry": "config.value", "expression": "x * 2"},
                ],
            },
        ],
    },
    {"x": 1.0},
)
```

JSON adapter calls return the observable dictionary itself. For JSON input, plain dumped variables are written to the file; expression variables and saved file specs may contribute observables, matching Jarvis-HEP.

## Documentation

- [Docs index](https://github.com/Pengxuan-Zhu-Phys/Jarvis-Books/blob/main/Docs/Jarvis-Portal/README.md)
- [Changelog](CHANGELOG.md)
- [Development](https://github.com/Pengxuan-Zhu-Phys/Jarvis-Books/blob/main/Docs/Jarvis-Portal/development/DEVELOPMENT.md)
- [CLI](https://github.com/Pengxuan-Zhu-Phys/Jarvis-Books/blob/main/Docs/Jarvis-Portal/development/CLI.md)
- [Architecture](https://github.com/Pengxuan-Zhu-Phys/Jarvis-Books/blob/main/Docs/Jarvis-Portal/design/ARCHITECTURE.md)
- [Adapter authoring](https://github.com/Pengxuan-Zhu-Phys/Jarvis-Books/blob/main/Docs/Jarvis-Portal/development/ADAPTER_AUTHORING.md)
- [Format catalog](https://github.com/Pengxuan-Zhu-Phys/Jarvis-Books/blob/main/Docs/Jarvis-Portal/development/FORMAT_CATALOG.md)
- [JSON format usage](https://github.com/Pengxuan-Zhu-Phys/Jarvis-Books/blob/main/Docs/Jarvis-Portal/development/JSON_FORMAT.md)
- [Table formats usage (CSV/TSV/DAT)](https://github.com/Pengxuan-Zhu-Phys/Jarvis-Books/blob/main/Docs/Jarvis-Portal/development/TABLE_FORMATS.md)
- [Wolfram format usage](https://github.com/Pengxuan-Zhu-Phys/Jarvis-Books/blob/main/Docs/Jarvis-Portal/development/WOLFRAM_FORMAT.md)
- [Testing](https://github.com/Pengxuan-Zhu-Phys/Jarvis-Books/blob/main/Docs/Jarvis-Portal/development/TESTING.md)
- [Release](https://github.com/Pengxuan-Zhu-Phys/Jarvis-Books/blob/main/Docs/Jarvis-Portal/release/RELEASE.md)
- [Contributing](https://github.com/Pengxuan-Zhu-Phys/Jarvis-Books/blob/main/Docs/Jarvis-Portal/CONTRIBUTING.md)

## Status

This package is in alpha development. Runtime behavior should stay small and adapter-focused so Jarvis-HEP can remain the owner of workflow semantics.

## Releasing

`jptrel` is a maintainer-local script, excluded from Git and distribution archives.

Record changes in `CHANGELOG.md`, then run from this checkout (replace the
example version with the intended release):

```bash
./jptrel 1.5.4 --dry
./jptrel 1.5.4
```

`--dry` performs read-only source and release-note checks. The normal command
requires a clean Git checkout, builds and checks the wheel and sdist, uploads
to PyPI, refreshes the local version with `python3 -m pip install -e .`, and
verifies the installed version. Only then does it commit the version, push the
`vX.Y.Z` tag, and create a GitHub release with changelog notes. Configure Twine
and `gh` authentication before publishing.
