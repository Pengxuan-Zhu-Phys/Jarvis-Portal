from __future__ import annotations

import ast
import json
import math
import operator
import shutil
import sys
from collections.abc import Mapping, Sequence
from functools import cache
from importlib.resources import files
from io import StringIO
from pathlib import Path
from typing import Any

import yaml
from rich.console import Console, Group
from rich.panel import Panel
from rich.rule import Rule
from rich.syntax import Syntax
from rich.table import Table
from rich.text import Text

from jarvis_portal import IOContext, __version__
from jarvis_portal.v1 import create_default_registry as _v1_create_default_registry

DIM = "\033[2m"
RESET = "\033[0m"
CDOT = "·"

# Default product surface for the standalone ``jportal`` binary is V1.
# Callers (e.g. ``Jarvis2 portal``) may inject a V2 factory instead.
RegistryFactory = Any


def _default_registry_factory():
    return _v1_create_default_registry()


_HELP_PRIMARY_COLUMN_WIDTH = 24
_HELP_ALIAS_COLUMN_WIDTH = 6
_FORMAT_DESCRIPTIONS = {
    "csv": "comma-separated tabular data",
    "dat": "whitespace-separated tabular data",
    "json": "structured JSON with nested entries",
    "text": "placeholder-based plain-text input files",
    "tsv": "tab-separated tabular data",
    "wolfram": "Wolfram Language associations",
    "slha": "SLHA blocks and decay tables",
    "xslha": "extended SLHA output via xslha",
}


def _help_panel(
    title: str,
    rows: Sequence[tuple[str, str, str]],
    *,
    width: int,
    primary_style: str = "bold cyan",
) -> Panel:
    table = Table(
        show_header=False,
        expand=True,
        box=None,
        pad_edge=False,
        padding=(0, 1),
    )
    table.add_column(width=_HELP_PRIMARY_COLUMN_WIDTH, no_wrap=True, style=primary_style)
    table.add_column(width=_HELP_ALIAS_COLUMN_WIDTH, no_wrap=True, style="bold cyan")
    table.add_column(ratio=1, overflow="fold")
    for primary, alias, description in rows:
        table.add_row(Text(primary), Text(alias), Text(description))
    return Panel(
        table,
        title=Text(title, style="bold magenta"),
        title_align="left",
        border_style="dim",
        width=width,
    )


def _format_help_rows(registry: Any, direction: str) -> list[tuple[str, str, str]]:
    rows = []
    for name in registry.available_formats(direction):
        description = _FORMAT_DESCRIPTIONS.get(
            str(name).casefold(), "registered Jarvis-Portal IO format"
        )
        rows.append((str(name), "", description))
    return rows


def _render_help_page(
    *,
    prog: str,
    command: str | None = None,
    registry_factory: RegistryFactory | None = None,
) -> str:
    """Render the CLI help using the fixed-column Rich layout shared by Jarvis CLIs."""
    buffer = StringIO()
    terminal_width = max(80, shutil.get_terminal_size().columns)
    console = Console(
        file=buffer,
        width=terminal_width,
        force_terminal=sys.stdout.isatty(),
        color_system="standard" if sys.stdout.isatty() else None,
        highlight=False,
    )
    if command == "man":
        usage = f"{prog} man [FORMAT]"
        command_rows = [("FORMAT", "", "show the manual for a format")]
        option_rows = [("--help", "-h", "show this help message and exit")]
        heading = "Manual command"
    else:
        usage = f"{prog} file\n{prog} man\n{prog} -h\n{prog} -v"
        command_rows = [
            ("file", "", "run a YAML file and print observables"),
            ("man", "", "show the manual; use man for format topics"),
        ]
        option_rows = [
            ("--help", "-h", "show this help message and exit"),
            ("--version", "-v", "print Jarvis-Portal version and exit"),
        ]
        heading = "Jarvis-Portal"
        registry = (registry_factory or _default_registry_factory)()
        input_rows = _format_help_rows(registry, "input")
        output_rows = _format_help_rows(registry, "output")

    usage_text = Text("Usage:\n", style="yellow")
    usage_text.append(usage, style="bold yellow")
    console.print(
        Panel(
            usage_text,
            title=Text(heading, style="bold magenta"),
            title_align="left",
            border_style="dim",
            width=terminal_width,
        )
    )
    console.print(
        _help_panel(
            "Commands" if command is None else "Arguments",
            command_rows,
            width=terminal_width,
            primary_style="bold yellow" if command else "bold cyan",
        )
    )
    if command is None:
        console.print(_help_panel("Input formats", input_rows, width=terminal_width))
        console.print(_help_panel("Output formats", output_rows, width=terminal_width))
    console.print(_help_panel("Options", option_rows, width=terminal_width))
    return buffer.getvalue()


def render_help(
    *,
    prog: str = "jportal",
    registry_factory: RegistryFactory | None = None,
) -> str:
    return _render_help_page(prog=prog, registry_factory=registry_factory)


def render_man_help(*, prog: str = "jportal") -> str:
    return _render_help_page(prog=prog, command="man")


def _print_usage_error(message: str, *, prog: str = "jportal") -> int:
    print(f"{prog}: error: {message}", file=sys.stderr)
    print(
        f"usage: {prog} file | {prog} man | {prog} -h | {prog} -v",
        file=sys.stderr,
    )
    return 2


def load_yaml_dict(path: str | Path) -> dict[str, Any]:
    input_path = Path(path).expanduser()
    if not input_path.exists():
        raise FileNotFoundError(f"YAML file not found: {input_path}")
    if not input_path.is_file():
        raise IsADirectoryError(f"YAML path is not a file: {input_path}")

    with input_path.open("r", encoding="utf-8") as handle:
        payload = yaml.safe_load(handle)

    if payload is None:
        return {}
    if not isinstance(payload, dict):
        raise TypeError("YAML top-level document must be a mapping so jportal can return a dict.")
    return payload


def render_observables(observables: dict[str, Any]) -> str:
    return json.dumps(observables, ensure_ascii=False, indent=2)


