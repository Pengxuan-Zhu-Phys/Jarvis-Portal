from __future__ import annotations

import pyslha
import pytest

from jarvis_portal.adapters.mssm_slha1 import project_mssm_slha1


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
