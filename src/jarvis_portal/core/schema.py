"""Package resources for the built-in calculator IO adapters."""

from __future__ import annotations

import json
from importlib.resources import files
from typing import Any


class BuiltinSchema:
    format_name: str

    def schema_for(self, direction: str) -> dict[str, Any]:
        """Load the selected direction's Draft 2020-12 schema from this installation."""
        resource = files("jarvis_portal").joinpath(
            "schemas", direction, f"{self.format_name.lower()}.json"
        )
        return json.loads(resource.read_text(encoding="utf-8"))
