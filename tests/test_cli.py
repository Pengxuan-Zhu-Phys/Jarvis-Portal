import ast
import json
import math
import shutil
from importlib.resources import files
from pathlib import Path

import pytest
import yaml

from jarvis_portal import __version__
from jarvis_portal.cli import (
    CDOT,
    DIM,
    RESET,
    _manual_cards,
    evaluate_runtime_expression,
    main,
    render_help,
    render_manual,
)
from jarvis_portal.v2 import EXPOSED_FORMATS, create_default_registry


def test_cli_prints_observables(tmp_path, capsys):
    path = tmp_path / "input.yaml"
    path.write_text("observables:\n  alpha: 1\n  beta: two\n", encoding="utf-8")

    assert main([str(path)]) == 0

    captured = capsys.readouterr()
    assert captured.err == ""
    assert json.loads(captured.out) == {"alpha": 1, "beta": "two"}


def test_cli_adapter_spec_prints_flat_observables(tmp_path, capsys):
    spec = tmp_path / "adapter-spec.yaml"
    input_json = tmp_path / "input.json"
    output_json = tmp_path / "output.json"
    input_json.write_text("{}", encoding="utf-8")
    output_json.write_text('{"z": 42, "fit": {"loglike": -1.25}}', encoding="utf-8")
    spec.write_text(
        """
observables:
  x: 1.0
  y: 2.0

input:
  - name: params
    path: input.json
    type: JSON
    actions:
      - type: Dump
        variables:
          - { name: "xx", expression: "x * Pi" }
          - { name: "cx", expression: "(x + y) * Pi", entry: "test.config.x" }
output:
  - name: observables
    path: output.json
    type: JSON
    variables:
      - { name: "z" }
      - { name: "likelihood", entry: "fit.loglike" }
""",
        encoding="utf-8",
    )

    assert main([str(spec)]) == 0

    captured = capsys.readouterr()
    assert captured.err == ""
    payload = json.loads(captured.out)
    assert payload == {
        "xx": math.pi,
        "cx": 3.0 * math.pi,
        "z": 42,
        "likelihood": -1.25,
    }

    written = json.loads(input_json.read_text(encoding="utf-8"))
    assert written["xx"] == math.pi
    assert written["test"]["config"]["x"] == 3.0 * math.pi


def test_cli_accepts_full_jarvis_hep_io_shape(tmp_path, capsys):
    spec = tmp_path / "jarvis-hep.yaml"
    input_json = tmp_path / "input.json"
    input_json.write_text("{}", encoding="utf-8")
    spec.write_text(
        """
Calculators:
  Modules:
    - name: Demo
      execution:
        input:
          - name: params
            path: input.json
            type: JSON
            actions:
              - type: Dump
                variables:
                  - { name: "x" }
        output: []
""",
        encoding="utf-8",
    )

    assert main([str(spec)]) == 0

    captured = capsys.readouterr()
    assert captured.err == ""
    assert json.loads(captured.out) == {}


def test_cli_help(capsys):
    assert main(["--help"]) == 0

    captured = capsys.readouterr()
    assert captured.out.startswith("Usage: jportal [OPTIONS]")
    assert "Command help: jportal COMMAND -h" in captured.out
    assert "╭─ Commands" in captured.out
    assert "╭─ Input formats" in captured.out
    assert "╭─ Output formats" in captured.out
    assert "╭─ Options" in captured.out
    assert "Run a YAML card and print its observables" in captured.out
    assert "JSON" in captured.out
    assert "Structured JSON with nested entries" in captured.out
    assert "Text" in captured.out
    assert "Placeholder-based plain-text input files" in captured.out
    assert "--help" in captured.out
    assert "--json" in captured.out


def test_cli_help_panels_have_one_fixed_width_and_aligned_columns():
    rendered = render_help()
    panel_lines = [line for line in rendered.splitlines() if line.startswith(("╭", "╰", "│"))]
    widths = {len(line) for line in panel_lines}
    assert len(widths) == 1
    assert "FILE" in rendered and "man" in rendered
    assert "  -h" in rendered and "  -v" in rendered


def test_cli_root_help_has_no_extra_trailing_blank_line(capsys):
    assert main(["-h"]) == 0

    assert not capsys.readouterr().out.endswith("\n\n")


def test_cli_help_lists_input_and_output_formats_by_direction(capsys):
    assert main(["-h"]) == 0

    lines = capsys.readouterr().out.splitlines()
    input_start = next(i for i, line in enumerate(lines) if "Input formats" in line)
    output_start = next(i for i, line in enumerate(lines) if "Output formats" in line)
    input_section = "\n".join(lines[input_start:output_start])
    output_section = "\n".join(lines[output_start:])
    assert "Text" in input_section
    assert "Text" not in output_section
    assert "Wolfram Language associations" in output_section


