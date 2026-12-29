"""Register V2 document, generator and event data formats."""

from __future__ import annotations

from jarvis_portal.adapters.cards import MG5BannerAdapter, MG5RunCardAdapter, Pythia8CardAdapter
from jarvis_portal.adapters.csv import CsvAdapter
from jarvis_portal.adapters.dat import DatAdapter
from jarvis_portal.adapters.hepmc import HepMCAdapter
from jarvis_portal.adapters.json import JsonAdapter
from jarvis_portal.adapters.lhe import LHEAdapter
from jarvis_portal.adapters.text import TextAdapter
from jarvis_portal.adapters.tsv import TsvAdapter
from jarvis_portal.adapters.wolfram import WolframAdapter
from jarvis_portal.adapters.yaml import YamlAdapter
from jarvis_portal.core.registry import IORegistry


def register_builtins(registry: IORegistry) -> IORegistry:
    """Register formats exposed on the V2 default surface."""
    registry.register("JSON", JsonAdapter(), "both")
    registry.register("CSV", CsvAdapter(), "both")
    registry.register("TSV", TsvAdapter(), "both")
    registry.register("DAT", DatAdapter(), "both")
    registry.register("Wolfram", WolframAdapter(), "both")
    registry.register("Text", TextAdapter(), "input")
    for adapter in (
        YamlAdapter,
        MG5RunCardAdapter,
        Pythia8CardAdapter,
        MG5BannerAdapter,
        LHEAdapter,
        HepMCAdapter,
    ):
        registry.register(adapter.format_name, adapter())
    _register_hep_formats(registry)
    return registry


def _register_hep_formats(registry: IORegistry) -> None:
    """Register SLHA/xSLHA adapters. Import errors surface at call time if deps missing."""
    from jarvis_portal.adapters.slha import SLHAAdapter
    from jarvis_portal.adapters.xslha import XSLHAAdapter

    # Core deps: pyslha / xslha ship with Jarvis-HEP-Portal by default.
    registry.register("SLHA", SLHAAdapter(), "both")
    registry.register("xSLHA", XSLHAAdapter(), "output")
