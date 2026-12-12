import pytest

from jarvis_portal import MissingAdapterError, create_default_registry, create_entry_point_registry
from jarvis_portal.core.registry import IORegistry
from jarvis_portal.v1 import (
    EXPOSED_FORMATS as V1_EXPOSED,
)
from jarvis_portal.v1 import (
    create_default_registry as v1_create_default,
)
from jarvis_portal.v1 import (
    create_entry_point_registry as v1_create_entry,
)
from jarvis_portal.v2 import (
    EXPOSED_FORMATS as V2_EXPOSED,
)
from jarvis_portal.v2 import (
    create_default_registry as v2_create_default,
)
from jarvis_portal.v2 import (
    create_entry_point_registry as v2_create_entry,
)


class DummyAdapter:
    format_name = "Dummy"
    direction = "both"

    async def write_input(self, context, spec, data):
        return {}

    async def read_output(self, context, spec):
        return {}


def test_registry_lookup_is_case_insensitive():
    registry = IORegistry()
    adapter = DummyAdapter()
    registry.register("Dummy", adapter, "both")

    assert registry.get("dummy", "input") is adapter
    assert registry.get("DUMMY", "output") is adapter
    assert registry.schema_for("Dummy", "input") is None

    class InputOverride(DummyAdapter):
        def schema_for(self, direction):
            assert direction == "input"
            return {"type": "object"}

    registry.register("Dummy", InputOverride(), "input", override=True)
    assert registry.schema_for("dummy", "input") == {"type": "object"}
    assert registry.schema_for("dummy", "output") is None


def test_duplicate_registration_requires_override():
    registry = IORegistry()
    registry.register("Dummy", DummyAdapter(), "input")

    with pytest.raises(ValueError, match="already registered"):
        registry.register("dummy", DummyAdapter(), "input")


def test_missing_adapter_error_lists_available_formats():
    registry = create_default_registry()

    with pytest.raises(MissingAdapterError, match="Available output formats:.*JSON"):
        registry.get("ROOT", "output")


def test_v1_default_registry_excludes_slha():
    """Top-level / V1 surface includes Text but keeps HEP formats excluded."""
    registry = create_default_registry()

    assert "JSON" in registry.available_formats("input")
    assert "CSV" in registry.available_formats("input")
    assert "TSV" in registry.available_formats("input")
    assert "DAT" in registry.available_formats("output")
    assert "Wolfram" in registry.available_formats("input")
    assert "Wolfram" in registry.available_formats("output")
    assert "Text" in registry.available_formats("input")
    assert "Text" not in registry.available_formats("output")
    assert "SLHA" not in registry.available_formats("input")
    assert "xSLHA" not in registry.available_formats("output")
    assert "File" not in registry.available_formats("input")
    assert "File" not in registry.available_formats("output")

    v1 = v1_create_default()
    assert "SLHA" not in v1.available_formats("input")
    assert "slha" in V1_EXPOSED or "json" in V1_EXPOSED
    assert "slha" not in V1_EXPOSED


def test_v2_default_registry_includes_slha_and_xslha():
    registry = v2_create_default()

    assert "JSON" in registry.available_formats("input")
    assert "SLHA" in registry.available_formats("input")
    assert "SLHA" in registry.available_formats("output")
    assert "xSLHA" in registry.available_formats("output")
    assert "xSLHA" not in registry.available_formats("input")
    assert "slha" in V2_EXPOSED
    assert "xslha" in V2_EXPOSED


def test_v1_and_v2_factory_functions_are_distinct():
    assert v1_create_default is not v2_create_default
    assert v1_create_entry is not v2_create_entry
    assert create_default_registry is v1_create_default
    assert create_entry_point_registry is v1_create_entry


def test_registry_lists_adapters_once_v1():
    registry = create_default_registry()

    names = [adapter.format_name for adapter in registry.adapters()]

    assert names == ["CSV", "DAT", "JSON", "Text", "TSV", "Wolfram"]


def test_registry_lists_adapters_v2_includes_hep():
    registry = v2_create_default()
    names = [adapter.format_name for adapter in registry.adapters()]
    assert "JSON" in names
    assert "SLHA" in names
    assert "xSLHA" in names


def test_entry_point_registry_loads_adapter_classes(monkeypatch):
    class FakeEntryPoint:
        name = "dummy"

        def load(self):
            return DummyAdapter

    monkeypatch.setattr(
        "jarvis_portal.core.registry._entry_points", lambda group: [FakeEntryPoint()]
    )

    registry = create_entry_point_registry(include_builtins=False, allowed_formats=None)

    assert registry.get("dummy", "input").format_name == "Dummy"
    assert registry.available_formats("output") == ["Dummy"]


def test_entry_point_registry_warns_and_skips_broken_entry_points(monkeypatch):
    class BrokenEntryPoint:
        name = "broken"

        def load(self):
            raise ModuleNotFoundError("missing adapter")

    monkeypatch.setattr(
        "jarvis_portal.core.registry._entry_points", lambda group: [BrokenEntryPoint()]
    )

    with pytest.warns(RuntimeWarning, match="Skipping IO adapter entry point 'broken'"):
        registry = create_entry_point_registry(include_builtins=False, allowed_formats=None)

    assert registry.available_formats() == []


def test_entry_point_registry_can_raise_broken_entry_points(monkeypatch):
    class BrokenEntryPoint:
        name = "broken"

        def load(self):
            raise ModuleNotFoundError("missing adapter")

    monkeypatch.setattr(
        "jarvis_portal.core.registry._entry_points", lambda group: [BrokenEntryPoint()]
    )

    with pytest.raises(ModuleNotFoundError, match="missing adapter"):
        create_entry_point_registry(include_builtins=False, on_error="raise", allowed_formats=None)


def test_v1_entry_point_registry_filters_unexposed_formats(monkeypatch):
    class JsonEntryPoint:
        name = "json"

        def load(self):
            return DummyAdapter

    class SlhaEntryPoint:
        name = "slha"

        def load(self):
            raise AssertionError("unexposed entry point should not be loaded on V1")

    monkeypatch.setattr(
        "jarvis_portal.core.registry._entry_points",
        lambda group: [JsonEntryPoint(), SlhaEntryPoint()],
    )

    registry = create_entry_point_registry(include_builtins=False, allowed_formats={"dummy"})

    assert registry.available_formats() == []


def test_v2_entry_point_registry_allows_slha_name(monkeypatch):
    class SlhaEntryPoint:
        name = "slha"

        def load(self):
            class _A:
                format_name = "SLHA"
                direction = "both"

                async def write_input(self, context, spec, data):
                    return {}

                async def read_output(self, context, spec):
                    return {}

            return _A

    monkeypatch.setattr(
        "jarvis_portal.core.registry._entry_points",
        lambda group: [SlhaEntryPoint()],
    )

    registry = v2_create_entry(include_builtins=False, allowed_formats={"slha"})
    assert "SLHA" in registry.available_formats("input")
