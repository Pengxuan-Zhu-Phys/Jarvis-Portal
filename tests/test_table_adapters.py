import asyncio
import math
import shutil
from pathlib import Path

import pytest

from jarvis_portal import IOContext, create_default_registry
from jarvis_portal.cli import load_yaml_dict, payload_to_observables


def _evaluate_expression(expression, values):
    if expression == "x * Pi":
        return values["x"] * math.pi
    if expression == "y * Pi":
        return values["y"] * math.pi
    if expression == "(x+y)*Pi":
        return (values["x"] + values["y"]) * math.pi
    if expression == "(x + y) * Pi":
        return (values["x"] + values["y"]) * math.pi
    raise ValueError(expression)


@pytest.mark.parametrize(
    ("format_name", "filename", "separator"),
    [
        ("CSV", "input.csv", ","),
        ("TSV", "input.tsv", "\t"),
    ],
)
def test_delimited_adapter_writes_named_columns_and_reads_outputs(
    tmp_path,
    format_name,
    filename,
    separator,
):
    path = tmp_path / filename
    path.write_text(separator.join(["mass", "coupling", "config"]) + "\n0,0,0\n", encoding="utf-8")
    if separator == "\t":
        path.write_text("mass\tcoupling\tconfig\n0\t0\t0\n", encoding="utf-8")

    adapter = create_default_registry().get(format_name, "input")
    result = asyncio.run(
        adapter.write_input(
            IOContext(evaluate_expression=_evaluate_expression),
            {
                "name": "params",
                "path": str(path),
                "type": format_name,
                "header": True,
                "actions": [
                    {
                        "type": "Dump",
                        "variables": [
                            {"name": "var_mass", "expression": "x * Pi", "column": "mass"},
                            {"name": "plain", "column": "coupling"},
                        ],
                    }
                ],
            },
            {"x": 2.0, "plain": 7},
        )
    )

    assert result == {"var_mass": 2.0 * math.pi}
    assert str(2.0 * math.pi) in path.read_text(encoding="utf-8")

    output_path = tmp_path / f"output.{filename.split('.')[-1]}"
    output_path.write_text(
        separator.join(["chi2", "mass", "fit_loglike"])
        + "\n"
        + separator.join(["3.42", "125.1", "-1.25"])
        + "\n"
        + separator.join(["1.08", "125.3", "-0.87"])
        + "\n",
        encoding="utf-8",
    )
    result = asyncio.run(
        create_default_registry()
        .get(format_name, "output")
        .read_output(
            IOContext(),
            {
                "path": str(output_path),
                "type": format_name,
                "header": True,
                "variables": [
                    {"name": "chi2", "row": 0},
                    {"name": "best_mass", "column": "mass", "row": 0},
                    {"name": "loglike", "column": "fit_loglike"},
                    {"name": "missing", "column": "not_there"},
                ],
            },
        )
    )

    assert result == {"chi2": 3.42, "best_mass": 125.1, "loglike": [-1.25, -0.87]}


