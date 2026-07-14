"""SLHA adapter integration (shared adapter; used by V2 surface)."""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from jarvis_portal.adapters.slha import SLHAAdapter
from jarvis_portal.context import IOContext
from jarvis_portal.v2 import create_default_registry

MINIMAL_SLHA = """\
Block MASS
   25  125.0  # higgs
Block MINPAR
   1   0.1
"""


def test_slha_write_replace_and_read(tmp_path: Path):
    path = tmp_path / "card.slha"
    path.write_text(MINIMAL_SLHA, encoding="utf-8")
    adapter = SLHAAdapter()
    context = IOContext()

    async def _run():
        await adapter.write_input(
            context,
            {
                "path": str(path),
                "operations": [
                    {"op": "set", "name": "mH", "block": "MASS", "entry": 25, "value": 126.5},
                ],
            },
            {"mH": 126.5},
        )
        return await adapter.read_output(
            context,
            {
                "path": str(path),
                "variables": [
                    {"name": "mH", "block": "MASS", "entry": 25},
                ],
            },
        )

    observables = asyncio.run(_run())
    assert float(observables["mH"]) == pytest.approx(126.5)


def test_v2_registry_get_slha():
    registry = create_default_registry()
    adapter = registry.get("SLHA", "input")
    assert adapter.format_name == "SLHA"
    adapter_out = registry.get("SLHA", "output")
    assert adapter_out.format_name == "SLHA"
