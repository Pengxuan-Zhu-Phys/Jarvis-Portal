"""SLHA adapter tests (shared adapter; exposed on V2 surface).

Uses the real SPheno Georgi-Machacek spectrum file under examples/formats/xslha/
as the primary fixture, plus a small in-memory card for action edge cases.
"""

from __future__ import annotations

import asyncio
import shutil
from pathlib import Path

import pytest

from jarvis_portal.adapters.slha import SLHAAdapter
from jarvis_portal.context import IOContext
from jarvis_portal.v2 import create_default_registry

ROOT = Path(__file__).resolve().parents[1]
SPHENO_GM = ROOT / "examples" / "formats" / "xslha" / "SPheno.spc.GM@SPhenoGM"

# Ground truth from SPheno.spc.GM@SPhenoGM (SPhenoSARAH GM output).
MASS_HH1 = 66.9955873
MASS_HH2 = 124.805009
MINPAR_LAM2 = 0.180888642
MINPAR_MH1IN = 124.805009
MINPAR_SH = 0.281485998
WIDTH_HH1 = 7.00892957e-05
WIDTH_HH2 = 4.02268736e-03
BR_HH2_BB = 0.574560898
BR_HH1_GAMGAM = 1.0
YU_33 = 1.03398636

MINIMAL_SLHA = """\
Block MASS
   25  125.0  # higgs
Block MINPAR
   1   0.1
   3   @TB@
"""

# A FlexibleSUSY-style input card: placeholders only, no MASS block, and comments
# that a Replace-only write must preserve. Mirrors the `jportal man slha` example.
TEMPLATE_CARD = """\
Block MINPAR                 # Input parameters
    3   >>>>>Tb<<<<<         # TanBeta
Block MSOFTIN
     1     >>>>>M1<<<<<      # MassB
     2     >>>>>M2<<<<<      # MassWB
"""


def _copy_spheno(tmp_path: Path) -> Path:
    assert SPHENO_GM.is_file(), f"missing fixture: {SPHENO_GM}"
    dest = tmp_path / "SPheno.spc.GM"
    shutil.copyfile(SPHENO_GM, dest)
    return dest


def test_v2_registry_get_slha():
    registry = create_default_registry()
    adapter = registry.get("SLHA", "input")
    assert adapter.format_name == "SLHA"
    adapter_out = registry.get("SLHA", "output")
    assert adapter_out.format_name == "SLHA"


def test_slha_read_spheno_gm_mass_and_minpar():
    adapter = SLHAAdapter()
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
                    {"name": "mh1in", "block": "MINPAR", "entry": 10},
                    {"name": "sH", "block": "MINPAR", "entry": 14},
                    {"name": "yt", "block": "YU", "entry": [3, 3]},
                ],
            },
        )
    )

    assert float(observables["mh1"]) == pytest.approx(MASS_HH1)
    assert float(observables["mh2"]) == pytest.approx(MASS_HH2)
    assert float(observables["lam2"]) == pytest.approx(MINPAR_LAM2)
    assert float(observables["mh1in"]) == pytest.approx(MINPAR_MH1IN)
    assert float(observables["sH"]) == pytest.approx(MINPAR_SH)
    assert float(observables["yt"]) == pytest.approx(YU_33)


def test_slha_read_spheno_gm_decays():
    adapter = SLHAAdapter()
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


def test_slha_write_slha_action_values_from_data_on_spheno_gm(tmp_path: Path):
    path = _copy_spheno(tmp_path)
    adapter = SLHAAdapter()
    context = IOContext()

    async def _run():
        await adapter.write_input(
            context,
            {
                "path": str(path),
                "actions": [
                    {
                        "type": "SLHA",
                        "variables": [
                            {"name": "mh1in", "block": "MINPAR", "entry": 10, "value": 125.0},
                            {"name": "sH", "block": "MINPAR", "entry": 14, "value": 0.3},
                            {"name": "lam2", "block": "MINPAR", "entry": 2},  # value from data
                        ],
                    },
                ],
            },
            {"lam2": 0.25},
        )
        return await adapter.read_output(
            context,
            {
                "path": str(path),
                "variables": [
                    {"name": "mh1in", "block": "MINPAR", "entry": 10},
                    {"name": "sH", "block": "MINPAR", "entry": 14},
                    {"name": "lam2", "block": "MINPAR", "entry": 2},
                    # spectrum masses should be unchanged by MINPAR-only edits
                    {"name": "mh1", "block": "MASS", "entry": 25},
                ],
            },
        )

    observables = asyncio.run(_run())
    assert float(observables["mh1in"]) == pytest.approx(125.0)
    assert float(observables["sH"]) == pytest.approx(0.3)
    assert float(observables["lam2"]) == pytest.approx(0.25)
    assert float(observables["mh1"]) == pytest.approx(MASS_HH1)


