import json
import shutil
from pathlib import Path

import yaml

from jarvis_portal import wolframdict
from jarvis_portal.cli import load_yaml_dict, payload_to_observables

ROOT = Path(__file__).resolve().parents[1]
FORMAT_ROOT = ROOT / "examples" / "formats"
FORMAT_DIRS = ("json", "slha", "xslha", "csv", "tsv", "dat", "wolfram")


def test_format_example_directories_have_required_files():
    for name in FORMAT_DIRS:
        directory = FORMAT_ROOT / name
        assert directory.is_dir(), name
        assert (directory / "README.md").is_file(), name
        assert (directory / "jarvis-hep.yaml").is_file(), name
        assert (directory / "adapter-spec.yaml").is_file(), name


def test_format_yaml_examples_are_mappings():
    for name in FORMAT_DIRS:
        directory = FORMAT_ROOT / name
        for filename in ("jarvis-hep.yaml", "adapter-spec.yaml"):
            payload = yaml.safe_load((directory / filename).read_text(encoding="utf-8"))
            assert isinstance(payload, dict), f"{name}/{filename}"


def test_json_sample_files_are_valid_json():
    directory = FORMAT_ROOT / "json"
    for filename in ("input.json", "output.json"):
        payload = json.loads((directory / filename).read_text(encoding="utf-8"))
        assert isinstance(payload, dict), filename


def test_wolfram_sample_files_are_valid_associations():
    directory = FORMAT_ROOT / "wolfram"
    for filename in ("input.wl", "output.wl"):
        payload = wolframdict.loads((directory / filename).read_text(encoding="utf-8"))
        assert isinstance(payload, dict), filename


def test_jarvis_hep_examples_use_current_calculator_io_shape():
    for name in FORMAT_DIRS:
        payload = yaml.safe_load(
            (FORMAT_ROOT / name / "jarvis-hep.yaml").read_text(encoding="utf-8")
        )
        modules = payload["Calculators"]["Modules"]
        assert isinstance(modules, list) and modules, name
        execution = modules[0]["execution"]
        assert "input" in execution, name
        assert "output" in execution, name
        for spec in [*execution["input"], *execution["output"]]:
            assert "name" in spec, name
            assert "path" in spec, name
            assert "type" in spec, name


def test_text_adapter_example_resolves_paths_from_its_own_directory(tmp_path):
    source = FORMAT_ROOT / "text"
    target = tmp_path / "text"
    shutil.copytree(source, target)

    result = payload_to_observables(
        load_yaml_dict(target / "adapter-spec.yaml"),
        project_root=target,
    )

    assert result == {"CharmMass": 0.986}
    assert ">>>" not in (target / "hdecay.in").read_text(encoding="utf-8")
