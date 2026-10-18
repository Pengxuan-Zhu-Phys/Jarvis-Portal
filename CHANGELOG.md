# Changelog

Release history of the `Jarvis-HEP-Portal` distribution (import package
`jarvis_portal`, CLI `jportal`). Developer documentation lives in
[Jarvis-Books `Docs/Jarvis-Portal/`](https://github.com/Pengxuan-Zhu-Phys/Jarvis-Books/blob/main/Docs/Jarvis-Portal/README.md).

## Unreleased

- Validate the completed DAT table before writing: reject empty cells and
  incomplete rows, columns or headers without changing an existing file or
  creating a new destination. Later Dump actions may fill earlier gaps;
  no implicit zero or other placeholder is inserted. CSV/TSV behavior is unchanged.
- Print the official `Jarvis-HEP-Portal` distribution name with `-v` /
  `--version`, including through `Jarvis portal`; support `--json` version output.

## 1.5.3 — 2026-10-18

- Exclude maintainer release helpers, local configuration, credentials, and
  generated files from distribution archives.

- `./jptrel X.Y.Z` now completes PyPI upload, local editable install, Git tag,
  and GitHub release. `--dry` checks inputs without changing the checkout.
- Documentation moved to Jarvis-Books; the repository keeps only `README.md`,
  `CHANGELOG.md` and the example READMEs under `examples/`. The source
  distribution no longer ships `docs/` or `CONTRIBUTING.md`.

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