def test_cli_man_help(capsys):
    assert main(["man", "-h"]) == 0

    captured = capsys.readouterr()
    assert captured.err == ""
    assert "Usage:" in captured.out
    assert "jportal man [OPTIONS] [FORMAT]" in captured.out
    assert "╭─ Arguments" in captured.out
    assert "Format name, case-insensitive." in captured.out


@pytest.mark.parametrize("flag", ["-v", "-V"])
def test_cli_version_short_option(capsys, flag):
    assert main([flag]) == 0

    captured = capsys.readouterr()
    assert captured.out.strip() == f"Jarvis-HEP-Portal {__version__}"


def test_cli_version(capsys):
    assert main(["--version"]) == 0

    captured = capsys.readouterr()
    assert captured.out.strip() == f"Jarvis-HEP-Portal {__version__}"


@pytest.mark.parametrize(
    "tokens",
    [["-v", "--json"], ["-V", "--json"], ["--json", "-V"], ["--json", "--version"]],
)
def test_cli_version_json(tokens, capsys):
    assert main(tokens) == 0
    assert json.loads(capsys.readouterr().out) == {
        "ok": True,
        "command": "version",
        "name": "Jarvis-HEP-Portal",
        "version": __version__,
    }


def test_cli_man_lists_formats(capsys):
    assert main(["man"]) == 0

    captured = capsys.readouterr()
    assert captured.err == ""
    assert "man FORMAT" in captured.out
    assert "input + output" in captured.out
    assert "Direction" in captured.out
    assert "json" in captured.out
    assert "csv" in captured.out
    assert "tsv" in captured.out
    assert "dat" in captured.out
    assert "╭─ Format manuals" in captured.out


def test_cli_man_json_prints_manual(capsys):
    assert main(["man", "json"]) == 0

    captured = capsys.readouterr()
    assert captured.err == ""
    assert "JSON format manual" in captured.out
    assert " Input " in captured.out
    assert " Output " in captured.out
    assert "╭─ Observables" in captured.out
    assert captured.out.count("╭─ YAML card") == 2
    assert "╭─ File slice · input.json" in captured.out
    assert "Before execution" in captured.out
    assert "After execution" in captured.out
    assert "╭─ File slice · output.json" in captured.out
    assert "File slice" in captured.out
    assert "Output observables" in captured.out
    assert "'z': 32.54961969261009" in captured.out
    assert "test.config.x" in captured.out
    assert captured.out.count("╭─ Notes") == 2
    input_notes = captured.out.index("╭─ Notes")
    output_section = captured.out.index(" Output ")
    output_notes = captured.out.rindex("╭─ Notes")
    assert input_notes < output_section < output_notes


def test_cli_man_slha_uses_the_standard_action_schema(capsys):
    assert main(["man", "slha"]) == 0

    captured = capsys.readouterr()
    assert "actions:" in captured.out
    assert "type: Replace" in captured.out
    assert "type: File" in captured.out
    assert "source: flexop" in captured.out
    assert "LesHouches.in.lowMSSM_HinoLLP" in captured.out
    assert ">>>>>Tb<<<<<" in captured.out
    assert "1.40000000E+05" in captured.out
    assert "entry: 1000022" in captured.out
    assert "File slice · LesHouches.out.lowMSSM" in captured.out
    assert "File slice · susyhit_slha.out" in captured.out
    assert "'BRN22N1a': 0.00539016778" in captured.out
    assert captured.out.count("Output observables") == 1
    assert "operations:" not in captured.out


@pytest.mark.parametrize("topic", ["json", "csv", "tsv", "dat", "wolfram", "slha", "xslha"])
def test_cli_man_topics_use_the_rich_manual_panel(topic, capsys):
    assert main(["man", topic]) == 0

    captured = capsys.readouterr()
    assert captured.err == ""
    assert "╭─" in captured.out
    assert "format manual" in captured.out
    panel_lines = [line for line in captured.out.splitlines() if line.startswith(("╭", "╰", "│"))]
    # The contract is one shared outer width per page, not a specific terminal width:
    # ``shutil.get_terminal_size`` honors ``COLUMNS`` when it is set in the environment.
    assert len({len(line) for line in panel_lines}) == 1
    assert len(panel_lines[0]) >= 80


def test_cli_man_json_can_dim_cdot_markers(monkeypatch):
    monkeypatch.delenv("NO_COLOR", raising=False)
    rendered = render_manual("json", dim_markers=True)

    assert DIM in rendered
    assert RESET in rendered
    assert CDOT in rendered
    assert "Input" in rendered
    assert "Output" in rendered
    assert "Observables" in rendered
    assert rendered.count("YAML card") == 2


