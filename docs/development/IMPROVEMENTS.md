# Improvement Backlog

Historical Round 2 items for `wolframdict` / `WolframAdapter` are **completed**. This file tracks only open polish work.

## Completed (Wolfram Round 2)

| # | Item | Status |
|---|------|--------|
| 1 | Float precision `.15g` → `.17g` for IEEE roundtrip | Done |
| 2 | Remove dead `_format_scientific` path | Done |
| 3 | Nested `(* *)` comment support in tokenizer | Done |
| 4 | Reject negative list indexes on nested entry paths | Done |
| 5 | Single-read path via `_read_wolfram_document_from_text` | Done |
| 6 | Parse-error / trailing-comma / missing-file tests | Done |

## Open (package-level)

None for the current alpha surface (JSON, tables, Wolfram, V2 SLHA/xSLHA).

Future work belongs on the format roadmap, not this backlog:

- New HEP formats: ROOT, HepMC, LHE, YODA, calculator cards (see `FORMAT_CATALOG.md`)
- Deeper SLHA action coverage only as Jarvis-HEP usage requires
