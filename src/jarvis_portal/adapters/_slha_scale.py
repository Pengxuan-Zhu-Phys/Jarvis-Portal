"""Read the optional renormalization scale on a BLOCK header."""

import re
from decimal import Decimal, InvalidOperation

_SCALE = re.compile(r"\bQ\s*=\s*(\S+)", re.IGNORECASE)


def block_scale(header: str) -> str | None:
    match = _SCALE.search(header.partition("#")[0])
    return match[1] if match else None


def scale_number(value: object) -> Decimal:
    try:
        scale = Decimal(str(value).upper().replace("D", "E"))
    except InvalidOperation:
        raise ValueError(f"Invalid SLHA scale {value!r}") from None
    if not scale.is_finite():
        raise ValueError(f"Invalid SLHA scale {value!r}")
    return scale
