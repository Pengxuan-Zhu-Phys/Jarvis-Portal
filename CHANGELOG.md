# Changelog

Release history of the `Jarvis-HEP-Portal` distribution (import package
`jarvis_portal`, CLI `jportal`). The format reference is the
[File Formats](https://pengxuan-zhu-phys.github.io/Jarvis-Docs/core/io_summary/) page of the online documentation.

## 1.6.0 — 2026-12-31
### Templates and field selection

- Use `mode: typed` on a Text, JSON or YAML `Replace` action to preserve
  integer seeds and paths, or insert whole lists and mappings into structured
  documents. Set `count` for repeated placeholders. Matches use the original
  template, failed edits leave it intact, and YAML retains surrounding comments.
- Select nested JSON and YAML values with a list of keys and zero-based indices.
  Set `strict: true` on JSON output to reject malformed documents, duplicate
  keys, non-finite values and missing fields.
- SLHA now evaluates zero-valued expressions. An expression without an
  `IOContext.evaluate_expression` callback raises an error.

### Generator metadata and event files

- Read MadGraph and Pythia settings with `MG5RunCard` and `Pythia8Card`.
  `MG5Banner` distinguishes requested events from generated events and
  reports the integrated weight in pb.
- Stream plain or gzip-compressed LHE and HepMC ASCII 2 and 3 files. LHE
  exposes event counts, subprocess cross sections and combined uncertainties.
  HepMC reports counts and weight statistics. Use `weight_name` to select
  one weight when several are present.

### Command line

- `jportal` now runs cards and lists manuals with the same V2 formats as
  `Jarvis portal`. The top-level Python registry retains its V1 formats.
- Use `jportal man` to see which formats support input and output.
  `jportal man FORMAT --json` returns the manual and applicable IO schemas.
  Help, manuals and file execution accept `--json` before or after the command.
  Plain file execution still prints the observable dictionary directly.
- Unknown commands, missing cards, invalid input and unknown manual topics
  now exit with code 2. Runtime failures exit with code 1. JSON errors include
  a message and a suggested command. Use `--debug` for a traceback.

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
