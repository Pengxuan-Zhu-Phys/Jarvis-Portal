import asyncio
import json

from jarvis_portal import IOContext, create_default_registry


class CapturingLogger:
    def __init__(self):
        self.errors = []
        self.warnings = []

    def error(self, message):
        self.errors.append(message)

    def warning(self, message):
        self.warnings.append(message)


def test_json_adapter_writes_nested_entries_and_reads_variables(tmp_path):
    path = tmp_path / "input.json"
    path.write_text(json.dumps({"existing": 1, "nullable": None}), encoding="utf-8")

    adapter = create_default_registry().get("json", "input")
    result = asyncio.run(
        adapter.write_input(
            IOContext(),
            {
                "path": str(path),
                "actions": [
                    {
                        "type": "Dump",
                        "variables": [
                            {"name": "alpha"},
                            {"name": "cx", "entry": "test.config.x"},
                        ],
                    },
                ],
            },
            {"alpha": 7, "cx": 3.14},
        )
    )

    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["alpha"] == 7
    assert payload["test"]["config"]["x"] == 3.14
    assert result == {}

    output_adapter = create_default_registry().get("JSON", "output")
    result = asyncio.run(
        output_adapter.read_output(
            IOContext(),
            {
                "path": str(path),
                "variables": [
                    {"name": "alpha"},
                    {"name": "cx", "entry": "test.config.x"},
                    {"name": "missing", "entry": "test.config.nope"},
                    {"name": "nullable"},
                ],
            },
        )
    )

    assert result == {"alpha": 7, "cx": 3.14, "nullable": None}


def test_json_adapter_creates_missing_input_file_with_warning(tmp_path):
    path = tmp_path / "input.json"
    logger = CapturingLogger()
    adapter = create_default_registry().get("JSON", "input")

    result = asyncio.run(
        adapter.write_input(
            IOContext(logger=logger),
            {
                "path": str(path),
                "actions": [
                    {
                        "type": "Dump",
                        "variables": [
                            {"name": "alpha"},
                            {"name": "mass", "entry": "model.mass"},
                        ],
                    }
                ],
            },
            {"alpha": 7, "mass": 125.25},
        )
    )

    assert result == {}
    assert path.is_file()
    assert logger.warnings == [f"File not found: {path}"]
    assert logger.errors == []
    assert json.loads(path.read_text(encoding="utf-8")) == {
        "alpha": 7,
        "model": {"mass": 125.25},
    }


def test_json_adapter_omits_unavailable_output_variables(tmp_path):
    adapter = create_default_registry().get("JSON", "output")
    path = tmp_path / "missing.json"
    logger = CapturingLogger()

    result = asyncio.run(
        adapter.read_output(
            IOContext(logger=logger),
            {
                "path": str(path),
                "variables": [{"name": "z"}],
            },
        )
    )

    assert result == {}
    assert logger.warnings == []
    assert logger.errors == [f"File not found: {path}"]


def test_json_adapter_keeps_malformed_json_as_error(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text("{invalid", encoding="utf-8")
    logger = CapturingLogger()
    adapter = create_default_registry().get("JSON", "output")

    result = asyncio.run(
        adapter.read_output(
            IOContext(logger=logger),
            {"path": str(path), "variables": [{"name": "z"}]},
        )
    )

    assert result == {}
    assert logger.warnings == []
    assert logger.errors == [f"Error decoding JSON from file: {path}"]


def test_json_adapter_accepts_jarvis_hep_dump_actions(tmp_path):
    """Portal writes variables only; SAMPLE save is HEP FileOperation-owned."""
    path = tmp_path / "input.json"
    path.write_text(json.dumps({"existing": 1}), encoding="utf-8")
    save_dir = tmp_path / "samples"

    def evaluate_expression(expression, values):
        if expression == "x * 2":
            return values["x"] * 2
        return None

    adapter = create_default_registry().get("JSON", "input")
    result = asyncio.run(
        adapter.write_input(
            IOContext(
                sample_save_dir=str(save_dir),
                module="DemoCalc",
                evaluate_expression=evaluate_expression,
            ),
            {
                "name": "params",
                "path": str(path),
                "type": "JSON",
                "save": True,
                "actions": [
                    {
                        "type": "Dump",
                        "variables": [
                            {"name": "x"},
                            {"name": "missing"},
                            {"name": "mass", "entry": "model.mass", "expression": "x * 2"},
                        ],
                    },
                    {
                        "type": "Ignored",
                        "variables": [{"name": "ignored"}],
                    },
                ],
            },
            {"x": 1.5},
        )
    )

    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["x"] == 1.5
    assert payload["missing"] == "MISSING_VALUE"
    assert payload["model"]["mass"] == 3.0
    # Expression dumps still return variable observables; file-path save is HEP-owned.
    assert result == {"mass": 3.0}
    assert not (save_dir / "input.json@DemoCalc").exists()


def test_json_adapter_reads_jarvis_hep_output_variables_without_temp_copy(tmp_path):
    """Portal reads variables only; SAMPLE/.temp copy is HEP FileOperation-owned."""
    path = tmp_path / "output.json"
    path.write_text(json.dumps({"fit": {"loglike": -12.5}, "z": 4}), encoding="utf-8")
    save_dir = tmp_path / "samples"

    adapter = create_default_registry().get("JSON", "output")
    result = asyncio.run(
        adapter.read_output(
            IOContext(sample_save_dir=str(save_dir), module="DemoCalc"),
            {
                "name": "observables",
                "path": str(path),
                "type": "JSON",
                "save": False,
                "variables": [
                    {"name": "z"},
                    {"name": "likelihood", "entry": "fit.loglike"},
                ],
            },
        )
    )

    assert result == {"z": 4, "likelihood": -12.5}
    assert not (save_dir / ".temp" / "output.json@DemoCalc").exists()


def test_json_adapter_does_not_return_file_path_on_save_true(tmp_path):
    """save:true is YAML policy executed by HEP FileOperation, not Portal."""
    path = tmp_path / "output.json"
    path.write_text(json.dumps({"z": 4}), encoding="utf-8")
    save_dir = tmp_path / "samples"

    adapter = create_default_registry().get("JSON", "output")
    result = asyncio.run(
        adapter.read_output(
            IOContext(sample_save_dir=str(save_dir), module="DemoCalc"),
            {
                "name": "observables",
                "path": str(path),
                "type": "JSON",
                "save": True,
                "variables": [{"name": "z"}],
            },
        )
    )

    assert result == {"z": 4}
    assert not (save_dir / "output.json@DemoCalc").exists()