def evaluate_runtime_expression(expression: str, values: Mapping[str, Any]) -> Any:
    names = {"Pi": math.pi, "pi": math.pi, "PI": math.pi, **dict(values)}
    node = ast.parse(expression, mode="eval")
    return _eval_expression_node(node.body, names)


def _eval_expression_node(node: ast.AST, names: Mapping[str, Any]) -> Any:
    binary_ops = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.Pow: operator.pow,
        ast.Mod: operator.mod,
    }
    unary_ops = {
        ast.UAdd: operator.pos,
        ast.USub: operator.neg,
    }

    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.Name):
        if node.id not in names:
            raise ValueError(f"Unknown expression symbol: {node.id}")
        return names[node.id]
    if isinstance(node, ast.BinOp) and type(node.op) in binary_ops:
        return binary_ops[type(node.op)](
            _eval_expression_node(node.left, names),
            _eval_expression_node(node.right, names),
        )
    if isinstance(node, ast.UnaryOp) and type(node.op) in unary_ops:
        return unary_ops[type(node.op)](_eval_expression_node(node.operand, names))
    raise ValueError(f"Unsupported expression syntax: {ast.unparse(node)}")


def _cdots(count: int, *, dim: bool) -> str:
    marker = CDOT * count
    if dim:
        return f"{DIM}{marker}{RESET}"
    return marker


def _render_manual_text(
    topic: str | None = None,
    *,
    dim_markers: bool = False,
    registry_factory: RegistryFactory | None = None,
    prog: str = "jportal",
) -> str:
    factory = registry_factory or _default_registry_factory
    if topic is None:
        registry = factory()
        inputs = registry.available_formats("input")
        outputs = registry.available_formats("output")
        # Manual topics for formats that have dedicated write-ups below.
        known_topics = ["csv", "dat", "json", "text", "tsv", "wolfram", "slha", "xslha"]
        topics = [
            name.casefold()
            for name in sorted(set(inputs) | set(outputs), key=str.lower)
            if name.casefold() in known_topics
        ]
        # Always list known topics that have manuals even if not registered.
        for name in known_topics:
            if name not in topics and name in {"csv", "dat", "json", "text", "tsv", "wolfram"}:
                topics.append(name)
        topics = sorted(set(topics))
        topic_lines = [f"  {name}" for name in topics]
        usage_topic_lines = [f"  {prog} man {name}" for name in topics]
        return "\n".join(
            [
                "Jarvis-Portal manual",
                "",
                "Supported formats:",
                f"  input: {', '.join(inputs)}",
                f"  output: {', '.join(outputs)}",
                "",
                "Format manuals:",
                *topic_lines,
                "",
                "Usage:",
                f"  {prog} file",
                f"  {prog} man",
                *usage_topic_lines,
                f"  {prog} -h",
                f"  {prog} -v",
            ]
        )

    normalized = str(topic).strip().casefold()
    if normalized == "json":
        d1 = _cdots(1, dim=dim_markers)
        d2 = _cdots(2, dim=dim_markers)
        d4 = _cdots(4, dim=dim_markers)
        d6 = _cdots(6, dim=dim_markers)
        d8 = _cdots(8, dim=dim_markers)
        d10 = _cdots(10, dim=dim_markers)
        return "\n".join(
            [
                "JSON format manual",
                "",
                "YAML shape:",
                "  ┌─ YAML ─────────────────────────────",
                "  │ observables:",
                f"  │ {d2}x: 1.0",
                f"  │ {d2}y: 2.0",
                "  │",
                "  │ input:",
                f"  │ {d2}- name: params",
                f"  │ {d4}path: input.json",
                f"  │ {d4}type: JSON",
                f"  │ {d4}actions:",
                f"  │ {d6}- type: Dump",
                f"  │ {d8}variables:",
                f"  │ {d10}- {{ name: \"xx\", expression: \"x * Pi\" }}",
                f"  │ {d10}- {{ name: \"yy\", expression: \"y * Pi\" }}",
                (
                    f"  │ {d10}- {{ name: \"cx\", expression: \"(x + y) * Pi\", "
                    'entry: "test.config.x" }'
                ),
                "  │",
                "  │ output:",
                f"  │ {d2}- name: observables",
                f"  │ {d4}path: output.json",
                f"  │ {d4}type: JSON",
                f"  │ {d4}variables:",
                f"  │ {d6}- {{ name: \"z\" }}",
                f"  │ {d6}- {{ name: \"likelihood\", entry: \"fit.loglike\" }}",
                "  └───────────────────────────────────",
                "",
                "Note:",
                f"  {d1} means one indentation space. Replace {d1} with spaces before use.",
                "  Top-level observables supplies runtime values for input expressions.",
                "",
                "Observables contract:",
                "  Returns the flat observable dictionary directly.",
                "  Output variables contribute name: value items.",
                "  Plain input variables are written to files and do not become observables.",
                "  Expression input variables return their evaluated name: value items.",
                "  SAMPLE save policy is owned by Jarvis-HEP, not Portal.",
                "",
                "Screen output:",
                "  {",
                '    "xx": 3.141592653589793,',
                '    "yy": 6.283185307179586,',
                '    "cx": 9.42477796076938,',
                '    "z": 42.0,',
                '    "likelihood": -1.25',
                "  }",
            ]
        )

    if normalized in {"csv", "tsv", "dat"}:
        return _render_table_manual(normalized, dim_markers=dim_markers)

    if normalized in {"slha", "xslha"}:
        return _render_slha_manual(normalized, dim_markers=dim_markers)

    if normalized == "text":
        return _render_text_manual(dim_markers=dim_markers)

    if normalized == "wolfram":
        d1 = _cdots(1, dim=dim_markers)
        d2 = _cdots(2, dim=dim_markers)
        d4 = _cdots(4, dim=dim_markers)
        d6 = _cdots(6, dim=dim_markers)
        d8 = _cdots(8, dim=dim_markers)
        d10 = _cdots(10, dim=dim_markers)
        return "\n".join(
            [
                "Wolfram format manual",
                "",
                "File type: Wolfram Language Association (.wl)",
                "",
                "YAML shape:",
                "  ┌─ YAML ─────────────────────────────",
                "  │ observables:",
                f"  │ {d2}x: 1.0",
                f"  │ {d2}y: 2.0",
                "  │",
                "  │ input:",
                f"  │ {d2}- name: params",
                f"  │ {d4}path: input.wl",
                f"  │ {d4}type: Wolfram",
                f"  │ {d4}actions:",
                f"  │ {d6}- type: Dump",
                f"  │ {d8}variables:",
                f"  │ {d10}- {{ name: \"xx\", expression: \"x * Pi\" }}",
                f"  │ {d10}- {{ name: \"mass\", entry: \"SMParameters.HiggsMass\" }}",
                (
                    f"  │ {d10}- {{ name: \"bb\", expression: \"x / y\", "
                    'entry: "BranchingFractions.bb" }'
                ),
                "  │",
                "  │ output:",
                f"  │ {d2}- name: observables",
                f"  │ {d4}path: output.wl",
                f"  │ {d4}type: Wolfram",
                f"  │ {d4}variables:",
                f"  │ {d6}- {{ name: \"entropy\", entry: \"LinearEntropy\" }}",
                f"  │ {d6}- {{ name: \"BR_bb\", entry: \"Channels.0.BR\" }}",
                "  └───────────────────────────────────",
                "",
                "Note:",
                f"  {d1} means one indentation space. Replace {d1} with spaces before use.",
                "  Wolfram entries use the same dotted paths as JSON.",
                "  Numeric path parts index lists only when the current value is a list.",
                "",
                "Observables contract:",
                "  Returns the flat observable dictionary directly.",
                "  Missing output entries return null in the printed JSON.",
                "  Input variables with expression return their evaluated name: value items.",
                "  SAMPLE save policy is owned by Jarvis-HEP, not Portal.",
            ]
        )

    raise ValueError(f"Unknown manual topic: {topic}")