def test_slha_write_slha_action_on_spheno_gm(tmp_path: Path):
    path = _copy_spheno(tmp_path)
    adapter = SLHAAdapter()
    context = IOContext()

    async def _run():
        await adapter.write_input(
            context,
            {
                "path": str(path),
                "actions": [
                    {
                        "type": "SLHA",
                        "variables": [
                            {"name": "lam2", "block": "MINPAR", "entry": 2, "value": 0.2},
                            {"name": "mHin", "block": "MINPAR", "entry": 12, "value": 400.0},
                        ],
                    },
                ],
            },
            {},
        )
        return await adapter.read_output(
            context,
            {
                "path": str(path),
                "variables": [
                    {"name": "lam2", "block": "MINPAR", "entry": 2},
                    {"name": "mHin", "block": "MINPAR", "entry": 12},
                ],
            },
        )

    observables = asyncio.run(_run())
    assert float(observables["lam2"]) == pytest.approx(0.2)
    assert float(observables["mHin"]) == pytest.approx(400.0)


def test_slha_write_replace_action_placeholder(tmp_path: Path):
    path = tmp_path / "card.slha"
    path.write_text(MINIMAL_SLHA, encoding="utf-8")
    adapter = SLHAAdapter()
    context = IOContext()

    async def _run():
        await adapter.write_input(
            context,
            {
                "path": str(path),
                "actions": [
                    {
                        "type": "Replace",
                        "variables": [
                            {"name": "tanbeta", "placeholder": "@TB@", "value": 10.0},
                        ],
                    },
                    {
                        "type": "SLHA",
                        "variables": [
                            {"name": "m0", "block": "MINPAR", "entry": 1, "value": 1000.0},
                        ],
                    },
                ],
            },
            {},
        )
        return await adapter.read_output(
            context,
            {
                "path": str(path),
                "variables": [
                    {"name": "tanbeta", "block": "MINPAR", "entry": 3},
                    {"name": "m0", "block": "MINPAR", "entry": 1},
                    {"name": "mH", "block": "MASS", "entry": 25},
                ],
            },
        )

    observables = asyncio.run(_run())
    assert float(observables["tanbeta"]) == pytest.approx(10.0)
    assert float(observables["m0"]) == pytest.approx(1000.0)
    assert float(observables["mH"]) == pytest.approx(125.0)


def test_slha_write_slha_action_value_from_data(tmp_path: Path):
    path = tmp_path / "card.slha"
    path.write_text(MINIMAL_SLHA.replace("   3   @TB@\n", ""), encoding="utf-8")
    adapter = SLHAAdapter()
    context = IOContext()

    async def _run():
        await adapter.write_input(
            context,
            {
                "path": str(path),
                "actions": [
                    {
                        "type": "SLHA",
                        "variables": [
                            {"name": "mH", "block": "MASS", "entry": 25},
                        ],
                    },
                ],
            },
            {"mH": 126.5},
        )
        return await adapter.read_output(
            context,
            {
                "path": str(path),
                "variables": [{"name": "mH", "block": "MASS", "entry": 25}],
            },
        )

    observables = asyncio.run(_run())
    assert float(observables["mH"]) == pytest.approx(126.5)


def test_slha_replace_only_write_keeps_unparsable_template_layout(tmp_path: Path):
    """A Replace-only write must not require (or re-serialize through) pyslha."""
    path = tmp_path / "LesHouches.in.lowMSSM_HinoLLP"
    path.write_text(TEMPLATE_CARD, encoding="utf-8")
    adapter = SLHAAdapter()
    context = IOContext(evaluate_expression=lambda expression, values: float(expression))

    observables = asyncio.run(
        adapter.write_input(
            context,
            {
                "path": str(path),
                "actions": [
                    {
                        "type": "Replace",
                        "variables": [
                            {"name": "M1", "placeholder": ">>>>>M1<<<<<"},
                            {"name": "M2", "placeholder": ">>>>>M2<<<<<", "expression": "2000"},
                            {"name": "Tb", "placeholder": ">>>>>Tb<<<<<", "expression": "7"},
                        ],
                    },
                ],
            },
            {"M1": -649.810526},
        )
    )
    written = path.read_text(encoding="utf-8")

    assert observables == {"M2": pytest.approx(2000.0), "Tb": pytest.approx(7.0)}
    assert written == (
        "Block MINPAR                 # Input parameters\n"
        "    3   7.00000000E+00         # TanBeta\n"
        "Block MSOFTIN\n"
        "     1     -6.49810526E+02      # MassB\n"
        "     2     2.00000000E+03      # MassWB\n"
    )


