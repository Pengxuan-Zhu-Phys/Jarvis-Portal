from __future__ import annotations

import ast
import json
import math
import operator
import os
import shutil
import sys
import traceback
from collections.abc import Mapping, Sequence
from difflib import get_close_matches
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
from jarvis_portal.v2 import create_default_registry as _default_registry_factory

DIM = "\033[2m"
RESET = "\033[0m"
CDOT = "·"

# Standalone and forwarded commands use V2. The top-level Python API stays on V1.
RegistryFactory = Any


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
    "yaml": "typed YAML templates and field selection",
    "mg5runcard": "MadGraph run settings",
    "mg5banner": "MadGraph generation metadata",
    "pythia8card": "Pythia8 settings",
    "lhe": "Les Houches event counts and cross sections",
    "hepmc": "ASCII event counts and named weights",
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
        rows.append((str(name), "", description[0].upper() + description[1:]))
    return rows


def _render_help_page(
    *,
    prog: str,
    command: str | None = None,
    plain: bool = False,
    registry_factory: RegistryFactory | None = None,
) -> str:
    """Render the CLI help using the fixed-column Rich layout shared by Jarvis CLIs."""
    console = _manual_console(plain=plain)
    width = console.width
    if command == "man":
        console.print(Text(f"Usage: {prog} man [OPTIONS] [FORMAT]", style="bold yellow"))
        console.print("List formats or show one manual with examples.", markup=False)
        console.print(
            _help_panel(
                "Arguments",
                [
                    ("FORMAT", "", "Format name, case-insensitive."),
                ],
                width=width,
            )
        )
    else:
        console.print(Text(f"Usage: {prog} [OPTIONS] [FILE | COMMAND]", style="bold yellow"))
        console.print("Run a YAML card and print its observables.", markup=False)
        console.print(Text(f"Command help: {prog} COMMAND -h"))
        console.print(
            _help_panel(
                "Arguments",
                [
                    ("FILE", "", "YAML card with paths relative to the card."),
                ],
                width=width,
            )
        )
    options = [
        ("--json", "", "Print a structured JSON response."),
        ("--debug", "-d", "Show tracebacks on errors."),
        ("--help", "-h", "Show this message and exit."),
    ]
    if command is None:
        options.insert(0, ("--version", "-v", "Show the installed version and exit."))
    console.print(_help_panel("Options", options, width=width))
    if command is None:
        console.print(
            _help_panel(
                "Commands",
                [
                    ("man", "", "List formats or show one format manual."),
                ],
                width=width,
            )
        )
        registry = (registry_factory or _default_registry_factory)()
        for direction in ("input", "output"):
            console.print(
                _help_panel(
                    f"{direction.title()} formats",
                    _format_help_rows(registry, direction),
                    width=width,
                )
            )
    return console.file.getvalue()


def render_help(
    *,
    prog: str = "jportal",
    registry_factory: RegistryFactory | None = None,
) -> str:
    return _render_help_page(prog=prog, registry_factory=registry_factory)


def render_man_help(*, prog: str = "jportal") -> str:
    return _render_help_page(prog=prog, command="man")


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


def _manual_console(*, dim_markers: bool = False, plain: bool = False) -> Console:
    force_terminal = (
        not plain and (sys.stdout.isatty() or dim_markers) and not os.getenv("NO_COLOR")
    )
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
    supported = {
        str(name).casefold()
        for name in (
            set(registry.available_formats("input")) | set(registry.available_formats("output"))
        )
    }
    return sorted(topic for topic in supported if _manual_cards(topic) is not None)


def _render_manual_index(
    *,
    registry_factory: RegistryFactory,
    prog: str,
) -> str:
    registry = registry_factory()
    console = _manual_console()
    overview = "\n".join(
        f"{prog} {usage:<20} {note}"
        for usage, note in [
            ("man FORMAT", "Show a format and its YAML examples."),
            ("man FORMAT --json", "Read the manual and IO schemas."),
            ("FILE", "Run a card relative to its directory."),
        ]
    )
    _manual_panel(console, title="Jarvis-Portal manual", body=overview)
    directions = {
        d: {name.casefold() for name in registry.available_formats(d)} for d in ("input", "output")
    }
    table = Table(box=None, expand=True, pad_edge=False)
    table.add_column("Format", style="bold cyan", no_wrap=True)
    table.add_column("Direction", no_wrap=True)
    table.add_column("Description", ratio=1)
    for topic in _manual_topics(registry):
        direction = " + ".join(key for key, names in directions.items() if topic in names)
        description = _FORMAT_DESCRIPTIONS.get(topic, "Format manual")
        table.add_row(topic, direction, description[0].upper() + description[1:])
    _manual_card(console, title="Format manuals", body=table)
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