def _manual_console(*, dim_markers: bool = False) -> Console:
    force_terminal = sys.stdout.isatty() or dim_markers
    return Console(
        file=StringIO(),
        width=max(80, shutil.get_terminal_size().columns),
        force_terminal=force_terminal,
        color_system="standard" if force_terminal else None,
        highlight=False,
    )


def _manual_panel(console: Console, *, title: str, body: str) -> None:
    body_text = Text.from_ansi(body) if "\033[" in body else Text(body)
    console.print(
        Panel(
            body_text,
            title=Text(title, style="bold magenta"),
            title_align="left",
            border_style="dim",
            width=console.width,
        )
    )


def _manual_topics(registry: Any) -> list[str]:
    known_topics = ["csv", "dat", "json", "text", "tsv", "wolfram", "slha", "xslha"]
    topics = [
        name.casefold()
        for name in sorted(
            set(registry.available_formats("input"))
            | set(registry.available_formats("output")),
            key=str.lower,
        )
        if name.casefold() in known_topics
    ]
    for name in known_topics:
        if name not in topics and name in {"csv", "dat", "json", "text", "tsv", "wolfram"}:
            topics.append(name)
    return sorted(set(topics))


def _render_manual_index(
    *,
    registry_factory: RegistryFactory,
    prog: str,
) -> str:
    registry = registry_factory()
    inputs = registry.available_formats("input")
    outputs = registry.available_formats("output")
    topics = _manual_topics(registry)
    console = _manual_console()
    overview = "\n".join(
        [
            "Supported formats:",
            f"  input: {', '.join(inputs)}",
            f"  output: {', '.join(outputs)}",
        ]
    )
    _manual_panel(console, title="Jarvis-Portal manual", body=overview)
    console.print(
        _help_panel("Input formats", _format_help_rows(registry, "input"), width=console.width)
    )
    console.print(
        _help_panel("Output formats", _format_help_rows(registry, "output"), width=console.width)
    )
    console.print(
        _help_panel(
            "Format manuals",
            [(name, "", "format-specific input/output guidance") for name in topics],
            width=console.width,
        )
    )
    usage_rows = [
        ("file", "", "run a YAML file and print observables"),
        ("man", "", "show this manual or a format manual"),
        ("-h", "", "show help and exit"),
        ("-v", "", "print the version and exit"),
    ]
    usage_help_rows = [
        (f"{prog} {name}", "", description) for name, _, description in usage_rows
    ]
    console.print(_help_panel("Usage", usage_help_rows, width=console.width))
    return console.file.getvalue()


def _manual_card(console: Console, *, title: str, body: Any) -> None:
    console.print(
        Panel(
            body,
            title=Text(title, style="bold magenta"),
            title_align="left",
            border_style="dim",
            width=console.width,
        )
    )


def _manual_code(code: str, lexer: str, *, show_indent_markers: bool = False) -> Syntax | Text:
    code = code.strip()
    syntax = Syntax(code, lexer, theme="ansi_dark", word_wrap=True)
    if not show_indent_markers or lexer != "yaml":
        return syntax

    highlighted = syntax.highlight(code)
    characters = list(highlighted.plain)
    marker_ranges = []
    offset = 0
    for line in highlighted.plain.splitlines(keepends=True):
        indent = len(line) - len(line.lstrip(" "))
        if indent:
            characters[offset : offset + indent] = CDOT * indent
            marker_ranges.append((offset, offset + indent))
        offset += len(line)
    marked = Text(
        "".join(characters),
        style=highlighted.style,
        justify=highlighted.justify,
        overflow=highlighted.overflow,
        no_wrap=highlighted.no_wrap,
        end=highlighted.end,
        tab_size=highlighted.tab_size,
        spans=highlighted.spans.copy(),
    )
    for start, end in marker_ranges:
        marked.stylize("dim", start, end)
    return marked