def test_slha_file_action_copies_the_upstream_card(tmp_path: Path):
    source = _copy_spheno(tmp_path)
    destination = tmp_path / "sdecay" / "flexiblesusy_spectrum.in"
    adapter = SLHAAdapter()
    context = IOContext()
    destination.parent.mkdir(parents=True)
    destination.write_text(MINIMAL_SLHA, encoding="utf-8")

    asyncio.run(
        adapter.write_input(
            context,
            {
                "path": str(destination),
                "actions": [{"type": "File", "source": "flexop"}],
            },
            {"flexop": str(source)},
        )
    )

    assert destination.read_text(encoding="utf-8") == SPHENO_GM.read_text(encoding="utf-8")


def test_slha_file_then_replace_and_slha_actions(tmp_path: Path):
    """File loads an upstream card; later Replace/SLHA still edit that content."""
    source = tmp_path / "upstream.slha"
    source.write_text(
        "Block MINPAR\n"
        "   1   0.1\n"
        "   3   @TB@\n"
        "Block MASS\n"
        "   25  125.0\n",
        encoding="utf-8",
    )
    destination = tmp_path / "input.slha"
    destination.write_text(MINIMAL_SLHA, encoding="utf-8")
    adapter = SLHAAdapter()
    context = IOContext()

    async def _run():
        await adapter.write_input(
            context,
            {
                "path": str(destination),
                "actions": [
                    {"type": "File", "source": "flexop"},
                    {
                        "type": "Replace",
                        "variables": [
                            {"name": "tanbeta", "placeholder": "@TB@", "value": 15.0},
                        ],
                    },
                    {
                        "type": "SLHA",
                        "variables": [
                            {"name": "m0", "block": "MINPAR", "entry": 1, "value": 800.0},
                        ],
                    },
                ],
            },
            {"flexop": str(source)},
        )
        return await adapter.read_output(
            context,
            {
                "path": str(destination),
                "variables": [
                    {"name": "tanbeta", "block": "MINPAR", "entry": 3},
                    {"name": "m0", "block": "MINPAR", "entry": 1},
                    {"name": "mH", "block": "MASS", "entry": 25},
                ],
            },
        )

    observables = asyncio.run(_run())
    assert float(observables["tanbeta"]) == pytest.approx(15.0)
    assert float(observables["m0"]) == pytest.approx(800.0)
    assert float(observables["mH"]) == pytest.approx(125.0)


def test_slha_write_block_can_follow_file_and_create_an_unindexed_scalar(tmp_path: Path):
    source = tmp_path / "spectrum.slha"
    spectrum = (
        "BLOCK MASS\n  25  125.0\n"
        "BLOCK HMIX Q= 2.0E+03\n  11  -2.0E-01\n"
        "DECAY 25 4.1E-03\n  1.0 2 5 -5\n"
    )
    source.write_text(spectrum, encoding="utf-8")
    destination = tmp_path / "sample" / "input.slha"
    adapter = SLHAAdapter()
    context = IOContext()
    spec = {
        "path": str(destination),
        "actions": [
            {"type": "File", "source": "spectrum"},
            {"type": "WriteBlock", "block": "alpha", "variables": [{"name": "alphaH"}]},
        ],
    }
    data = {"spectrum": str(source), "alphaH": -0.2}
    assert not destination.exists()
    asyncio.run(adapter.write_input(context, spec, data))
    asyncio.run(adapter.write_input(context, spec, data))

    assert source.read_text(encoding="utf-8") == spectrum
    assert destination.read_text(encoding="utf-8") == spectrum + "BLOCK ALPHA\n  -2.00000000E-01\n"
    observables = asyncio.run(
        adapter.read_output(
            context, {"path": str(destination), "variables": [{"name": "alphaH", "block": "ALPHA"}]}
        )
    )
    assert observables["alphaH"] == pytest.approx(-0.2)


