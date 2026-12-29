# Changelog

Release history of the `Jarvis-HEP-Portal` distribution (import package
`jarvis_portal`, CLI `jportal`). The format reference is the
[File Formats](https://pengxuan-zhu-phys.github.io/Jarvis-Docs/core/io_summary/) page of the online documentation.

## Unreleased

- Text, JSON and YAML inputs support opt-in typed `Replace`. Bindings are
  matched against the original file with explicit counts. Text preserves
  integer seeds and paths. JSON and YAML accept whole lists and mappings.
  YAML retains surrounding comments. Failed replacements leave the file intact.
- JSON and YAML outputs support path segments for keys and list indices.
  JSON also offers strict reads for required outputs.
- The V2 registry exposes MG5RunCard, Pythia8Card and MG5Banner metadata,
  plus streaming LHE and HepMC ASCII event summaries, including gzip files.
  HepMC nominal-weight summaries support explicit selection by weight name.
- SLHA input now evaluates zero-valued expressions and reports a missing
  expression evaluator instead of silently using a different input value.

## 1.5.6 — 2026-12-13
- The `SLHA` input action accepts spectrum-generator input cards without a
  `MASS` block and matches block names case-insensitively. Editing one entry
  preserves other entries, comments, decays and running-parameter scales.
  `WriteBlock` can replace one block on a scale grid when `scale` matches it uniquely.
- `ConvertToSLHA1` preserves running spectrum blocks at distinct scales.
  A rounded real sfermion rotation is accepted when both printed rows admit
  one orthogonal matrix within their last decimal places. An explicit
  non-MSSM particle-content switch is rejected.

- `ConvertToSLHA1` now labels first- and second-generation sfermions by their
  dominant chirality even below 99% purity. It keeps both eigenstate masses.
  Their mixing angles are omitted in SLHA1.

## 1.5.5 — 2026-12-13
- Query the installed adapter with `registry.schema_for(format_name, direction)` to get its calculator IO schema. All eight built-in formats supply rules and examples.

## 1.5.4 — 2026-12-12
### Added

- Use `WriteBlock` to create or replace a complete SLHA block with a scalar,
  indexed entries, or matrix entries. Replacing a block preserves its existing
  `Q` scale unless you supply `scale`.
- Use `ConvertToSLHA1` with `model: MSSM` to convert a real, R-parity-, CP- and
  flavour-conserving MSSM spectrum from SLHA2 to SLHA1. The conversion preserves
  signed neutralino masses and writes the stop, sbottom and stau mixing matrices.

### Changed

- `jportal -v` and `jportal --version` now report the distribution name
  `Jarvis-HEP-Portal`. Use the new `-V` alias for the same output or add
  `--json` to read the name and version in a script.

### Fixed

- A leading SLHA `File` action can now load an upstream spectrum when the
  destination does not exist. Subsequent actions edit that spectrum in order.
- DAT writes now raise `ValueError` before creating or overwriting the file
  if the final table has an empty cell or a missing column name in its header.
  If your workflow builds a table across multiple `Dump` actions, fill every
  gap by the last action. Supply an explicit zero wherever zero is intended.

## 1.5.3 — 2026-10-18

### Documentation

- Find the user guides and format reference in
  the [online documentation](https://pengxuan-zhu-phys.github.io/Jarvis-Docs/core/io_summary/).
  Usage examples remain available under `examples/`.

## 1.5.2 — 2026-08-11

- JSON input: when the target file does not exist yet, Portal logs a warning
  and writes a new document instead of logging an error. Reading a missing
  JSON output file is still an error.

## 1.5.1 — 2026-08-10

- SLHA input: `File` no longer ends the action list. It loads the upstream card
  as the working content, and later `Replace` / `SLHA` actions edit it before
  the write. The Portal-only `operations` list is removed; use the Jarvis-HEP
  style `Replace` / `SLHA` / `File` actions.

## Earlier releases

See the [PyPI release history](https://pypi.org/project/Jarvis-HEP-Portal/#history).