def _manual_section(console: Console, title: str) -> None:
    """Print a first-level manual section heading."""
    console.print(Rule(Text(title, style="bold magenta"), style="dim"))


def _manual_notes_card(console: Console, notes: list[str]) -> None:
    """Print notes within their input or output section."""
    _manual_card(console, title="Notes", body=Text("\n".join(f"• {note}" for note in notes)))


def _manual_yaml_cards(yaml_text: str) -> list[tuple[str, str]]:
    """Split a format spec into direction-specific YAML cards."""
    lines = yaml_text.strip().splitlines()
    input_start = next((i for i, line in enumerate(lines) if line == "input:"), None)
    output_start = next((i for i, line in enumerate(lines) if line == "output:"), None)
    cards: list[tuple[str, str]] = []
    if input_start is not None:
        input_end = output_start if output_start is not None else len(lines)
        cards.append(("input", "\n".join(lines[input_start:input_end])))
    if output_start is not None:
        cards.append(("output", "\n".join(lines[output_start:])))
    return cards


def _manual_transition_card(
    console: Console,
    *,
    title: str,
    before: str,
    after: str,
    lexer: str,
) -> None:
    _manual_card(
        console,
        title=title,
        body=Group(
            Text("Before execution", style="bold yellow"),
            _manual_code(before, lexer),
            Text("After execution", style="bold green"),
            _manual_code(after, lexer),
        ),
    )


def _manual_output_card(
    console: Console,
    *,
    title: str,
    file_slice: str,
    lexer: str,
) -> None:
    _manual_card(
        console,
        title=title,
        body=Group(
            Text("File slice", style="bold yellow"),
            _manual_code(file_slice, lexer),
        ),
    )


def _table_manual_cards(topic: str) -> dict[str, Any]:
    separator = {"csv": ",", "tsv": "\t", "dat": " "}[topic]
    lexer = "csv" if topic in {"csv", "tsv"} else "text"
    input_before = f"mass{separator}coupling\n0.0{separator}0.0"
    input_after = f"mass{separator}coupling\n125.0{separator}0.314159"
    output_slice = (
        f"chi2{separator}mass{separator}fit_loglike\n"
        f"1.50{separator}125.0{separator}-0.75"
    )
    return {
        "title": f"{topic.upper()} format manual",
        "summary": f"{_FORMAT_DESCRIPTIONS[topic]}; supports input and output.",
        "input_observables": "{'x': 1.0}",
        "yaml": f"""
input:
  - name: params
    path: input.{topic}
    type: {topic.upper()}
    header: true
    actions:
      - type: Dump
        variables:
          - {{ name: mass, expression: "x * 125", column: mass }}
output:
  - name: fit
    path: output.{topic}
    type: {topic.upper()}
    header: true
    variables:
      - {{ name: chi2, row: 0 }}
      - {{ name: best_mass, column: mass, row: 0 }}
""",
        "input_title": f"Input file slice · input.{topic}",
        "input_before": input_before,
        "input_after": input_after,
        "output_title": f"Output file slice · output.{topic}",
        "output_slice": output_slice,
        "observables": "{'chi2': 1.5, 'best_mass': 125.0}",
        "lexer": lexer,
        "input_notes": [
            "Input variables name their destination column explicitly.",
        ],
        "output_notes": [
            "Output column defaults to the variable name when omitted.",
            "Omitting row reads the whole column; missing rows are omitted.",
        ],
    }


