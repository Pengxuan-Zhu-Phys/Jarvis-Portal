# SLHA Format

SLHA is a Jarvis-Portal format with input and output support. It is registered on the **V2** product surface (`jarvis_portal.v2`), not on the historical V1 / top-level default registry.

Supported directions:

- `input`
- `output`

Dependency:

`pyslha` is a **core** dependency of `Jarvis-HEP-Portal`. A normal install is enough:

```bash
pip install Jarvis-HEP-Portal
```

Legacy install tags such as `Jarvis-HEP-Portal[slha]` remain as empty aliases for older install lines.

## Input actions

Actions run in YAML order. Each action receives the file content produced by the preceding action.

- `File` loads an upstream file. Its `source` is the runtime name holding the upstream file path. A leading `File` can provide content for a fresh destination. A missing source logs a warning and retains the current content.
- `Replace` substitutes numeric values for text placeholders. Using only `Replace` and `File` preserves the original layout and comments.
- `SLHA` updates individual entries in an existing block.
- `WriteBlock` writes a complete named block. It creates a missing block or replaces all entries of an existing block. The optional `scale` sets its `Q` qualifier. A replacement inherits the existing scale when `scale` is omitted.
- `ConvertToSLHA1` with `model: MSSM` projects a real, flavour-conserving MSSM spectrum to SLHA1. For each of the first two generations it labels the state with the larger left-handed component (in magnitude) L and its partner R, retaining input order in a tie. The two masses are retained and their mixing angle is omitted. It writes the third-generation mixing blocks and preserves signed neutralino masses. The projected file contains the spectrum blocks for micrOMEGAs.

### SPheno input for micrOMEGAs

Expose the CP-even Higgs mixing angle as `alphaH` from output entry `HMIX[11]`. Copy the upstream spectrum and write that value as the unindexed scalar in `BLOCK ALPHA`.

```yaml
input:
  - name: relic_input
    path: "@Sdir/relic_input.slha"
    type: SLHA
    actions:
      - {type: File, source: spectrum}
      - type: WriteBlock
        block: ALPHA
        variables:
          - {name: alphaH}
```

Use an integer `entry` for an indexed value and a list of indices for a matrix entry. Omit `entry` for a single unindexed scalar. Use `name` to read a runtime value, `value` to write a literal, or `expression` to evaluate a Jarvis expression.

### FlexibleSUSY input for micrOMEGAs

```yaml
input:
  - name: relic_input
    path: "@Sdir/relic_input.slha"
    type: SLHA
    actions:
      - {type: File, source: spectrum}
      - {type: ConvertToSLHA1, model: MSSM}
```

SoftSUSY spectra that already use SLHA1 can pass directly through `File`.

## Output

`read_output` extracts block entries, decay widths, and branching ratios.

## Jarvis-HEP integration

Jarvis-HEP supplies runtime paths, expression evaluation, and sample artifact policy. Portal performs file operations and format-specific conversions. Jarvis-HEP V2 loads the adapters through `from jarvis_portal.v2 import create_entry_point_registry`.
