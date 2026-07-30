# Wolfram Format Usage

Jarvis-Portal's Wolfram adapter reads and writes Wolfram Language Association documents (`.wl`). The YAML shape matches JSON: dotted `entry` paths select nested keys, with the extra ability to index lists of associations (`Channels.0.BR`).

Both methods return the flat observable dictionary. Plain input variables are written to the file and are not observables. Input variables with `expression` contribute evaluated `name: value` items when `IOContext.evaluate_expression` is set. SAMPLE `save` policy is owned by Jarvis-HEP, not Portal.

## Jarvis-HEP YAML Shape

Compact `jportal` / adapter-spec shape:

```yaml
observables:
  HiggsMass: 125.25
  BR_bb: 0.58

input:
  - name: params
    path: "input.wl"
    type: Wolfram
    save: false
    actions:
      - type: Dump
        variables:
          - { name: "HiggsMass", entry: "SMParameters.HiggsMass" }
          - { name: "BR_bb", expression: "BR_bb", entry: "BranchingFractions.bb" }

output:
  - name: observables
    path: "output.wl"
    type: Wolfram
    save: false
    variables:
      - { name: "LinearEntropy" }
      - { name: "BRSum", entry: "BranchingFractionSum" }
      - { name: "BR_bb", entry: "Channels.0.BR" }
```

Inside a full Jarvis-HEP calculator card, the same file specs live under `execution.input` / `execution.output` with `type: Wolfram`.

## WL Syntax Supported By `wolframdict`

| WL | Python |
|----|--------|
| `<\| "key" -> value \|>` | `dict` |
| `{ item, ... }` | `list` |
| `"string"` | `str` |
| `123`, `123.45` | `int` / `float` |
| `2.5*^-6` | `float` (Mathematica scientific) |
| `True` / `False` / `Null` | `bool` / `None` |
| `(* comment *)` | ignored (nested comments supported) |
| trailing commas | accepted in associations and lists |
| unknown identifiers (e.g. `Infinity`) | kept as strings |

Float serialization uses 17 significant digits (IEEE 754 double roundtrip). Magnitudes outside `[1e-3, 1e6]` use `*^` scientific notation.

## Input Writes

Only `actions` with `type: Dump` are applied (same as JSON).

Each dumped variable supports:

- `name`: parameter name and default top-level key
- `entry`: optional dotted path, including non-negative list indexes
- `expression`: optional; requires `IOContext.evaluate_expression`

Missing values without `expression` are written as `"MISSING_VALUE"`.

**List indexes:** only non-negative indexes are allowed on write. Numeric path segments
create Lists as needed (for example, `Channels.0.BR` creates `"Channels" -> {<|"BR"
-> ...|>}`). `Channels.-1.BR` raises `ValueError`.

## Output Reads

- `name`: observable key
- `entry`: optional dotted path; numeric segments index lists when the current value is a list
- missing paths / out-of-range / **negative** list indexes are omitted from observables
- missing or malformed files produce an empty observable dictionary (logged via
  `IOContext.logger` when present)

## Python Usage

```python
from jarvis_portal import IOContext, create_default_registry, wolframdict

registry = create_default_registry()
adapter = registry.get("Wolfram", "input")

observables = await adapter.write_input(
    IOContext(),
    {
        "path": "input.wl",
        "actions": [
            {
                "type": "Dump",
                "variables": [
                    {"name": "alpha"},
                    {"name": "mass", "entry": "SMParameters.HiggsMass"},
                ],
            }
        ],
    },
    {"alpha": 0.118, "mass": 125.25},
)

# Direct Association helper (json-like API)
text = wolframdict.dumps({"x": 1.0, "items": [1, 2]}, indent=2)
payload = wolframdict.loads(text)
```

## Product Surface

Wolfram is registered on **both** V1 and V2 default surfaces and listed in both `EXPOSED_FORMATS` allow-lists.

## CLI

```bash
jportal man wolfram
jportal examples/formats/wolfram/adapter-spec.yaml
```

## Save Copies

YAML may declare `save: true` / `save: false`. **Portal does not perform SAMPLE copies.** Jarvis-HEP owns SAMPLE landing after each Portal R/W call.

## Examples And Tests

- Examples: `examples/formats/wolfram/`
- Tests: `tests/test_wolframdict.py`, `tests/test_wolfram_adapter.py`