def _legacy_manual_cards(topic: str) -> dict[str, Any] | None:
    if topic in {"csv", "tsv", "dat"}:
        return _table_manual_cards(topic)
    cards = {
        "json": {
            "title": "JSON format manual",
            "summary": (
                "EggBox runtime JSON input with expression writes and a z observable output."
            ),
            "input_observables": "{'x': 4.996712554230134, 'y': 4.27025708285245}",
            "yaml": """
input:
  - name: inpjson
    path: "&J/calculators/runtime/program/EggBox/@PackID/input.json"
    type: JSON
    actions:
      - type: Dump
        variables:
          - { name: xx, expression: "x * Pi" }
          - { name: yy, expression: "y * Pi" }
          - { name: cx, expression: "(x + y) * Pi", entry: "test.config.x" }
    save: true
output:
  - name: oupjson
    path: "&J/calculators/runtime/program/EggBox/@PackID/output.json"
    type: JSON
    save: true
    variables:
      - { name: z }
""",
            "input_title": "Input file slice · input.json",
            "input_before": '{\n    "xx":   10,\n    "yy":   10\n}',
            "input_after": (
                "{\n"
                '    "xx": 15.69763545246928,\n'
                '    "yy": 13.415408280429038,\n'
                '    "test": {\n'
                '        "config": {\n'
                '            "x": 29.113043732898323\n'
                "        }\n"
                "    }\n"
                "}"
            ),
            "output_title": "Output file slice · output.json",
            "output_slice": '{"z": 32.54961969261009, "Time": 0.9536228317331004}',
            "observables": "{'z': 32.54961969261009}",
            "lexer": "json",
            "input_notes": [
                "Example uses the EggBox JSON IO paired with the Bridson Operas workflow.",
                "Dump evaluates x/y expressions and creates the nested test.config.x entry.",
            ],
            "output_notes": ["Only z is read; Time remains an unconfigured JSON field."],
        },
        "wolfram": {
            "title": "Wolfram format manual",
            "summary": "Wolfram Language Associations with dotted paths and list indexes.",
            "input_observables": "{'x': 1.0}",
            "yaml": """
input:
  - name: params
    path: input.wl
    type: Wolfram
    actions:
      - type: Dump
        variables:
          - { name: mass, expression: "x * 125", entry: "SMParameters.HiggsMass" }
output:
  - name: result
    path: output.wl
    type: Wolfram
    variables:
      - { name: BR_bb, entry: "Channels.0.BR" }
""",
            "input_title": "Input file slice · input.wl",
            "input_before": '<|"SMParameters" -> <||>|>',
            "input_after": '<|"SMParameters" -> <|"HiggsMass" -> 125.0|>|>',
            "output_title": "Output file slice · output.wl",
            "output_slice": '<|"Channels" -> {<|"BR" -> 0.58|>}|>',
            "observables": "{'BR_bb': 0.58}",
            "lexer": "mathematica",
            "input_notes": [
                "Dotted paths traverse Associations; numeric parts index lists.",
            ],
            "output_notes": [
                "Dotted paths traverse Associations; numeric parts index lists.",
                "Missing output entries are emitted as null.",
            ],
        },
        "text": {
            "title": "Text format manual",
            "summary": "Input-only placeholder replacement and whole-file copy actions.",
            "input_observables": "{'HiggsMass': 125.0}",
            "yaml": """
input:
  - name: hdecay_input
    path: hdecay.in
    type: Text
    actions:
      - type: Replace
        variables:
          - { name: HiggsMass, placeholder: ">>>HIGGS_MASS<<<" }
      - type: File
        source: upstream_output
""",
            "input_title": "Input file slice · hdecay.in",
            "input_before": "MASS = >>>HIGGS_MASS<<<",
            "input_after": "MASS = 1.250000E+02",
            "lexer": "text",
            "input_notes": [
                "Replace formats numeric values using scientific notation.",
                "Actions run in order; File is terminal and copies source byte-for-byte.",
            ],
        },
        "slha": {
            "title": "SLHA format manual",
            "summary": (
                "Common exchange format for SUSY model inputs, spectra/couplings, and decay tables."
            ),
            "input_observables": "{'M1': -649.810526}",
            "yaml": """
input:
  - name: flexip
    path: "&J/calculators/flexiblesusy/@PackID/model_files/lowMSSM/LesHouches.in.lowMSSM_HinoLLP"
    type: SLHA
    actions:
      - type: Replace
        variables:
          - { name: M1, placeholder: ">>>>>M1<<<<<" }
          - { name: M2, placeholder: ">>>>>M2<<<<<", expression: "2000" }
          - { name: Mu, placeholder: ">>>>>Mu<<<<<", expression: "100" }
          - { name: Tb, placeholder: ">>>>>Tb<<<<<", expression: "7" }
          - { name: BMu, placeholder: ">>>>>BMu<<<<<", expression: "5.0E+05 * 14/(1 + 49)" }
    save: true
  - name: sdecayip
    path: "&J/calculators/sdecay/@PackID/flexiblesusy_spectrum.in"
    type: SLHA
    actions:
      - type: File
        source: flexop
    save: false
output:
  - name: flexop
    path: "&J/calculators/flexiblesusy/@PackID/model_files/lowMSSM/LesHouches.out.lowMSSM"
    type: SLHA
    save: true
    variables:
      - { name: mN1, block: MASS, entry: 1000022 }
      - { name: mN2, block: MASS, entry: 1000023 }
      - { name: mN3, block: MASS, entry: 1000025 }
      - { name: mN4, block: MASS, entry: 1000035 }
      - { name: mC1, block: MASS, entry: 1000024 }
      - { name: mC2, block: MASS, entry: 1000037 }
      - { name: mh1, block: MASS, entry: 25 }
  - name: sdecay_output
    path: "&J/calculators/sdecay/@PackID/susyhit_slha.out"
    type: SLHA
    save: true
    variables:
      - { name: WC1, block: DECAY, entry: 1000024 }
      - { name: WN2, block: DECAY, entry: 1000023 }
      - { name: BRN22N1a, block: DECAY, entry: [1000023, 1000022, 22] }
""",
            "input_title": "Input file slice · LesHouches.in.lowMSSM_HinoLLP",
            "input_before": (
                "Block MINPAR                 # Input parameters\n"
                "    3   >>>>>Tb<<<<<         # TanBeta\n"
                "Block HMIXIN\n"
                "     1     >>>>>Mu<<<<<      # Mu\n"
                "   101     >>>>>BMu<<<<<     # BMu, tree-level MA ~= 1 TeV\n"
                "Block MSOFTIN\n"
                "     1     >>>>>M1<<<<<      # MassB\n"
                "     2     >>>>>M2<<<<<      # MassWB"
            ),
            "input_after": (
                "Block MINPAR                 # Input parameters\n"
                "    3   7.00000000E+00         # TanBeta\n"
                "Block HMIXIN\n"
                "     1     1.00000000E+02      # Mu\n"
                "   101     1.40000000E+05     # BMu, tree-level MA ~= 1 TeV\n"
                "Block MSOFTIN\n"
                "     1     -6.49810526E+02      # MassB\n"
                "     2     2.00000000E+03      # MassWB"
            ),
            "output_cards": [
                {
                    "title": "File slice · LesHouches.out.lowMSSM",
                    "file_slice": (
                        "Block MASS\n"
                        "   1000024     1.03082310E+02   # Cha(1)\n"
                        "   1000037     2.07060693E+03   # Cha(2)\n"
                        "        25     1.11766676E+02   # hh(1)\n"
                        "   1000022     1.03502650E+02   # Chi(1)\n"
                        "   1000023    -1.03549311E+02   # Chi(2)\n"
                        "   1000025    -6.47181797E+02   # Chi(3)\n"
                        "   1000035     2.07043974E+03   # Chi(4)"
                    ),
                },
                {
                    "title": "File slice · susyhit_slha.out",
                    "file_slice": (
                        "DECAY   1000024     0.00000000E+00   # chargino1+ decays\n"
                        "DECAY   1000023     2.78107992E-14   # neutralino2 decays\n"
                        "     5.39016778E-03    2     1000022        22"
                        "   # BR(~chi_20 -> ~chi_10 gam)"
                    ),
                },
            ],
            "output_observables": (
                "{'mN1': 103.50265, 'mN2': -103.549311, 'mN3': -647.181797,\n"
                " 'mN4': 2070.43974, 'mC1': 103.08231, 'mC2': 2070.60693,\n"
                " 'mh1': 111.766676, 'WC1': 0.0, 'WN2': 2.78107992e-14,\n"
                " 'BRN22N1a': 0.00539016778}"
            ),
            "lexer": "text",
            "input_notes": [
                "Example migrated from HinoLLP Grid_MSSM1D_FlexibleSUSY.yaml.",
                (
                    "Input parameters are organized in named blocks such as MINPAR, HMIXIN, "
                    "and MSOFTIN."
                ),
                "FlexibleSUSY replaces lowMSSM card placeholders; SDECAY copies flexop.",
            ],
            "output_notes": [
                (
                    "MASS blocks provide spectrum entries; DECAY tables provide widths and "
                    "branching ratios."
                ),
                "MASS observables come from FlexibleSUSY; DECAY observables come from SDECAY.",
                "SLHA support is provided by the core pyslha dependency.",
            ],
        },
        "xslha": {
            "title": "xSLHA format manual",
            "summary": "Output-only extended SLHA spectrum and decay read-back through xslha.",
            "yaml": """
output:
  - name: spectrum
    path: spectrum.xslha
    type: xSLHA
    variables:
      - { name: mH, block: MASS, entry: 25 }
""",
            "output_title": "Output file slice · spectrum.xslha",
            "output_slice": "BLOCK MASS\n  25   1.250000E+02   # h0",
            "observables": "{'mH': 125.0}",
            "lexer": "text",
            "output_notes": [
                "xSLHA is output-only on the Portal surface.",
                "xSLHA support is provided by the core xslha dependency.",
            ],
        },
    }
    return cards.get(topic)


