"""V2-only registry factories and singleton accessors.

Interface layer is intentionally separate from ``jarvis_portal.v1.registry``.
Shares only adapters (via builtins) and the core ``IORegistry`` container.
"""

from __future__ import annotations

from collections.abc import Iterable

from jarvis_portal.core.registry import (
    ENTRY_POINT_GROUP,
    IOAdapter,
    IORegistry,
    discover_entry_points,
)

# V2 product surface: base formats + HEP calculator formats.
EXPOSED_FORMATS = frozenset(
    {
        "json",
        "csv",
        "tsv",
        "dat",
        "wolfram",
        "text",
        "slha",
        "xslha",
        "yaml",
        "mg5runcard",
        "pythia8card",
        "mg5banner",
        "lhe",
        "hepmc",
    }
)

_DEFAULT_REGISTRY: IORegistry | None = None


def create_default_registry() -> IORegistry:
    from jarvis_portal.v2.builtins import register_builtins

    registry = IORegistry()
    register_builtins(registry)
    return registry


def create_entry_point_registry(
    *,
    group: str = ENTRY_POINT_GROUP,
    include_builtins: bool = True,
    on_error: str = "warn",
    allowed_formats: Iterable[str] | None = EXPOSED_FORMATS,
) -> IORegistry:
    """Build a registry using the V2 format allow-list by default."""
    registry = create_default_registry() if include_builtins else IORegistry()
    discover_entry_points(
        registry,
        group=group,
        override=True,
        on_error=on_error,
        allowed_formats=allowed_formats,
    )
    return registry


def default_registry() -> IORegistry:
    global _DEFAULT_REGISTRY
    if _DEFAULT_REGISTRY is None:
        _DEFAULT_REGISTRY = create_default_registry()
    return _DEFAULT_REGISTRY


def register(
    format_name: str,
    adapter: IOAdapter,
    direction: str | None = None,
    *,
    override: bool = False,
) -> None:
    default_registry().register(format_name, adapter, direction, override=override)


def get(format_name: str, direction: str) -> IOAdapter:
    return default_registry().get(format_name, direction)


def available_formats(direction: str | None = None) -> list[str]:
    return default_registry().available_formats(direction)


def reset_default_registry_for_tests() -> None:
    """Test isolation only."""
    global _DEFAULT_REGISTRY
    _DEFAULT_REGISTRY = None
