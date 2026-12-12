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
- `SLHA` updates individual entries in an existing block, including on input cards without `MASS`. Block names are case-insensitive. Other entries and sections retain their text. The target block must occur once.
- `WriteBlock` writes a complete named block. It creates a missing block or replaces all entries of an existing block. The optional `scale` sets its `Q` qualifier. A replacement inherits the existing scale when `scale` is omitted. For a repeated block, supply a scale that matches exactly one occurrence.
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

The projection retains every scale of SLHA1 running parameters such as `GAUGE` and `HMIX`. If multiple `HMIX[11]` values differ, provide an explicit `ALPHA`. Mass and physical mixing blocks must identify one spectrum. SLHA1 specifies a scale grid for running parameters and case-insensitive input. [SLHA1, sections 2.5 and 3](https://arxiv.org/pdf/hep-ph/0311123)

For a printed sfermion matrix that fails the numerical orthogonality check, Portal tests whether each pair of same-generation rows could come from one real orthogonal rotation rounded to the supplied decimal places. If so, it uses a compatible rotation for the third-generation output. This recovers a representative angle at the supplied precision. The first two generations retain only their two masses and dominant-chirality assignments. Intergenerational mixing, nonzero imaginary parts beyond numerical tolerance, and explicit R-parity, CP or flavour violation remain outside the projection. [SLHA2, sections 3 and 4.1](https://arxiv.org/pdf/0801.0045)

SoftSUSY spectra that already use SLHA1 can pass directly through `File`.

## Output

`read_output` extracts block entries, decay widths, and branching ratios.

## Jarvis-HEP integration

Jarvis-HEP supplies runtime paths, expression evaluation, and sample artifact policy. Portal performs file operations and format-specific conversions. Jarvis-HEP V2 loads the adapters through `from jarvis_portal.v2 import create_entry_point_registry`.