@cache
def _manual_cards(topic: str) -> dict[str, Any] | None:
    """Load a declarative format-manual card from package resources."""
    try:
        resource = files("jarvis_portal.manual_cards").joinpath(f"{topic}.yaml")
        card = yaml.safe_load(resource.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    if not isinstance(card, dict):
        raise TypeError(f"Manual card '{topic}' must contain a mapping.")
    return card


def _render_manual_topic(*, topic: str, raw: str, dim_markers: bool) -> str:
    cards = _manual_cards(topic)
    if cards is None:
        lines = raw.splitlines()
        title = lines[0] if lines else "Jarvis-Portal manual"
        console = _manual_console(dim_markers=dim_markers)
        _manual_panel(console, title=title, body="\n".join(lines[1:]).lstrip("\n"))
        return console.file.getvalue()

    console = _manual_console(dim_markers=dim_markers)
    _manual_panel(console, title=cards["title"], body=cards["summary"])
    yaml_cards = dict(_manual_yaml_cards(cards["yaml"]))
    if "input" in yaml_cards:
        console.print()
        _manual_section(console, "Input")
    if "input_observables" in cards:
        _manual_card(
            console,
            title="Observables",
            body=_manual_code(cards["input_observables"], "python"),
        )
    if "input" in yaml_cards:
        _manual_card(
            console,
            title="YAML card",
            body=_manual_code(
                yaml_cards["input"], "yaml", show_indent_markers=dim_markers
            ),
        )
    if "input_before" in cards:
        _manual_transition_card(
            console,
            title=cards["input_title"].replace("Input file", "File", 1),
            before=cards["input_before"],
            after=cards["input_after"],
            lexer=cards["lexer"],
        )
    if cards.get("input_notes"):
        _manual_notes_card(console, cards["input_notes"])
    if "output" in yaml_cards:
        console.print()
        _manual_section(console, "Output")
        _manual_card(
            console,
            title="YAML card",
            body=_manual_code(
                yaml_cards["output"], "yaml", show_indent_markers=dim_markers
            ),
        )
    for output_card in cards.get("output_cards", []):
        _manual_output_card(
            console,
            title=output_card["title"],
            file_slice=output_card["file_slice"],
            lexer=cards["lexer"],
        )
    if "output_slice" in cards:
        _manual_output_card(
            console,
            title=cards["output_title"].replace("Output file", "File", 1),
            file_slice=cards["output_slice"],
            lexer=cards["lexer"],
        )
    output_observables = cards.get("output_observables", cards.get("observables"))
    if output_observables is not None:
        _manual_card(
            console,
            title="Output observables",
            body=_manual_code(output_observables, "python"),
        )
    if cards.get("output_notes"):
        _manual_notes_card(console, cards["output_notes"])
    return console.file.getvalue()


def render_manual(
    topic: str | None = None,
    *,
    dim_markers: bool = False,
    registry_factory: RegistryFactory | None = None,
    prog: str = "jportal",
) -> str:
    factory = registry_factory or _default_registry_factory
    if topic is None:
        return _render_manual_index(registry_factory=factory, prog=prog)
    normalized = str(topic).strip().casefold()
    if _manual_cards(normalized) is not None:
        return _render_manual_topic(topic=normalized, raw="", dim_markers=dim_markers)
    raw = _render_manual_text(
        topic,
        dim_markers=dim_markers,
        registry_factory=factory,
        prog=prog,
    )
    return _render_manual_topic(
        topic=normalized,
        raw=raw,
        dim_markers=dim_markers,
    )


def _render_text_manual(*, dim_markers: bool = False) -> str:
    d1 = _cdots(1, dim=dim_markers)
    d2 = _cdots(2, dim=dim_markers)
    d4 = _cdots(4, dim=dim_markers)
    d6 = _cdots(6, dim=dim_markers)
    d8 = _cdots(8, dim=dim_markers)
    d10 = _cdots(10, dim=dim_markers)
    return "\n".join(
        [
            "Text format manual",
            "",
            "Direction: input only (plain-text placeholder or whole-file replacement).",
            "",
            "YAML shape:",
            "  ┌─ YAML ─────────────────────────────",
            "  │ input:",
            f"  │ {d2}- name: hdecay_input",
            f"  │ {d4}path: hdecay.in",
            f"  │ {d4}type: Text",
            f"  │ {d4}actions:",
            f"  │ {d6}- type: Replace",
            f"  │ {d8}variables:",
            (
                f"  │ {d10}- {{ name: \"HiggsMass\", "
                'placeholder: ">>>HIGGS_MASS<<<" }'
            ),
            (
                f"  │ {d10}- {{ name: \"CharmMass\", "
                'placeholder: ">>>CHARM_MASS<<<", expression: "0.986" }'
            ),
            f"  │ {d6}- type: File",
            f"  │ {d8}source: upstream_output",
            "  └───────────────────────────────────",
            "",
            f"Note: {d1} means one indentation space.",
            "  Replace values are formatted as scientific-notation floats.",
            "  Jarvis-HEP evaluates expression and supplies the resulting value.",
            "  File copies the runtime path stored under source byte-for-byte.",
        ]
    )


def _render_slha_manual(topic: str, *, dim_markers: bool = False) -> str:
    d1 = _cdots(1, dim=dim_markers)
    d2 = _cdots(2, dim=dim_markers)
    d4 = _cdots(4, dim=dim_markers)
    d6 = _cdots(6, dim=dim_markers)
    d8 = _cdots(8, dim=dim_markers)
    d10 = _cdots(10, dim=dim_markers)
    if topic == "xslha":
        return "\n".join(
            [
                "xSLHA format manual",
                "",
                "Direction: output only (spectrum / decay read-back).",
                "Dependency: xslha (core dependency of Jarvis-HEP-Portal).",
                "",
                "YAML shape:",
                "  ┌─ YAML ─────────────────────────────",
                "  │ output:",
                f"  │ {d2}- name: spectrum",
                f"  │ {d4}path: spectrum.xslha",
                f"  │ {d4}type: xSLHA",
                f"  │ {d4}variables:",
                f"  │ {d6}- {{ name: \"mH\", block: \"MASS\", entry: 25 }}",
                "  └───────────────────────────────────",
                "",
                f"Note: {d1} means one indentation space.",
            ]
        )
    return "\n".join(
        [
            "SLHA format manual",
            "",
            "Direction: input + output (pyslha).",
            "Dependency: pyslha (core dependency of Jarvis-HEP-Portal).",
            "",
            "YAML shape:",
            "  ┌─ YAML ─────────────────────────────",
            "  │ observables:",
            f"  │ {d2}mH: 125.0",
            "  │",
            "  │ input:",
            f"  │ {d2}- name: card",
            f"  │ {d4}path: input.slha",
            f"  │ {d4}type: SLHA",
            f"  │ {d4}actions:",
            f"  │ {d6}- type: SLHA",
            f"  │ {d8}variables:",
            f"  │ {d10}- {{ name: \"mH\", block: \"MASS\", entry: 25 }}",
            "  │",
            "  │ output:",
            f"  │ {d2}- name: spectrum",
            f"  │ {d4}path: output.slha",
            f"  │ {d4}type: SLHA",
            f"  │ {d4}variables:",
            f"  │ {d6}- {{ name: \"mH\", block: \"MASS\", entry: 25 }}",
            "  └───────────────────────────────────",
            "",
            f"Note: {d1} means one indentation space.",
            "  The SLHA action writes block entries from observables or explicit value.",
        ]
    )


def _render_table_manual(topic: str, *, dim_markers: bool = False) -> str:
    format_name = topic.upper()
    extension = topic
    separator = {
        "csv": "comma-separated",
        "tsv": "tab-separated",
        "dat": "whitespace-separated",
    }[topic]
    header_value = "false" if topic == "dat" else "true"
    input_columns_line = 'columns: [mass, coupling, config]' if topic == "dat" else None
    output_columns_line = 'columns: [chi2, mass, fit_loglike]' if topic == "dat" else None
    comment_line = 'comment: "#"' if topic == "dat" else None

    d1 = _cdots(1, dim=dim_markers)
    d2 = _cdots(2, dim=dim_markers)
    d4 = _cdots(4, dim=dim_markers)
    d6 = _cdots(6, dim=dim_markers)
    d8 = _cdots(8, dim=dim_markers)
    d10 = _cdots(10, dim=dim_markers)
    input_extra = []
    output_extra = []
    if input_columns_line is not None:
        input_extra.append(f"  │ {d4}{input_columns_line}")
    if output_columns_line is not None:
        output_extra.append(f"  │ {d4}{output_columns_line}")
    if comment_line is not None:
        input_extra.append(f"  │ {d4}{comment_line}")
        output_extra.append(f"  │ {d4}{comment_line}")

    return "\n".join(
        [
            f"{format_name} format manual",
            "",
            f"Table type: {separator}",
            "",
            "YAML shape:",
            "  ┌─ YAML ─────────────────────────────",
            "  │ observables:",
            f"  │ {d2}x: 1.0",
            f"  │ {d2}y: 2.0",
            "  │",
            "  │ input:",
            f"  │ {d2}- name: params",
            f"  │ {d4}path: input.{extension}",
            f"  │ {d4}type: {format_name}",
            f"  │ {d4}header: {header_value}",
            *(input_extra if topic == "dat" else []),
            f"  │ {d4}actions:",
            f"  │ {d6}- type: Dump",
            f"  │ {d8}variables:",
            f"  │ {d10}- {{ name: \"var_mass\", expression: \"x * Pi\", column: \"mass\" }}",
            (
                f"  │ {d10}- {{ name: \"var_config\", expression: \"(x + y) * Pi\", "
                'column: "config" }'
            ),
            "  │",
            "  │ output:",
            f"  │ {d2}- name: observables",
            f"  │ {d4}path: output.{extension}",
            f"  │ {d4}type: {format_name}",
            f"  │ {d4}header: {header_value}",
            *(output_extra if topic == "dat" else []),
            f"  │ {d4}variables:",
            f"  │ {d6}- {{ name: \"chi2\", row: 0 }}",
            f"  │ {d6}- {{ name: \"best_mass\", column: \"mass\", row: 0 }}",
            f"  │ {d6}- {{ name: \"loglike\", column: \"fit_loglike\" }}",
            "  └───────────────────────────────────",
            "",
            "Note:",
            f"  {d1} means one indentation space. Replace {d1} with spaces before use.",
            "  Input variables must specify column explicitly; name is only an identifier.",
            "  Output column defaults to name when column is omitted.",
            "  Omitting row reads the whole column; one-cell columns are returned as scalars.",
            "  Missing output columns or rows are omitted from the observable dictionary.",
        ]
    )


def _merge_observables(target: dict[str, Any], source: dict[str, Any]) -> None:
    for name, value in source.items():
        if name in target:
            raise ValueError(f"Duplicate observable name: {name}")
        target[name] = value


async def run_adapter_spec(
    payload: dict[str, Any],
    *,
    project_root: Path,
    runtime_values: Mapping[str, Any] | None = None,
    registry_factory: RegistryFactory | None = None,
) -> dict[str, Any]:
    factory = registry_factory or _default_registry_factory
    registry = factory()
    values = dict(runtime_values or {})
    context = IOContext(
        project_root=str(project_root.resolve()),
        evaluate_expression=evaluate_runtime_expression,
        runtime_values=values,
    )
    observables: dict[str, Any] = {}
    has_specs = False

    for write_spec in _spec_list(payload, "input"):
        has_specs = True
        adapter = registry.get(write_spec["type"], "input")
        _merge_observables(observables, await adapter.write_input(context, write_spec, values))

    for read_spec in _spec_list(payload, "output"):
        has_specs = True
        adapter = registry.get(read_spec["type"], "output")
        _merge_observables(observables, await adapter.read_output(context, read_spec))

    if not has_specs:
        raise ValueError("YAML must contain input or output.")
    return observables


def run_adapter_spec_sync(
    payload: dict[str, Any],
    *,
    project_root: Path,
    runtime_values: Mapping[str, Any] | None = None,
    registry_factory: RegistryFactory | None = None,
) -> dict[str, Any]:
    import asyncio

    return asyncio.run(
        run_adapter_spec(
            payload,
            project_root=project_root,
            runtime_values=runtime_values,
            registry_factory=registry_factory,
        )
    )


def payload_to_observables(
    payload: dict[str, Any],
    *,
    project_root: Path,
    registry_factory: RegistryFactory | None = None,
) -> dict[str, Any]:
    if "input" in payload or "output" in payload:
        return run_adapter_spec_sync(
            payload,
            project_root=project_root,
            runtime_values=_runtime_observables(payload),
            registry_factory=registry_factory,
        )
    jarvis_hep_io = extract_jarvis_hep_io(payload)
    if jarvis_hep_io is not None:
        return run_adapter_spec_sync(
            jarvis_hep_io,
            project_root=project_root,
            runtime_values=_runtime_observables(payload),
            registry_factory=registry_factory,
        )
    if "observables" in payload:
        observables = payload["observables"]
        if not isinstance(observables, dict):
            raise TypeError("observables must be a mapping.")
        return observables
    raise ValueError("YAML must contain observables, input, or output.")


def _runtime_observables(payload: dict[str, Any]) -> dict[str, Any]:
    observables = payload.get("observables")
    if observables is None:
        return {}
    if not isinstance(observables, dict):
        raise TypeError("observables must be a mapping.")
    return observables


def _spec_list(payload: dict[str, Any], key: str) -> list[dict[str, Any]]:
    value = payload.get(key)
    if value is None:
        return []
    if not isinstance(value, list):
        raise TypeError(f"{key} must be a list of Jarvis-HEP file specs.")
    for item in value:
        if not isinstance(item, dict):
            raise TypeError(f"{key} items must be mappings.")
    return value


def extract_jarvis_hep_io(payload: dict[str, Any]) -> dict[str, list[dict[str, Any]]] | None:
    calculators = payload.get("Calculators")
    if not isinstance(calculators, dict):
        return None
    modules = calculators.get("Modules")
    if not isinstance(modules, list):
        return None

    collected: dict[str, list[dict[str, Any]]] = {"input": [], "output": []}
    for module in modules:
        if not isinstance(module, dict):
            continue
        execution = module.get("execution")
        if not isinstance(execution, dict):
            continue
        collected["input"].extend(_spec_list(execution, "input"))
        collected["output"].extend(_spec_list(execution, "output"))

    if collected["input"] or collected["output"]:
        return collected
    return None


def main(
    argv: Sequence[str] | None = None,
    *,
    registry_factory: RegistryFactory | None = None,
    prog: str = "jportal",
) -> int:
    """CLI entry used by ``jportal`` and by ``Jarvis2 portal`` (injected factory/prog)."""
    args = list(sys.argv[1:] if argv is None else argv)
    factory = registry_factory or _default_registry_factory
    label = str(prog or "jportal")

    if args in (["-h"], ["--help"]):
        print(render_help(prog=label, registry_factory=factory))
        return 0

    if args in (["-v"], ["--version"]):
        print(f"Jarvis-Portal {__version__}")
        return 0

    if not args:
        return _print_usage_error("the following arguments are required: file", prog=label)

    if args[0].startswith("-"):
        return _print_usage_error(f"unrecognized arguments: {' '.join(args)}", prog=label)

    try:
        if args[0] == "man":
            if len(args) == 2 and args[1] in {"-h", "--help"}:
                print(render_man_help(prog=label), end="")
                return 0
            if len(args) > 2:
                return _print_usage_error(
                    f"unexpected argument: {' '.join(args[2:])}", prog=label
                )
            print(
                render_manual(
                    args[1] if len(args) == 2 else None,
                    dim_markers=sys.stdout.isatty(),
                    registry_factory=factory,
                    prog=label,
                )
            )
            return 0

        if len(args) > 1:
            return _print_usage_error(
                f"unexpected argument: {' '.join(args[1:])}", prog=label
            )

        target = args[0]
        payload = load_yaml_dict(target)
        observables = payload_to_observables(
            payload,
            project_root=Path(target).expanduser().parent,
            registry_factory=factory,
        )
        print(render_observables(observables))
    except Exception as exc:
        print(f"[{label}] {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