def test_dat_adapter_handles_comments_whitespace_and_headerless_columns(tmp_path):
    path = tmp_path / "input.dat"
    path.write_text("# mass coupling config\n0.0    0.0\t0.0\n", encoding="utf-8")

    adapter = create_default_registry().get("DAT", "input")
    result = asyncio.run(
        adapter.write_input(
            IOContext(evaluate_expression=_evaluate_expression),
            {
                "name": "params",
                "path": str(path),
                "type": "DAT",
                "header": False,
                "columns": ["mass", "coupling", "config"],
                "comment": "#",
                "actions": [
                    {
                        "type": "Dump",
                        "variables": [
                            {"name": "var_mass", "expression": "x * Pi", "column": "mass"},
                            {"name": "var_config", "expression": "(x+y)*Pi", "column": "config"},
                        ],
                    }
                ],
            },
            {"x": 1.5, "y": 10.0},
        )
    )

    assert result == {
        "var_mass": 1.5 * math.pi,
        "var_config": 11.5 * math.pi,
    }
    assert path.read_text(encoding="utf-8").split() == [
        str(1.5 * math.pi),
        "0.0",
        str(11.5 * math.pi),
    ]

    output_path = tmp_path / "output.dat"
    output_path.write_text(
        "# chi2  mass  fit_loglike\n3.42   125.1   -1.25\n1.08\t125.3\t-0.87\n",
        encoding="utf-8",
    )

    result = asyncio.run(
        adapter.read_output(
            IOContext(),
            {
                "path": str(output_path),
                "type": "DAT",
                "header": False,
                "columns": ["chi2", "mass", "fit_loglike"],
                "comment": "#",
                "variables": [
                    {"name": "chi2", "row": 0},
                    {"name": "best_mass", "column": "mass", "row": 0},
                    {"name": "loglike", "column": "fit_loglike"},
                    {"name": "missing", "column": "not_there"},
                ],
            },
        )
    )

    assert result == {"chi2": 3.42, "best_mass": 125.1, "loglike": [-1.25, -0.87]}


def test_dat_adapter_rejects_values_containing_whitespace(tmp_path):
    adapter = create_default_registry().get("DAT", "input")

    with pytest.raises(ValueError, match="must not contain whitespace"):
        asyncio.run(
            adapter.write_input(
                IOContext(),
                {
                    "path": str(tmp_path / "input.dat"),
                    "header": True,
                    "actions": [
                        {
                            "type": "Dump",
                            "variables": [{"name": "label", "column": "label"}],
                        }
                    ],
                },
                {"label": "two words"},
            )
        )


@pytest.mark.parametrize("name", ["csv", "tsv", "dat"])
def test_table_format_examples_run_through_cli_payload(tmp_path, name):
    source = Path(__file__).resolve().parents[1] / "examples" / "formats" / name
    target = tmp_path / name
    shutil.copytree(source, target)

    payload = load_yaml_dict(target / "adapter-spec.yaml")
    result = payload_to_observables(payload, project_root=target)

    assert result["chi2"] == 3.42
    assert result["best_mass"] == 125.1
    assert result["loglike"] == [-1.25, -0.87]


def _write_dat_cells(path, cells, *, header=False, columns=None):
    """One Dump per cell also exercises completion across action boundaries."""
    adapter = create_default_registry().get("DAT", "input")
    spec = {
        "path": str(path), "header": header,
        "actions": [
            {"type": "Dump", "variables": [{"name": str(i), "row": row, "column": col}]}
            for i, (row, col, value) in enumerate(cells)
        ],
    }
    if columns is not None:
        spec["columns"] = columns
    return asyncio.run(adapter.write_input(
        IOContext(), spec, {str(i): value for i, (_, _, value) in enumerate(cells)},
    ))


@pytest.mark.parametrize("existing", [False, True])
@pytest.mark.parametrize("missing_column", [0, 1, 2])
def test_dat_rejects_unfilled_columns_before_touching_destination(
    tmp_path, existing, missing_column,
):
    path = tmp_path / "nested" / "input.dat"
    original = b"# preserve this comment and CRLF exactly\r\n"
    if existing:
        path.parent.mkdir()
        path.write_bytes(original)
    cells = [(0, col, 10 + col) for col in range(3) if col != missing_column]
    with pytest.raises(ValueError, match=rf"row 0, column {missing_column}.*zero-based"):
        _write_dat_cells(path, cells, columns=["a", "b", "c"])
    if existing:
        assert path.read_bytes() == original
    else:
        assert not path.exists()
        assert not path.parent.exists()


def test_dat_rejects_headerless_third_column_only(tmp_path):
    path = tmp_path / "input.dat"
    with pytest.raises(ValueError, match="row 0, column 0"):
        _write_dat_cells(path, [(0, 2, 42)])
    assert not path.exists()


