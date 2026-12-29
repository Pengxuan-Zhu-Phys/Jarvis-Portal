# YAML IO

Read YAML values and replace complete scalar placeholders in a private template.

The V2 adapter spec uses paths relative to this directory. Use a fresh copy for template edits.

Use one UTF-8 document with unique string keys. Typed Replace changes value nodes and keeps comments. For output, use dotted paths or a sequence of keys and indices. Anchors and explicit tags are unsupported. No additional dependency is required.
