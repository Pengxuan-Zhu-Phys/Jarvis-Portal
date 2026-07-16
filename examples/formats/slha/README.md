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

Behavior:

- `write_input` can replace placeholders or update SLHA block entries (Jarvis-HEP-style `Replace` / `SLHA` actions and Portal `operations`).
- `read_output` can read block entries and decay widths/branching ratios.
- Adapters only perform variable-level read/write; sample save/copy/archive stays in Jarvis-HEP.

Jarvis-HEP alignment:

- Jarvis-HEP currently supports SLHA input actions with `type: Replace`, `type: SLHA`, and `type: File`.
- Jarvis-HEP currently supports SLHA output variables with `block` and `entry`.
- Jarvis-HEP owns expression evaluation and placeholder value selection before Portal writes the file.
- Jarvis-HEP V2 should load formats via `from jarvis_portal.v2 import create_entry_point_registry`.
