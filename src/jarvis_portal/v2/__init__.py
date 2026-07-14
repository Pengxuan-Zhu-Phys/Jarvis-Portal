"""Jarvis-HEP **V2** product surface for Portal IO.

Includes SLHA / xSLHA on the default exposure list (pyslha/xslha are core deps).
Do not import this from V1 code paths.
"""

from __future__ import annotations

from jarvis_portal.v2.registry import (
    EXPOSED_FORMATS,
    available_formats,
    create_default_registry,
    create_entry_point_registry,
    default_registry,
    get,
    register,
)

__all__ = [
    "EXPOSED_FORMATS",
    "available_formats",
    "create_default_registry",
    "create_entry_point_registry",
    "default_registry",
    "get",
    "register",
]