@pytest.mark.parametrize(("extra", "scale"), [({}, "2.0E+03"), ({"scale": 500}, "5.00000000E+02")])
def test_slha_write_block_replaces_matrix_preserves_adjacent_sections_and_follows_order(
    tmp_path: Path, extra: dict, scale: str
):
    path = tmp_path / "input.slha"
    preceding = "BLOCK MASS\n  25 125.0 # Higgs\n\n"
    following = "# Width\nDECAY 25 4.1E-03\n  1.0 2 5 -5\n"
    path.write_text(
        preceding + "block STOPMIX Q=2.0E+03\n  1 1 1.0\n  2 2 1.0\n" + following,
        encoding="utf-8",
    )
    context = IOContext(evaluate_expression=lambda expression, data: data[expression] * 2)
    observables = asyncio.run(
        SLHAAdapter().write_input(
            context,
            {
                "path": str(path),
                "actions": [
                    {
                        "type": "WriteBlock",
                        "block": "stopmix",
                        "variables": [{"entry": [1, 2], "value": 0.6}],
                    },
                    {
                        "type": "WriteBlock",
                        "block": "STOPMIX",
                        "variables": [
                            {"entry": [2, 1], "name": "z21", "expression": "angle"},
                            {"entry": [2, 2], "value": 0.8},
                        ],
                        **extra,
                    },
                ],
            },
            {"angle": -0.3},
        )
    )
    assert observables == {"z21": -0.6}
    block = f"BLOCK STOPMIX Q= {scale}\n  2  1  -6.00000000E-01\n  2  2  8.00000000E-01\n"
    assert path.read_text(encoding="utf-8") == preceding + block + following


@pytest.mark.parametrize(
    ("source", "variables", "diagnostic"),
    [
        ("BLOCK MIX\n  1 1.0\n", [{"name": "not_present", "entry": 1}], "finite numeric value"),
        ("BLOCK MIX\n  1 1.0\n", [{"value": float("nan"), "entry": 1}], "finite numeric value"),
        ("BLOCK MIX\n  1 1.0\n", [{"value": 1, "entry": True}], "integer"),
        (
            "BLOCK MIX\n  1 1.0\n",
            [{"value": 1, "entry": 1}, {"value": 2, "entry": [1]}],
            "duplicate entry",
        ),
        ("BLOCK MIX\n  1 1.0\n", [{"value": 1}, {"value": 2, "entry": 2}], "unindexed scalar"),
        ("BLOCK MIX\n  1 1.0\nBLOCK mix Q=2\n  1 2.0\n", [{"value": 0, "entry": 1}], "ambiguous"),
    ],
)
def test_slha_write_block_invalid_input_leaves_destination_unchanged(
    tmp_path: Path, source: str, variables: list, diagnostic: str
):
    path = tmp_path / "input.slha"
    path.write_text(source, encoding="utf-8")
    with pytest.raises(ValueError, match=f"WriteBlock MIX: .*{diagnostic}"):
        asyncio.run(
            SLHAAdapter().write_input(
                IOContext(),
                {
                    "path": str(path),
                    "actions": [
                        {"type": "WriteBlock", "block": "ALPHA", "variables": [{"value": 0.25}]},
                        {"type": "WriteBlock", "block": "mix", "variables": variables},
                    ],
                },
                {},
            )
        )
    assert path.read_text(encoding="utf-8") == source


def test_slha1_requires_an_explicit_mssm_model(tmp_path: Path):
    path = tmp_path / "input.slha"
    path.write_text(MINIMAL_SLHA, encoding="utf-8")
    with pytest.raises(ValueError, match="ConvertToSLHA1 input action requires model: MSSM"):
        asyncio.run(
            SLHAAdapter().write_input(
                IOContext(),
                {"path": str(path), "actions": [{"type": "ConvertToSLHA1", "model": "NMSSM"}]},
                {},
            )
        )
    assert path.read_text(encoding="utf-8") == MINIMAL_SLHA


