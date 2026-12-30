# Jarvis-Portal

Jarvis-Portal is the standalone IO adapter and registry package for the Jarvis ecosystem.

It provides format-specific read/write behavior for scientific file formats used by Jarvis-HEP and related tools.

**Versioned product surfaces** (adapters are shared; interface factories are not):

| Surface | Import | Default formats |
|---------|--------|-----------------|
| **V1** (top-level / `jarvis_portal.v1`) | `from jarvis_portal import create_entry_point_registry` | JSON, CSV, TSV, DAT, Wolfram, Text (input) |
| **V2** | `from jarvis_portal.v2 import create_entry_point_registry` | above + SLHA, xSLHA, YAML, MG5RunCard, Pythia8Card, MG5Banner, LHE, HepMC |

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
- YAML template replacement and field selection, generator metadata and streaming event statistics

Jarvis-HEP owns:

- YAML IO block parsing
- runtime path markers such as `&J`, `@PackID`, `@SampleID`, and `@Sdir`
- expression evaluation
- sample/runtime context
- save/copy/archive policy
- logger and IO manager integration
- deciding which variables are written or read
- plain file copy/save helpers that do not require format parsing

## Typed templates and metadata

Use a private copy of the template. Add `mode: typed` to a `Replace` action to insert
a scalar into Text or a complete value into YAML or JSON. Each placeholder must
occur once unless the binding specifies a positive `count`. Only the original
template is matched. A failed edit leaves the file untouched. Use separate calls
for legacy actions such as Text File or JSON Dump.

```yaml
observables:
  files: [events.dat, shower.dat]
input:
  - name: config
    type: YAML
    path: run.yaml
    actions:
      - type: Replace
        mode: typed
        variables:
          - {name: files, placeholder: ">>>FILES<<<"}
output:
  - name: result
    type: YAML
    path: run.yaml
    variables:
      - {name: first_file, entry: [settings, files, 0]}
```

For a template containing `settings: {files: ">>>FILES<<<"}`, supply `files`
as a list of strings. YAML editing preserves comments and surrounding text.
Use one document with unique string keys and JSON-compatible values. Anchors,
explicit tags and block-scalar placeholders are rejected. JSON and YAML support
dotted keys and explicit lists of keys and indices. Set `strict: true` on JSON
outputs to reject malformed documents, duplicate keys and missing fields.

V2 includes output-only readers for generator metadata and plain or gzip event files.
LHE exposes individual subprocess rows, summed cross sections in pb and the
quadrature uncertainty for independent rows. HepMC ASCII 2 and 3 expose event
counts and named weight statistics. Set `weight_name` when several weights are
present. These readers check record structure and counts. Physics validation,
cross-file normalization and choosing a weight belong to the caller.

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

The standalone CLI and `Jarvis portal` both use the V2 formats. List their
directions and inspect a manual with its input and output schemas.

```bash
jportal -h
jportal man
jportal man yaml
jportal man hepmc --json
jportal --version
```

Save the template example above as `card.yaml`, next to a fresh `run.yaml`
containing `settings: {files: ">>>FILES<<<"}`. Then run `jportal card.yaml`.
Paths are relative to the card. The command updates the template in place
and prints `{"first_file": "events.dat"}`. Restore the template before
running the card again.

Plain file execution prints a flat observable dictionary. With `--json`,
the response includes `ok`, `command` and either `observables` or `error`.
Use `jportal man --json` for the format index. The CLI reads files and
evaluates basic arithmetic in card expressions. It does not run generators
or expand host-specific path markers.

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