def _render_manual_topic(*, topic: str, dim_markers: bool) -> str:
    cards = _manual_cards(topic)
    if cards is None:
        raise ValueError(f"Unknown manual topic: {topic}")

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
            body=_manual_code(yaml_cards["input"], "yaml", show_indent_markers=dim_markers),
        )
    if "input_before" in cards:
        _manual_transition_card(
            console,
            title=cards["input_title"].replace("Input file", "File", 1),
            before=cards["input_before"],
            after=cards["input_after"],
            lexer=cards["lexer"],
        )
    if "typed_example" in cards:
        _manual_card(
            console, title="Typed template", body=_manual_code(cards["typed_example"], "yaml")
        )
    if cards.get("input_notes"):
        _manual_notes_card(console, cards["input_notes"])
    if "output" in yaml_cards:
        console.print()
        _manual_section(console, "Output")
        _manual_card(
            console,
            title="YAML card",
            body=_manual_code(yaml_cards["output"], "yaml", show_indent_markers=dim_markers),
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
    if normalized not in _manual_topics(factory()):
        raise ValueError(f"Unknown manual topic: {topic}")
    return _render_manual_topic(topic=normalized, dim_markers=dim_markers)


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


def _manual_data(registry: Any, topic: str | None) -> dict[str, Any]:
    formats = {d: registry.available_formats(d) for d in ("input", "output")}
    topics = _manual_topics(registry)
    if topic is None:
        return {"topics": topics, "formats": formats}
    key = topic.strip().casefold()
    if key not in topics:
        raise ValueError(f"Unknown manual topic: {topic}")
    schemas = {
        direction: registry.schema_for(key, direction)
        for direction, names in formats.items()
        if key in {name.casefold() for name in names}
    }
    return {"topic": key, "manual": _manual_cards(key), "schemas": schemas}


def _emit(command, **fields):
    print(
        json.dumps(
            {"ok": "error" not in fields, "command": command, **fields},
            ensure_ascii=False,
            indent=2,
            allow_nan=False,
        )
    )


def _failure(exc, *, prog, command, hint, as_json, code):
    message = str(exc) or type(exc).__name__
    if as_json:
        _emit(command, error={"type": type(exc).__name__, "message": message, "hint": hint})
    else:
        color = sys.stderr.isatty() and not os.getenv("NO_COLOR")
        console = Console(stderr=True, force_terminal=color, color_system="auto" if color else None)
        console.print(
            Panel(Text(message), title=Text(prog), title_align="left", border_style="red")
        )
        print(f"Try: {hint}", file=sys.stderr)
    return code


def main(
    argv: Sequence[str] | None = None,
    *,
    registry_factory: RegistryFactory | None = None,
    prog: str = "jportal",
) -> int:
    """Shared standalone and host entry point. Keep plain file output flat."""
    args = list(sys.argv[1:] if argv is None else argv)
    factory = registry_factory or _default_registry_factory
    as_json = "--json" in args
    debug = bool({"-d", "--debug"}.intersection(args))
    help_requested = bool({"-h", "--help"}.intersection(args))
    args = [arg for arg in args if arg not in {"--json", "-d", "--debug", "-h", "--help"}]
    manual = args[:1] == ["man"]
    command = "man" if manual else "file"
    hint = f"{prog} man" if manual else f"{prog} -h"
    try:
        if help_requested:
            command = "help"
            page = _render_help_page(
                prog=prog,
                command="man" if manual else None,
                registry_factory=factory,
                plain=as_json,
            )
            if as_json:
                _emit(command, help=page)
            else:
                print(page, end="")
            return 0
        if args and set(args) <= {"-v", "-V", "--version"}:
            if as_json:
                _emit("version", name="Jarvis-HEP-Portal", version=__version__)
            else:
                print(f"Jarvis-HEP-Portal {__version__}")
            return 0
        if not args:
            raise ValueError("Expected a YAML file or command.")
        for arg in args:
            if arg.startswith("-"):
                raise ValueError(f"Unknown option: {arg}")
        if manual:
            if len(args) > 2:
                raise ValueError(f"Unexpected argument: {args[2]}")
            topic = args[1] if len(args) == 2 else None
            if topic:
                choices = _manual_topics(factory())
                matches = get_close_matches(topic.casefold(), choices, n=1)
                if matches:
                    hint = f"{prog} man {matches[0]}"
            if as_json:
                _emit(command, **_manual_data(factory(), topic))
            else:
                print(
                    render_manual(
                        topic, dim_markers=sys.stdout.isatty(), registry_factory=factory, prog=prog
                    ),
                    end="",
                )
            return 0

        target = Path(args[0]).expanduser()
        if not target.exists() and "/" not in args[0] and "." not in args[0]:
            if get_close_matches(args[0], ["man"]):
                hint = f"{prog} man"
            raise ValueError(f"Unknown command: {args[0]}. See {prog} -h.")
        if len(args) > 1:
            raise ValueError(f"Unexpected argument: {args[1]}")
        payload = load_yaml_dict(target)
        observables = payload_to_observables(
            payload, project_root=target.parent, registry_factory=factory
        )
        if as_json:
            _emit(command, observables=observables)
        else:
            print(render_observables(observables))
        return 0
    except KeyboardInterrupt as exc:
        return _failure(exc, prog=prog, command=command, hint=hint, as_json=as_json, code=130)
    except Exception as exc:
        if debug:
            traceback.print_exc(file=sys.stderr)
        invalid = isinstance(
            exc,
            (
                ValueError,
                TypeError,
                LookupError,
                SyntaxError,
                yaml.YAMLError,
                FileNotFoundError,
                IsADirectoryError,
            ),
        )
        return _failure(
            exc, prog=prog, command=command, hint=hint, as_json=as_json, code=2 if invalid else 1
        )


if __name__ == "__main__":
    raise SystemExit(main())