def test_slha_file_action_without_a_source_warns_and_keeps_the_card(tmp_path: Path):
    path = tmp_path / "card.slha"
    path.write_text(MINIMAL_SLHA, encoding="utf-8")
    warnings: list[str] = []

    class _Logger:
        def warning(self, message: str) -> None:
            warnings.append(message)

    adapter = SLHAAdapter()

    asyncio.run(
        adapter.write_input(
            IOContext(logger=_Logger()),
            {
                "path": str(path),
                "actions": [{"type": "File", "source": "flexop"}],
            },
            {},
        )
    )

    assert path.read_text(encoding="utf-8") == MINIMAL_SLHA
    assert len(warnings) == 1
    assert "flexop" in warnings[0]


def test_slha_read_missing_block_raises():
    adapter = SLHAAdapter()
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


def test_slha_read_missing_file_raises(tmp_path: Path):
    adapter = SLHAAdapter()
    context = IOContext()
    missing = tmp_path / "does-not-exist.slha"

    with pytest.raises(FileNotFoundError):
        asyncio.run(
            adapter.read_output(
                context,
                {
                    "path": str(missing),
                    "variables": [{"name": "mh", "block": "MASS", "entry": 25}],
                },
            )
        )


def test_slha_edit_input_only_card_keeps_other_scales_and_text(tmp_path):
    path = tmp_path / "in.slha"
    before = (
        "Block GAUGE Q= 100\n  1 0.42\n"
        "Block MinPar  # running input\n  +03   1.0D+01 # tan beta\n"
        "Block GAUGE Q= 1000\n  1 0.45\n"
    )
    path.write_text(before)
    registry = create_default_registry()
    action = {"type": "SLHA", "variables": [{"block": "minpar", "entry": 3, "value": 15}]}
    asyncio.run(
        registry.get("SLHA", "input").write_input(
            IOContext(), {"path": str(path), "actions": [action]}, {}
        )
    )
    assert path.read_text() == before.replace("1.0D+01", "1.50000000E+01")


@pytest.mark.parametrize("scale", [None, 1000, 2000])
def test_write_block_on_scale_grid_requires_one_match(tmp_path, scale):
    path = tmp_path / "in.slha"
    before = "BLOCK GAUGE Q=100\n  1 .42\nblock gauge Q=1.00D+03\n  1 .45\n"
    path.write_text(before)
    action = {"type": "WriteBlock", "block": "GAUGE", "variables": [{"entry": 1, "value": 0.46}]}
    if scale is not None:
        action["scale"] = scale
    write = create_default_registry().get("SLHA", "input").write_input
    request = write(IOContext(), {"path": str(path), "actions": [action]}, {})
    if scale == 1000:
        asyncio.run(request)
        assert path.read_text() == (
            "BLOCK GAUGE Q=100\n  1 .42\nBLOCK GAUGE Q= 1.00D+03\n  1  4.60000000E-01\n"
        )
    else:
        with pytest.raises(ValueError, match="ambiguous"):
            asyncio.run(request)
        assert path.read_text() == before


def test_slha_edit_rejects_ambiguous_block_or_entry(tmp_path):
    path = tmp_path / "card.slha"
    for before in ("BLOCK X Q=10\n 1 0\nBLOCK X Q=20\n 1 3\n", "BLOCK X\n 1 2\n +01 3\n"):
        path.write_text(before)
        with pytest.raises(ValueError, match="ambiguous|duplicate"):
            asyncio.run(
                create_default_registry()
                .get("SLHA", "input")
                .write_input(
                    IOContext(),
                    {
                        "path": str(path),
                        "actions": [
                            {"type": "SLHA", "variables": [{"block": "X", "entry": 1, "value": 9}]}
                        ],
                    },
                    {},
                )
            )
        assert path.read_text() == before


def test_slha_zero_expression_never_uses_fallback(tmp_path):
    path = tmp_path / "card.slha"
    path.write_text("@TB@")
    variable = dict(name="tb", placeholder="@TB@", expression=0)
    spec = dict(path=str(path), actions=[dict(type="Replace", variables=[variable])])
    adapter = SLHAAdapter()
    with pytest.raises(ValueError, match="evaluate_expression"):
        asyncio.run(adapter.write_input(IOContext(), spec, {"tb": 10}))
    assert path.read_text() == "@TB@"
    context = IOContext(evaluate_expression=lambda expr, data: float(expr))
    result = asyncio.run(adapter.write_input(context, spec, {"tb": 10}))
    assert result == {"tb": 0}
    assert path.read_text() == "0.00000000E+00"
