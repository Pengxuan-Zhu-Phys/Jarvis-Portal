"""Shared infrastructure for Jarvis-Portal (not HEP-version-specific).

Adapters and the ``IORegistry`` container live here / under ``adapters/``.
Version-specific *interface* entry points live in ``jarvis_portal.v1`` and
``jarvis_portal.v2`` and must not be shared.
"""

from __future__ import annotations

from jarvis_portal.core.registry import (
    ENTRY_POINT_GROUP,
    IOAdapter,
    IORegistry,
    MissingAdapterError,
    discover_entry_points,
    normalize_direction,
    normalize_format,
)

__all__ = [
    "ENTRY_POINT_GROUP",
    "IOAdapter",
    "IORegistry",
    "MissingAdapterError",
    "discover_entry_points",
    "normalize_direction",
    "normalize_format",
]
