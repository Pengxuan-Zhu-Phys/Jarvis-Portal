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

- `write_input` can replace placeholders, update SLHA block entries, or copy an upstream card (Jarvis-HEP-style `Replace` / `SLHA` / `File` actions).
- The card is parsed with `pyslha` only for structured edits (`type: SLHA` actions). A `Replace`-only or `File`-only write keeps the original text, so comments and layout survive and a template that still holds placeholders — which `pyslha` cannot parse — is written correctly.
- `File` uses `source` as a runtime-value name holding an upstream file path and loads that card as the working content. Later `Replace` / `SLHA` actions (if any) edit that content; if `File` is alone, the card is written as-is. A missing source logs a warning and leaves the current content in place.
- `read_output` can read block entries and decay widths/branching ratios.
- Adapters only perform variable-level read/write; sample save/copy/archive stays in Jarvis-HEP.

Jarvis-HEP alignment:

- Jarvis-HEP supports SLHA input actions with `type: Replace`, `type: SLHA`, and `type: File`; Portal implements all three with the same semantics.
- Jarvis-HEP currently supports SLHA output variables with `block` and `entry`.
- Jarvis-HEP owns expression evaluation and placeholder value selection before Portal writes the file.
- Jarvis-HEP V2 should load formats via `from jarvis_portal.v2 import create_entry_point_registry`.