@pytest.mark.parametrize("topic", ["csv", "tsv", "dat"])
def test_cli_man_table_formats_print_manual(topic, capsys):
    assert main(["man", topic]) == 0

    captured = capsys.readouterr()
    assert captured.err == ""
    assert f"{topic.upper()} format manual" in captured.out
    assert " Input " in captured.out
    assert " Output " in captured.out
    assert "╭─ Observables" in captured.out
    assert captured.out.count("╭─ YAML card") == 2
    assert f"File slice · input.{topic}" in captured.out
    assert f"File slice · output.{topic}" in captured.out
    assert "Output observables" in captured.out


def test_cli_man_single_direction_formats_render_only_the_available_file_card():
    text_manual = render_manual("text")
    xslha_manual = render_manual("xslha")

    assert " Input " in text_manual
    assert " Output " not in text_manual
    assert "File slice · hdecay.in" in text_manual
    assert "Observables" in text_manual
    assert text_manual.count("YAML card") == 1
    assert " Input " not in xslha_manual
    assert " Output " in xslha_manual
    assert "Observables" not in xslha_manual
    assert xslha_manual.count("YAML card") == 1
    assert "File slice · spectrum.xslha" in xslha_manual
    assert xslha_manual.count("╭─ Notes") == 1


def test_runtime_expression_evaluator_supports_pi():
    assert evaluate_runtime_expression("(x + y) * Pi", {"x": 1.0, "y": 2.0}) == 3.0 * math.pi


def test_text_manual_lists_replace_and_file_copy_actions_in_one_yaml_card():
    rendered = render_manual("text")

    assert "Text format manual" in rendered
    assert "type: Replace" in rendered
    assert "type: File" in rendered
    assert "# - type: File" not in rendered
    assert "source: upstream_output" in rendered


def test_cli_man_dat_uses_a_header_when_column_names_are_shown():
    rendered = render_manual("dat")

    assert "header: true" in rendered
    assert "# mass coupling" not in rendered


@pytest.mark.parametrize("topic", ["json", "wolfram", "text", "csv", "tsv", "dat", "slha", "xslha"])
def test_manual_yaml_cards_use_only_live_io_sections(topic):
    cards = _manual_cards(topic)
    assert cards is not None

    spec = yaml.safe_load(cards["yaml"])
    assert set(spec).issubset({"input", "output"})
    for direction in ("input", "output"):
        for file_spec in spec.get(direction, []):
            assert {"path", "type"}.issubset(file_spec)


def test_manual_cards_are_packaged_source_resources():
    resources = files("jarvis_portal.manual_cards")

    for topic in ("csv", "dat", "json", "slha", "text", "tsv", "wolfram", "xslha"):
        assert resources.joinpath(f"{topic}.yaml").is_file()


@pytest.mark.parametrize("topic", ["json", "wolfram", "csv", "tsv", "dat"])
def test_manual_input_examples_use_dump_actions(topic):
    cards = _manual_cards(topic)
    assert cards is not None

    input_spec = yaml.safe_load(cards["yaml"])["input"][0]
    assert input_spec["actions"][0]["type"] == "Dump"


def test_manual_slha_example_uses_the_live_slha_action_schema():
    cards = _manual_cards("slha")
    assert cards is not None

    input_spec = yaml.safe_load(cards["yaml"])["input"][0]
    assert input_spec["name"] == "flexip"
    assert input_spec["actions"][0]["type"] == "Replace"
    assert input_spec["actions"][0]["variables"][0] == {
        "name": "M1",
        "placeholder": ">>>>>M1<<<<<",
    }
    assert input_spec["actions"][0]["variables"][-1]["expression"] == "5.0E+05 * 14/(1 + 49)"

    file_input = yaml.safe_load(cards["yaml"])["input"][1]
    assert file_input["actions"] == [{"type": "File", "source": "flexop"}]


def test_cli_rejects_non_mapping_yaml(tmp_path, capsys):
    path = tmp_path / "input.yaml"
    path.write_text("- one\n- two\n", encoding="utf-8")

    assert main([str(path)]) == 2

    captured = capsys.readouterr()
    assert "top-level document must be a mapping" in captured.err


def test_cli_rejects_unknown_options(capsys):
    assert main(["test.yaml", "--unknown"]) == 2

    captured = capsys.readouterr()
    assert "Unknown option: --unknown" in captured.err


def test_cli_rejects_old_write_read_yaml_shape(tmp_path, capsys):
    path = tmp_path / "input.yaml"
    path.write_text(
        """
write_input:
  name: params
  path: input.json
  type: JSON
read_output:
  name: observables
  path: output.json
  type: JSON
""",
        encoding="utf-8",
    )

    assert main([str(path)]) == 2

    captured = capsys.readouterr()
    assert "YAML must contain observables, input, or output." in captured.err


