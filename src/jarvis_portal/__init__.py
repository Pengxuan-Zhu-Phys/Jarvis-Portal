"""Jarvis-Portal public package.

Top-level product factories (``create_*``, ``get``, ``register``) are the **V1**
surface for backward compatibility with Jarvis-HEP V1.

Jarvis-HEP V2 must import the V2 surface explicitly::

    from jarvis_portal.v2 import create_entry_point_registry

Shared pieces (adapters, ``IOContext``, ``IORegistry`` container) live under
``adapters/``, ``context``, and ``core/``.
"""

from jarvis_portal import wolframdict
from jarvis_portal._version import __version__
from jarvis_portal.context import IOContext
from jarvis_portal.core.registry import (
    ENTRY_POINT_GROUP,
    IOAdapter,
    IORegistry,
    MissingAdapterError,
    discover_entry_points,
)
from jarvis_portal.v1.registry import (
    EXPOSED_FORMATS,
    available_formats,
    create_default_registry,
    create_entry_point_registry,
    get,
    register,
)

__all__ = [
    "ENTRY_POINT_GROUP",
    "EXPOSED_FORMATS",
    "IOAdapter",
    "IOContext",
    "IORegistry",
    "MissingAdapterError",
    "__version__",
    "available_formats",
    "create_default_registry",
    "create_entry_point_registry",
    "discover_entry_points",
    "get",
    "register",
    "wolframdict",
]
