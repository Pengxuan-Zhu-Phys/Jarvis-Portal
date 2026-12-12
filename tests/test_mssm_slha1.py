from __future__ import annotations

import asyncio
import math

import pyslha
import pytest

from jarvis_portal.adapters.mssm_slha1 import project_mssm_slha1
from jarvis_portal.context import IOContext
from jarvis_portal.v2 import create_default_registry


def _matrix_block(name: str, rows: list[list[float]]) -> list[str]:
    return [
        f"Block {name}",
        *(
            f"  {row} {column} {value}"
            for row, values in enumerate(rows, 1)
            for column, value in enumerate(values, 1)
        ),
    ]


def _spectrum(second_generation: tuple[float, float] = (1.0, 0.0)) -> str:
    lines = [
        "Block SPINFO",
        "  1 test generator",
        "Block MODSEL",
        "  4 0",
        "  5 0",
        "  6 0",
        "Block HMIX",
        "  11 -0.125",
        "Block MASS",
        "  1000022 -200",
    ]
    for species in ((2, 4, 6), (1, 3, 5), (11, 13, 15)):
        labels = [1_000_000 + pdg for pdg in species] + [2_000_000 + pdg for pdg in species]
        lines.extend(
            f"  {pdg} {mass}"
            for pdg, mass in zip(labels, (1300, 1500, 900, 1400, 1000, 800), strict=True)
        )
    lines.extend(("  1000012 610", "  1000014 620", "  1000016 630"))
    left, right = second_generation
    mixing = [
        [0, left, 0, 0, right, 0],
        [0, 0, 0, 1, 0, 0],
        [0, 0, 0.6, 0, 0, 0.8],
        [0, -right, 0, 0, left, 0],
        [1, 0, 0, 0, 0, 0],
        [0, 0, -0.8, 0, 0, 0.6],
    ]
    for name in ("USQMIX", "DSQMIX", "SELMIX"):
        lines.extend(_matrix_block(name, mixing))
    lines.extend(_matrix_block("SNUMIX", [[0, 1, 0], [0, 0, 1], [1, 0, 0]]))
    for name in ("NMIX", "UMIX", "VMIX"):
        lines.extend(_matrix_block(name, [[1]]))
    lines.extend(("DECAY 25 4.0E-3", "  1.0 2 5 -5"))
    return "\n".join(lines) + "\n"


def test_mssm_projection_relabels_masses_and_preserves_signed_neutralino() -> None:
    projected = project_mssm_slha1(_spectrum())
    blocks = pyslha.readSLHA(projected).blocks
    for name in ("STOPMIX", "SBOTMIX", "STAUMIX"):
        assert [blocks[name][key] for key in ((1, 1), (1, 2), (2, 1), (2, 2))] == pytest.approx(
            [-0.8, 0.6, 0.6, 0.8]
        )
    assert blocks["MASS"][1000002] == 1000
    assert blocks["MASS"][2000002] == 1500
    assert blocks["MASS"][1000006] == 800
    assert blocks["MASS"][2000006] == 900
    assert [blocks["MASS"][pdg] for pdg in (1000012, 1000014, 1000016)] == [630, 610, 620]
    assert blocks["MASS"][1000022] == -200
    assert blocks["ALPHA"][None] == pytest.approx(-0.125)
    assert "USQMIX" not in blocks and "DECAY" not in projected
    assert project_mssm_slha1(projected) == projected


@pytest.mark.parametrize(
    ("components", "expected_lr_masses"),
    [
        ((-0.8, 0.6), (1300, 1400)),
        ((0.6, -0.8), (1400, 1300)),
        ((2**-0.5, 2**-0.5), (1300, 1400)),
    ],
)
def test_light_generation_mass_labels_follow_left_component(
    components: tuple[float, float], expected_lr_masses: tuple[int, int]
) -> None:
    projected = project_mssm_slha1(_spectrum(components))
    masses = pyslha.readSLHA(projected).blocks["MASS"]
    for pdg in (4, 3, 13):
        assert (masses[1_000_000 + pdg], masses[2_000_000 + pdg]) == expected_lr_masses


@pytest.mark.parametrize(
    ("example", "replacement", "message"),
    [
        ("  6 0", "  6 1", "flavour conserving"),
        ("  1 test generator", "  1 test generator\n  4 failed point", "SPINFO error"),
        ("Block HMIX", "Block IMHMIX\n  1 0.1\nBlock HMIX", "imaginary entries"),
        ("  1000002 1300", "  1000002 -1300", "Unphysical sfermion mass"),
    ],
)
def test_mssm_projection_rejects_invalid_spectra(
    example: str,
    replacement: str,
    message: str,
) -> None:
    with pytest.raises(ValueError, match=message):
        project_mssm_slha1(_spectrum().replace(example, replacement, 1))


def _convert(path):
    action = {"type": "ConvertToSLHA1", "model": "MSSM"}
    adapter = create_default_registry().get("SLHA", "input")
    asyncio.run(adapter.write_input(IOContext(), {"path": str(path), "actions": [action]}, {}))
    return path.read_text()