def test_cli_rejects_unknown_manual_topic(capsys):
    assert main(["man", "root"]) == 2

    captured = capsys.readouterr()
    assert "Unknown manual topic: root" in captured.err


def test_manual_index_tracks_cli_registry_and_host(capsys):
    assert main(["man", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["topics"] == sorted(EXPOSED_FORMATS)
    registry = create_default_registry()
    for direction in ("input", "output"):
        assert data["formats"][direction] == registry.available_formats(direction)
    assert (
        main(["--json", "man"], prog="Jarvis portal", registry_factory=create_default_registry) == 0
    )
    assert json.loads(capsys.readouterr().out) == data


@pytest.mark.parametrize("topic", sorted(EXPOSED_FORMATS))
def test_every_manual_schema_and_cli_example(topic, tmp_path, capsys):
    assert main(["--json", "man", topic.upper()]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["topic"] == topic and data["ok"]
    assert data["command"] == "man"
    assert main(["man", topic]) == 0
    assert data["manual"]["title"] in capsys.readouterr().out
    source = Path(__file__).resolve().parents[1] / "examples" / "formats" / topic
    target = tmp_path / topic
    shutil.copytree(source, target)
    card = target / "adapter-spec.yaml"
    spec = yaml.safe_load(card.read_text())
    assert set(data["schemas"]) == {key for key in ("input", "output") if spec.get(key)}
    assert main([str(card), "--json"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["ok"] and isinstance(result["observables"], dict)


@pytest.mark.parametrize(
    "topic", ["yaml", "lhe", "hepmc", "mg5banner", "mg5runcard", "pythia8card"]
)
def test_manual_file_slices_reproduce_documented_observables(topic, tmp_path, capsys):
    manual = _manual_cards(topic)
    spec = yaml.safe_load(manual["yaml"])
    if "input" in spec:
        spec["observables"] = ast.literal_eval(manual["input_observables"])
        template = tmp_path / spec["input"][0]["path"]
        template.write_text(manual["input_before"])
    else:
        (tmp_path / spec["output"][0]["path"]).write_text(manual["output_slice"])
    card = tmp_path / "card.yaml"
    card.write_text(yaml.safe_dump(spec))
    assert main([str(card)]) == 0
    assert json.loads(capsys.readouterr().out) == ast.literal_eval(manual["output_observables"])
    if "input" in spec:
        assert template.read_text() == manual["input_after"]


@pytest.mark.parametrize("topic", ["json", "text"])
def test_typed_manual_example(topic, tmp_path, capsys):
    example = _manual_cards(topic)["typed_example"]
    template = tmp_path / yaml.safe_load(example)["input"][0]["path"]
    template.write_text('{"files": ">>>FILES<<<"}' if topic == "json" else "seed = >>>SEED<<<")
    card = tmp_path / "card.yaml"
    card.write_text(example)
    assert main([str(card)]) == 0
    if topic == "json":
        assert json.loads(capsys.readouterr().out) == {"first": "a.dat"}
    else:
        assert template.read_text() == "seed = 42"


@pytest.mark.parametrize("args", [["-h"], ["man", "-h"], ["-h", "man"]])
def test_host_help_and_piped_output(args, monkeypatch, capsys):
    monkeypatch.setenv("NO_COLOR", "1")
    assert main(args) == 0
    direct = capsys.readouterr().out
    assert direct.startswith("Usage: jportal ")
    assert "Show this message and exit." in direct and "\x1b[" not in direct
    assert main(args, prog="Jarvis portal", registry_factory=create_default_registry) == 0
    assert capsys.readouterr().out == direct.replace("jportal", "Jarvis portal")
    assert main(["--json", *args]) == 0
    assert json.loads(capsys.readouterr().out)["help"] == direct


@pytest.mark.parametrize(
    "args,reason",
    [
        (["mann"], "Unknown command"),
        (["missing.yaml"], "YAML file not found"),
        (["man", "hepmmc"], "Unknown manual topic"),
        (["man", "../cli"], "Unknown manual topic"),
        (["--bad"], "Unknown option"),
    ],
)
def test_usage_errors_are_structured(args, reason, capsys):
    assert main(args) == 2
    plain = capsys.readouterr()
    assert not plain.out and reason in plain.err and "Try:" in plain.err
    assert "Traceback" not in plain.err and "usage:" not in plain.err
    assert main([*args, "--json"]) == 2
    result = capsys.readouterr()
    data = json.loads(result.out)
    assert not result.err and not data["ok"] and reason in data["error"]["message"]
    assert data["error"]["type"] and data["error"]["hint"]
