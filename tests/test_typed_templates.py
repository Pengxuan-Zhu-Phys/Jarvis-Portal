import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml
from jsonschema import Draft202012Validator

from jarvis_portal import IOContext
from jarvis_portal.v2 import create_default_registry

REGISTRY = create_default_registry()


def replace(path, fmt, data, variables, *, ctx=None):
    spec = dict(
        name="config",
        type=fmt,
        path=str(path),
        actions=[dict(type="Replace", mode="typed", variables=variables)],
    )
    Draft202012Validator(REGISTRY.schema_for(fmt, "input")).validate(spec)
    return asyncio.run(REGISTRY.get(fmt, "input").write_input(ctx or IOContext(), spec, data))


def read(path, fmt, selector, **kwargs):
    spec = dict(
        name="output",
        type=fmt,
        path=str(path),
        variables=[dict(name="result", entry=selector)],
        **kwargs,
    )
    Draft202012Validator(REGISTRY.schema_for(fmt, "output")).validate(spec)
    return asyncio.run(REGISTRY.get(fmt, "output").read_output(IOContext(), spec))


def test_text_simultaneous_typed_replace(tmp_path):
    path = tmp_path / "input"
    path.write_bytes(b">>>X<<< >>>Y<<< >>>Y<<< >>>Z<<<\r\n")
    path.chmod(0o640)
    ctx = IOContext(
        resolve_path=lambda _: str(path),
        evaluate_expression=lambda expr, env: env["a"] + env["b"],
    )
    out = replace(
        Path("relative"),
        "Text",
        {"a": 4242, "b": 1000, "path": "a/>>>Y<<<.dat", "factor": 1.5},
        [
            dict(name="path", placeholder=">>>X<<<"),
            dict(name="seed", placeholder=">>>Y<<<", expression="math.add(a, b)", count=2),
            dict(name="factor", placeholder=">>>Z<<<"),
        ],
        ctx=ctx,
    )
    assert out == {"seed": 5242}
    assert type(out["seed"]) is int
    assert path.read_bytes() == b"a/>>>Y<<<.dat 5242 5242 1.5\r\n"
    assert path.stat().st_mode & 0o777 == 0o640


@pytest.mark.parametrize(
    "value", ["bad\ncommand", "bad\r", "bad\0", "bad\u2028", {}, [], None, float("nan")]
)
def test_text_invalid_values_are_atomic(tmp_path, value):
    path = tmp_path / "input"
    path.write_text(">>>X<<<")
    with pytest.raises((ValueError, TypeError)):
        replace(path, "Text", {"x": value}, [dict(name="x", placeholder=">>>X<<<")])
    assert path.read_text() == ">>>X<<<"


@pytest.mark.parametrize("fmt", ["JSON", "YAML"])
def test_structured_substitution_and_selectors(tmp_path, fmt):
    path = tmp_path / "input"
    path.write_text('{"outer.key": [">>>A<<<", ">>>B<<<", ">>>C<<<"]}')
    value = [{"first": False, "files": ["x: #tag", "on", "α", ">>>B<<<"], "n": None, "small": 1e-9}]
    replace(
        path,
        fmt,
        dict(a=value, b=0, c="true"),
        [dict(name=k, placeholder=f">>>{k.upper()}<<<") for k in "abc"],
    )
    result = read(path, fmt, ["outer.key"])["result"]
    assert result == [value, 0, "true"]
    assert result[0][0]["first"] is False
    assert read(path, fmt, ["outer.key", 0, 0, "files", 3]) == {"result": ">>>B<<<"}
    assert read(path, fmt, ["outer.key", 0, 0, "n"]) == {"result": None}
    kw = {"strict": True} if fmt == "JSON" else {}
    with pytest.raises(ValueError, match="Missing field"):
        read(path, fmt, ["outer.key", 10], **kw)


def test_yaml_preserves_original_text_and_comments(tmp_path):
    path = tmp_path / "input.yaml"
    path.write_bytes(b"# title\r\nsettings:\r\n  paths: '>>>FILES<<<' # keep\r\n  other: 3\r\n")
    values = ["a b", "x: 1", "b#c", "no"]
    replace(path, "YAML", dict(files=values), [dict(name="files", placeholder=">>>FILES<<<")])
    assert path.read_bytes() == (
        b'# title\r\nsettings:\r\n  paths: ["a b", "x: 1", "b#c", "no"] # keep\r\n  other: 3\r\n'
    )
    assert read(path, "YAML", "settings.paths") == {"result": values}


