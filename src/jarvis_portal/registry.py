"""Backward-compatible facade.

- Shared container/types: re-exported from ``jarvis_portal.core.registry``
- Product factories (``create_*``, singleton ``get``/``register``): **V1 surface**

New V2 code must use ``jarvis_portal.v2`` instead of these factory functions.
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

# Historical top-level factories stay on the V1 product surface so installed V1
# HEP packages keep working without code changes.
from jarvis_portal.v1.registry import (
    EXPOSED_FORMATS,
    available_formats,
    create_default_registry,
    create_entry_point_registry,
    default_registry,
    get,
    register,
)

__all__ = [
    "ENTRY_POINT_GROUP",
    "EXPOSED_FORMATS",
    "IOAdapter",
    "IORegistry",
    "MissingAdapterError",
    "available_formats",
    "create_default_registry",
    "create_entry_point_registry",
    "default_registry",
    "discover_entry_points",
    "get",
    "normalize_direction",
    "normalize_format",
    "register",
]
