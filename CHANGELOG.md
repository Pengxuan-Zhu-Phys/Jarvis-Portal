# Changelog

Release history of the `Jarvis-HEP-Portal` distribution (import package
`jarvis_portal`, CLI `jportal`). User guides and format reference are available in
[Jarvis-Books `Docs/Jarvis-Portal/`](https://github.com/Pengxuan-Zhu-Phys/Jarvis-Books/blob/main/Docs/Jarvis-Portal/README.md).

## Unreleased

### Added

- Create or replace a named SLHA block with the `WriteBlock` input action. Use it
  after `File` to prepare a new downstream input from an upstream spectrum.
- Convert a real, flavour-conserving MSSM spectrum to SLHA1 with the
  `ConvertToSLHA1` input action and `model: MSSM`.

### Fixed

- Reject DAT writes with empty cells or incomplete rows, columns or headers.
  Validation checks the final table after all Dump actions, so later actions
  may fill earlier gaps. Invalid writes preserve the existing file and do not
  create a new destination. Missing values are not filled with zero.
  CSV/TSV behavior is unchanged.

### Changed

- Display `Jarvis-HEP-Portal` with `-v`, `-V` or `--version`, including
  through `Jarvis portal`. Use `--json` for structured version output.

## 1.5.3 — 2026-10-18

### Documentation

- Find the user guides and format reference in
  [Jarvis-Books](https://github.com/Pengxuan-Zhu-Phys/Jarvis-Books/blob/main/Docs/Jarvis-Portal/README.md).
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