@pytest.mark.parametrize("header", [False, True])
def test_dat_rejects_explicit_empty_cells_without_overwriting_original(tmp_path, header):
    path = tmp_path / "input.dat"
    original = (b"a b c\r\n" if header else b"") + b"1 2 3\r\n4 5 6\r\n"
    path.write_bytes(original)
    with pytest.raises(ValueError, match="row 1, column 1"):
        _write_dat_cells(path, [(0, 0, 99), (1, 1, "")], header=header)
    assert path.read_bytes() == original


@pytest.mark.parametrize("cells", [
    [(3, 0, 7), (3, 1, 8)],  # Empty intervening row.
    [(0, 2, 7)],             # New column is not filled for the other row.
])
def test_dat_rejects_incomplete_row_or_column_extension(tmp_path, cells):
    path = tmp_path / "input.dat"
    original = b"1 2\n3 4\n"
    path.write_bytes(original)
    with pytest.raises(ValueError, match="DAT empty cell"):
        _write_dat_cells(path, cells)
    assert path.read_bytes() == original


def test_dat_checks_widest_row_even_when_only_first_column_is_updated(tmp_path):
    path = tmp_path / "input.dat"
    original = b"1 2 3\n4 5\n"
    path.write_bytes(original)
    with pytest.raises(ValueError, match="row 1, column 2"):
        _write_dat_cells(path, [(0, 0, 9)])
    assert path.read_bytes() == original


@pytest.mark.parametrize("header", [False, True])
def test_dat_accepts_out_of_order_cells_completed_by_later_actions(tmp_path, header):
    path = tmp_path / "input.dat"
    _write_dat_cells(path, [
        (1, 2, 6), (0, 2, 3), (0, 0, ""), (1, 0, 4),
        (0, 1, 2), (1, 1, 5), (0, 0, 0),
    ], header=header, columns=["a", "b", "c"])
    expected = ("a b c\n" if header else "") + "0 2 3\n4 5 6\n"
    assert path.read_text() == expected
    adapter = create_default_registry().get("DAT", "output")
    result = asyncio.run(adapter.read_output(IOContext(), {
        "path": str(path), "header": header,
        "variables": [{"name": str(col), "column": col} for col in range(3)],
    }))
    assert result == {"0": [0, 4], "1": [2, 5], "2": [3, 6]}


@pytest.mark.parametrize(("format_name", "separator"), [("CSV", ","), ("TSV", "\t")])
def test_delimited_sparse_cells_keep_their_existing_semantics(tmp_path, format_name, separator):
    path = tmp_path / "input.txt"
    adapter = create_default_registry().get(format_name, "input")
    asyncio.run(adapter.write_input(IOContext(), {
        "path": str(path), "header": False,
        "actions": [{"type": "Dump", "variables": [{"name": "x", "column": 2}]}],
    }, {"x": 42}))
    assert path.read_text().strip("\n") == separator * 2 + "42"
    result = asyncio.run(adapter.read_output(IOContext(), {
        "path": str(path), "header": False,
        "variables": [{"name": "first", "column": 0}, {"name": "third", "column": 2}],
    }))
    assert result == {"first": "", "third": 42}


@pytest.mark.parametrize("original", [b"a\n1 2\n", b"a b\n1 2 3\n"])
def test_dat_rejects_incomplete_header_without_overwriting_original(tmp_path, original):
    path = tmp_path / "input.dat"
    path.write_bytes(original)
    with pytest.raises(ValueError, match="DAT header contains an empty column name"):
        _write_dat_cells(path, [(0, 0, 9)], header=True)
    assert path.read_bytes() == original


def test_dat_rejects_explicit_empty_header_name(tmp_path):
    path = tmp_path / "input.dat"
    with pytest.raises(ValueError, match="DAT header contains an empty column name"):
        _write_dat_cells(path, [(0, 0, 1), (0, 1, 2)], header=True, columns=["a", ""])
    assert not path.exists()
