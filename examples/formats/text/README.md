# Text Format

`Text` is an input-only format registered on both V1 and V2 Portal surfaces.
It does not parse a structured file format.

Its `Replace` action substitutes each variable's `placeholder` with a
scientific-notation float. A variable has `name` and `placeholder`, plus an
optional `expression`. Jarvis-HEP evaluates the expression and passes the
result through `IOContext.evaluate_expression`; Portal does not parse it.

Its `File` action uses `source` as a runtime-value name. The corresponding
value must be an upstream file path. Portal copies that file byte-for-byte to
the input path, creates the destination directory if needed, and treats the
action as terminal.

See `jarvis-hep.yaml` for the workflow shape and `adapter-spec.yaml` for a
direct Portal call.
