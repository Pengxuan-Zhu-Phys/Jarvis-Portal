"""Backward-compatible builtins entry (V1 surface).

V2 code must use ``jarvis_portal.v2.builtins.register_builtins`` instead.
"""

from __future__ import annotations

from jarvis_portal.v1.builtins import register_builtins

__all__ = ["register_builtins"]
