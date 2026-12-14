# TSV Format

TSV is a tabular Jarvis-Portal format with both input and output support.

Supported directions:

- `input`
- `output`

Dependencies: none beyond the Python standard library.

Behavior:

- Identical to CSV except fields are separated by tabs.
- `write_input` reads an existing TSV file or starts from an empty table.
- TSV input writes use Jarvis-HEP-compatible `actions` with `type: Dump`.
- Each input variable writes a single cell: `column` (mandatory) + `row` (default 0).
- `read_output` reads values by column name, optionally narrowed to a specific row.
- When `row` is omitted, the entire column is returned as a list.
- Auto-unpack: a single-element column list is returned as a scalar.
- Missing data causes the variable to be omitted from observables entirely.
- Input variables with `expression` return their evaluated observable `name: value` items.
- SAMPLE `save` policy is owned by Jarvis-HEP; Portal adapters only read/write variables.

Spec-level options:

- `header: true` (default) — first row contains column names.
- `header: false` — no header; use `columns: [...]` to assign names.

See [CSV, TSV and DAT](https://pengxuan-zhu-phys.github.io/Jarvis-Docs/core/io_summary/#csv-tsv-and-dat) for all options.
