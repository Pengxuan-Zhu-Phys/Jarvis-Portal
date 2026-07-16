"""xSLHA adapter tests (output-only; exposed on V2 surface).

Primary fixture: SPheno Georgi-Machacek spectrum
``examples/formats/xslha/SPheno.spc.GM@SPhenoGM``.
"""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from jarvis_portal.adapters.xslha import XSLHAAdapter
from jarvis_portal.context import IOContext
from jarvis_portal.core.registry import MissingAdapterError
from jarvis_portal.v2 import create_default_registry

ROOT = Path(__file__).resolve().parents[1]
SPHENO_GM = ROOT / "examples" / "formats" / "xslha" / "SPheno.spc.GM@SPhenoGM"

# Ground truth from SPheno.spc.GM@SPhenoGM.
MASS_HH1 = 66.9955873
MASS_HH2 = 124.805009
MINPAR_LAM2 = 0.180888642
WIDTH_HH1 = 7.00892957e-05
WIDTH_HH2 = 4.02268736e-03
BR_HH2_BB = 0.574560898
BR_HH1_GAMGAM = 1.0
YU_33 = 1.03398636
WIDTH1L_HH1 = 8.08072942e-05
WIDTH1L_HH2 = 6.63065862e-03
BR1L_HH2_BB = 0.842188094


def test_v2_registry_get_xslha_output_only():
    registry = create_default_registry()
    adapter = registry.get("xSLHA", "output")
    assert adapter.format_name == "xSLHA"

    with pytest.raises(MissingAdapterError):
        # xSLHA is output-only; input direction must not resolve.
        registry.get("xSLHA", "input")


def test_xslha_write_input_not_supported():
    adapter = XSLHAAdapter()
    context = IOContext()

    with pytest.raises(NotImplementedError, match="not currently supported"):
        asyncio.run(
            adapter.write_input(
                context,
                {"path": "unused.slha"},
                {},
            )
        )


def test_xslha_read_spheno_gm_blocks():
    assert SPHENO_GM.is_file(), f"missing fixture: {SPHENO_GM}"
    adapter = XSLHAAdapter()
    context = IOContext()

    observables = asyncio.run(
        adapter.read_output(
            context,
            {
                "path": str(SPHENO_GM),
                "variables": [
                    {"name": "mh1", "block": "MASS", "entry": 25},
                    {"name": "mh2", "block": "MASS", "entry": 35},
                    {"name": "lam2", "block": "MINPAR", "entry": 2},
                    {"name": "yt", "block": "YU", "entry": [3, 3]},
                ],
            },
        )
    )

    assert float(observables["mh1"]) == pytest.approx(MASS_HH1)
    assert float(observables["mh2"]) == pytest.approx(MASS_HH2)
    assert float(observables["lam2"]) == pytest.approx(MINPAR_LAM2)
    assert float(observables["yt"]) == pytest.approx(YU_33)


def test_xslha_read_spheno_gm_decays():
    adapter = XSLHAAdapter()
    context = IOContext()

    observables = asyncio.run(
        adapter.read_output(
            context,
            {
                "path": str(SPHENO_GM),
                "variables": [
                    {"name": "h1_width", "block": "DECAY", "entry": 25},
                    {"name": "h2_width", "block": "DECAY", "entry": 35},
                    {"name": "h1_to_gamgam", "block": "DECAY", "entry": [25, 22, 22]},
                    {"name": "h2_to_bb", "block": "DECAY", "entry": [35, 5, -5]},
                    {"name": "h2_missing_mode", "block": "DECAY", "entry": [35, 999, -999]},
                ],
            },
        )
    )

    assert float(observables["h1_width"]) == pytest.approx(WIDTH_HH1)
    assert float(observables["h2_width"]) == pytest.approx(WIDTH_HH2)
    assert float(observables["h1_to_gamgam"]) == pytest.approx(BR_HH1_GAMGAM)
    assert float(observables["h2_to_bb"]) == pytest.approx(BR_HH2_BB)
    assert float(observables["h2_missing_mode"]) == pytest.approx(0.0)


def test_xslha_read_spheno_gm_decay1l():
    adapter = XSLHAAdapter()
    context = IOContext()

    observables = asyncio.run(
        adapter.read_output(
            context,
            {
                "path": str(SPHENO_GM),
                "variables": [
                    {"name": "h1_width_1l", "block": "DECAY1L", "entry": 25},
                    {"name": "h2_width_1l", "block": "DECAY1L", "entry": 35},
                    {"name": "h2_to_bb_1l", "block": "DECAY1L", "entry": [35, -5, 5]},
                ],
            },
        )
    )

    assert float(observables["h1_width_1l"]) == pytest.approx(WIDTH1L_HH1)
    assert float(observables["h2_width_1l"]) == pytest.approx(WIDTH1L_HH2)
    assert float(observables["h2_to_bb_1l"]) == pytest.approx(BR1L_HH2_BB)


def test_xslha_read_block_name_case_insensitive():
    """Adapter uppercases block names before lookup."""
    adapter = XSLHAAdapter()
    context = IOContext()

    observables = asyncio.run(
        adapter.read_output(
            context,
            {
                "path": str(SPHENO_GM),
                "variables": [
                    {"name": "mh1", "block": "mass", "entry": 25},
                    {"name": "mh2", "block": "Mass", "entry": 35},
                ],
            },
        )
    )

    assert float(observables["mh1"]) == pytest.approx(MASS_HH1)
    assert float(observables["mh2"]) == pytest.approx(MASS_HH2)


def test_xslha_read_missing_block_raises():
    adapter = XSLHAAdapter()
    context = IOContext()

    with pytest.raises(KeyError):
        asyncio.run(
            adapter.read_output(
                context,
                {
                    "path": str(SPHENO_GM),
                    "variables": [
                        {"name": "x", "block": "NO_SUCH_BLOCK", "entry": 1},
                    ],
                },
            )
        )


def test_xslha_read_tiny_example_file():
    """Keep coverage of the small hand-written output.xslha sample."""
    path = ROOT / "examples" / "formats" / "xslha" / "output.xslha"
    adapter = XSLHAAdapter()
    context = IOContext()

    observables = asyncio.run(
        adapter.read_output(
            context,
            {
                "path": str(path),
                "variables": [
                    {"name": "mh", "block": "MASS", "entry": 25},
                    {"name": "h_width", "block": "DECAY", "entry": 25},
                    {"name": "h_to_bb", "block": "DECAY", "entry": [25, 5, -5]},
                    {"name": "h_width_1l", "block": "DECAY1L", "entry": 25},
                ],
            },
        )
    )

    assert float(observables["mh"]) == pytest.approx(125.1)
    assert float(observables["h_width"]) == pytest.approx(4.07e-3)
    assert float(observables["h_to_bb"]) == pytest.approx(0.58)
    assert float(observables["h_width_1l"]) == pytest.approx(4.08e-3)