@pytest.mark.parametrize("fmt", ["YAML", "Text", "JSON"])
@pytest.mark.parametrize(
    "case", ["missing", "unexpected", "repeat", "absent", "duplicate", "expression"]
)
def test_bad_binding_never_replaces_original(tmp_path, fmt, case):
    path = tmp_path / "template"
    values = ["a", ">>>X<<<"]
    if case == "unexpected":
        values.append(">>>EXTRA<<<")
    if case == "repeat":
        values.append(">>>X<<<")
    if case == "absent":
        values.pop()
    variables = [dict(name="x", placeholder=">>>X<<<")]
    if case == "duplicate":
        variables *= 2
    if case == "expression":
        variables[0]["expression"] = "x"
    original = json.dumps(dict(values=values))
    path.write_text(original)
    with pytest.raises(ValueError):
        replace(path, fmt, {} if case == "missing" else dict(x=1), variables)
    assert path.read_text() == original


@pytest.mark.parametrize(
    "source",
    [
        'v: 1\nv: ">>>X<<<"',
        'a: &a ">>>X<<<"\nb: *a',
        'a: "before >>>X<<<"',
        'a: !!str ">>>X<<<"',
        'v: ">>>X<<<"\n---\nb: ok',
        'v: ">>>X<<<"\nx: .nan',
        'v: ">>>X<<<"\n1: 2',
        '">>>X<<<": x',
    ],
)
def test_yaml_rejects_ambiguous_templates(tmp_path, source):
    path = tmp_path / "template"
    path.write_text(source)
    with pytest.raises((ValueError, TypeError, yaml.YAMLError)):
        replace(path, "YAML", dict(x=1), [dict(name="x", placeholder=">>>X<<<")])
    assert path.read_text() == source


def test_atomic_write_failure(tmp_path, monkeypatch):
    path = tmp_path / "template"
    path.write_text(">>>X<<<")

    def fail(*args):
        raise OSError("disk failure")

    monkeypatch.setattr("jarvis_portal.adapters._template.os", SimpleNamespace(replace=fail))
    with pytest.raises(OSError, match="disk failure"):
        replace(path, "Text", {"x": 2}, [dict(name="x", placeholder=">>>X<<<")])
    assert path.read_text() == ">>>X<<<"
    assert list(tmp_path.iterdir()) == [path]


@pytest.mark.parametrize("fmt", ["JSON", "Text"])
def test_new_mode_cannot_mix_with_legacy_writes(tmp_path, fmt):
    path = tmp_path / "template"
    path.write_text('{"x":">>>X<<<"}')
    typed = dict(type="Replace", mode="typed", variables=[dict(name="x", placeholder=">>>X<<<")])
    old = (
        dict(type="Dump", variables=[dict(name="x")])
        if fmt == "JSON"
        else dict(type="File", source="p")
    )
    spec = dict(type=fmt, name="sample", path=str(path), actions=[typed, old])
    assert not Draft202012Validator(REGISTRY.schema_for(fmt, "input")).is_valid(spec)
    with pytest.raises(ValueError):
        asyncio.run(REGISTRY.get(fmt, "input").write_input(IOContext(), spec, dict(x=1)))
    assert path.read_text() == '{"x":">>>X<<<"}'


def test_strict_json_rejects_malformed_and_duplicate_inputs(tmp_path):
    path = tmp_path / "input"
    for text in ('{"a":1,"a":2}', '{"a":NaN}', '{"a":1e999}', "bad"):
        path.write_text(text)
        with pytest.raises(ValueError):
            read(path, "JSON", "a", strict=True)


def test_text_matches_entire_marker(tmp_path):
    path = tmp_path / "input"
    path.write_text(">>>>>X<<<<<")
    with pytest.raises(ValueError, match="Undeclared"):
        replace(path, "Text", {"x": 0}, [dict(name="x", placeholder=">>>X<<<")])
    assert path.read_text() == ">>>>>X<<<<<"
    replace(path, "Text", {"x": 0}, [dict(name="x", placeholder=">>>>>X<<<<<")])
    assert path.read_text() == "0"


@pytest.mark.parametrize("fmt", ["Text", "JSON", "YAML"])
def test_typed_replace_resolves_one_destination(tmp_path, fmt):
    path = tmp_path / "template"
    path.write_text('{"value": ">>>X<<<"}')
    paths = []

    def resolve(name):
        paths.append(name)
        return str(path)

    replace(
        Path("input"),
        fmt,
        {"x": 1},
        [dict(name="x", placeholder=">>>X<<<")],
        ctx=IOContext(resolve_path=resolve),
    )
    assert paths == ["input"]
