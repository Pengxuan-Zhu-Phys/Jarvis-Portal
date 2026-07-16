# xSLHA Format

xSLHA is a Jarvis-Portal **output-only** format. It is registered on the **V2** product surface (`jarvis_portal.v2`), not on the historical V1 / top-level default registry.

Supported directions:

- `output`

Dependency:

`xslha` is a **core** dependency of `Jarvis-HEP-Portal`. A normal install is enough:

```bash
pip install Jarvis-HEP-Portal
```

Legacy install tags such as `Jarvis-HEP-Portal[xslha]` remain as empty aliases for older install lines.

Sample files:

- `output.xslha` — tiny hand-written card for docs and lightweight checks
- `SPheno.spc.GM@SPhenoGM` — full SPhenoSARAH Georgi-Machacek spectrum (blocks, tree-level `DECAY`, and `DECAY1L`); used by the adapter test suite

Behavior:

- `read_output` reads xSLHA blocks, decay widths, decay branching ratios, and one-loop decay values where supported by the `xslha` package.
- Complex values represented by the parser as two-element lists are returned as `Re[name]` and `Im[name]`.
- `write_input` is intentionally unsupported.
- Adapters only perform variable-level read; sample save/copy/archive stays in Jarvis-HEP.

Jarvis-HEP alignment:

- Jarvis-HEP currently uses xSLHA for output reads with `block` and `entry` variables.
- Jarvis-HEP owns path resolution, saving policy, and variable selection.
- Jarvis-HEP V2 should load formats via `from jarvis_portal.v2 import create_entry_point_registry`.
