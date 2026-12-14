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

- [File formats](https://pengxuan-zhu-phys.github.io/Jarvis-Docs/core/io_summary/), with a section for each format:
  [JSON](https://pengxuan-zhu-phys.github.io/Jarvis-Docs/core/io_summary/#json), [CSV, TSV and DAT](https://pengxuan-zhu-phys.github.io/Jarvis-Docs/core/io_summary/#csv-tsv-and-dat),
  [Wolfram](https://pengxuan-zhu-phys.github.io/Jarvis-Docs/core/io_summary/#wolfram), [SLHA](https://pengxuan-zhu-phys.github.io/Jarvis-Docs/core/io_summary/#slha),
  [xSLHA](https://pengxuan-zhu-phys.github.io/Jarvis-Docs/core/io_summary/#xslha) and [text](https://pengxuan-zhu-phys.github.io/Jarvis-Docs/core/io_summary/#text)
- [Calculators](https://pengxuan-zhu-phys.github.io/Jarvis-Docs/core/calculator/): use the files in a task card
- [Changelog](CHANGELOG.md)

## Status

This package is in alpha development. Runtime behavior should stay small and adapter-focused so Jarvis-HEP can remain the owner of workflow semantics.