def test_convert_retains_running_grid_and_unique_alpha(tmp_path):
    grid = "Block GAUGE Q=1.0D+02\n  1 .42\nBlock GAUGE Q=1000\n  1 .45\n"
    spectrum = _spectrum().replace("Block HMIX\n", "Block HMIX Q=1000\n")
    spectrum += "Block HMIX Q=100\n  11 -1.25D-1\n" + grid
    path = tmp_path / "in.slha"
    path.write_text(spectrum)
    result = _convert(path)
    assert grid in result
    assert "Block HMIX Q=1000" in result and "Block HMIX Q=100\n" in result
    assert float(pyslha.readSLHA(result).blocks["ALPHA"][None]) == -0.125
    # An explicit pole angle resolves differing running values of HMIX[11].
    path.write_text(spectrum.replace("-1.25D-1", "-0.16") + "Block ALPHA\n  -0.18\n")
    assert "Block ALPHA\n  -0.18\n" in _convert(path)


def test_convert_printed_rotation_is_consistent_in_both_rows(tmp_path):
    # cos and sin have unequal printed precision. The second row has the
    # opposite sign convention, with a mass ordering that swaps the rows.
    spectrum = (
        _spectrum((0.7071, 0.7071))
        .replace("3 3 0.6", "3 3 0.7071")
        .replace("3 6 0.8", "3 6 0.707107")
        .replace("6 3 -0.8", "6 3 -7.071D-1")
        .replace("6 6 0.6", "6 6 0.707107")
    )
    path = tmp_path / "in.slha"
    path.write_text(spectrum)
    blocks = pyslha.readSLHA(_convert(path)).blocks
    for name in ("STOPMIX", "SBOTMIX", "STAUMIX"):
        a, b, c, d = (blocks[name][ij] for ij in ((1, 1), (1, 2), (2, 1), (2, 2)))
        assert [a, b, c, d] == pytest.approx([-0.7071, 0.707107, 0.7071, 0.707107], abs=0.00005)
        assert math.hypot(a, b) == pytest.approx(1, abs=1e-9)
        assert abs(a * c + b * d) < 1e-9
    assert blocks["MASS"][1000004] == 1300
    assert blocks["MASS"][2000004] == 1400


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ("Block MODSEL", "Block MODSEL\n  3 1", "non-MSSM"),
        ("1 test generator", "1 test generator\n  +04 fatal", "SPINFO error"),
        ("Block HMIX", "Block HMIX Q=100\n  11 -0.16\nBlock HMIX Q=1000", "Ambiguous HMIX"),
        (
            "Block HMIX",
            "Block GAUGE Q=1D2\n  1 .42\nBlock GAUGE Q=100\n  1 .43\nBlock HMIX",
            "Ambiguous repeated BLOCK GAUGE",
        ),
        (
            "Block HMIX",
            "Block IMHMIX Q=10\n  1 .1\nBlock IMHMIX Q=20\n  1 0\nBlock HMIX",
            "imaginary entries",
        ),
        ("Block MASS", "Block MASS Q=100\n  25 125\nBlock MASS Q=200", "repeated BLOCK MASS"),
        ("3 3 0.6", "3 3 0.660000", "not real orthogonal"),
        ("3 6 0.8", "3 6 -0.8", "not real orthogonal"),
        ("1 1 0\n  1 2 1.0", "1 1 0.01\n  1 2 1.0", "not real orthogonal|intergenerational"),
    ],
)
def test_invalid_spectrum_fails_before_writing(tmp_path, old, new, message):
    path = tmp_path / "spectrum.slha"
    original = _spectrum()
    assert old in original
    invalid = original.replace(old, new, 1)
    path.write_text(invalid)
    with pytest.raises(ValueError, match=message):
        _convert(path)
    assert path.read_text() == invalid


def test_extra_digits_do_not_hide_a_nonunit_rotation(tmp_path):
    path = tmp_path / "in.slha"
    invalid = _spectrum((0.7071, 0.7071)).replace("0.7071", "0.70710000")
    path.write_text(invalid)
    with pytest.raises(ValueError, match="orthogonal"):
        _convert(path)
    assert path.read_text() == invalid


def test_rounding_can_print_one_small_coefficient_as_zero(tmp_path):
    # Both rows come from the same small rotation. One program field prints
    # fewer digits than its partner; the explicitly rounded zero has precision.
    s = _spectrum().replace("3 3 0.6", "3 3 0.99999998").replace("3 6 0.8", "3 6 0.000")
    s = s.replace("6 3 -0.8", "6 3 -2.0000D-4").replace("6 6 0.6", "6 6 0.99999998")
    path = tmp_path / "in.slha"
    path.write_text(s)
    stop = pyslha.readSLHA(_convert(path)).blocks["STOPMIX"]
    assert stop[1, 1] == pytest.approx(-0.0002, abs=1e-8)
    assert stop[2, 2] == pytest.approx(0.0002, abs=1e-8)
