"""Project a real, flavour-conserving MSSM spectrum from SLHA2 to SLHA1."""

from __future__ import annotations

import math
from decimal import Decimal

from jarvis_portal.adapters._slha_scale import block_scale, scale_number

_SECTORS = (
    ("USQMIX", "STOPMIX", (1000002, 1000004, 1000006, 2000002, 2000004, 2000006)),
    ("DSQMIX", "SBOTMIX", (1000001, 1000003, 1000005, 2000001, 2000003, 2000005)),
    ("SELMIX", "STAUMIX", (1000011, 1000013, 1000015, 2000011, 2000013, 2000015)),
)
_SNEUTRINOS = (1000012, 1000014, 1000016)
_TOLERANCE = 1e-6
_SPECTRUM_BLOCKS = frozenset(
    "SPINFO MODSEL SMINPUTS MINPAR EXTPAR GAUGE YU YD YE AU AD AE ALPHA HMIX MSOFT "
    "NMIX UMIX VMIX".split()
)


# SLHA1 sections 2.5 and 3.2 allow these running parameters on a grid of Q.
_SINGLE_BLOCKS = (
    _SPECTRUM_BLOCKS.difference("HMIX GAUGE MSOFT AU AD AE YU YD YE".split())
    | {"MASS", "SNUMIX"}
    | {name for source, target, _ in _SECTORS for name in (source, target)}
)


def _number(value: str) -> float:
    number = float(value.replace("D", "E").replace("d", "e"))
    if not math.isfinite(number):
        raise ValueError("Nonfinite SLHA value")
    return number


def _read_blocks(text: str) -> list[tuple[str, list[str]]]:
    blocks = []
    scales: dict[str, set[Decimal | None]] = {}
    name = None
    for line in text.splitlines():
        fields = line.split("#", 1)[0].split()
        if fields and fields[0].upper() in ("BLOCK", "DECAY", "DECAY1L", "XSECTION"):
            name = None
            if fields[0].upper() == "BLOCK":
                if len(fields) < 2:
                    raise ValueError("Missing name in SLHA BLOCK header")
                name = fields[1].upper()
                token = block_scale(line)
                scale = scale_number(token) if token is not None else None
                seen = scales.setdefault(name, set())
                if seen and (
                    name in _SINGLE_BLOCKS or scale is None or None in seen or scale in seen
                ):
                    raise ValueError(f"Ambiguous repeated BLOCK {name}; select one spectrum scale")
                seen.add(scale)
                lines = [line]
                blocks.append((name, lines))
        elif name:
            lines.append(line)
    return blocks


def _entries(block: list[str]) -> list[list[str]]:
    return [fields for line in block[1:] if (fields := line.split("#", 1)[0].split())]


def _rounded_pair(
    rows: list[list[float]],
    pair: list[int],
    columns: tuple[int, int],
    printed: dict[tuple[int, int], str],
) -> tuple[float, float, float] | None:
    """Find a signed plane rotation inside all four printed rounding intervals."""
    i, j = pair
    lcol, rcol = columns
    a, b = rows[i][lcol], rows[i][rcol]
    c, d = rows[j][lcol], rows[j][rcol]
    det = math.copysign(1.0, a * d - b * c)
    # The two rows of a real orthogonal matrix are (x, y), det * (-y, x).
    # Each component has two measurements, which may have different precision.
    magnitudes = []
    signs = []
    for observations in (((i, lcol, 1), (j, rcol, det)), ((i, rcol, 1), (j, lcol, -det))):
        low, high = -1.0, 1.0
        for row, col, sign in observations:
            token = printed.get((row, col), "0").upper().replace("D", "E")
            center = sign * rows[row][col]
            radius = 0.0
            if "." in token or "E" in token:
                radius = float(Decimal("0.5").scaleb(Decimal(token).as_tuple().exponent))
            low = max(low, center - radius)
            high = min(high, center + radius)
        if low > high:
            return None
        # Reflect into the first quadrant to intersect the bounds with the unit circle.
        signs.append(1 if high >= -low else -1)
        small = max(low, -high, 0.0)
        large = max(high, -low)
        magnitudes.append((small, large))
    (xmin, xmax), (ymin, ymax) = magnitudes
    start = max(math.acos(xmax), math.asin(ymin))
    end = min(math.acos(xmin), math.asin(ymax))
    if start > math.nextafter(end, math.inf):
        return None
    angle = min(max(math.atan2(abs(b), abs(a)), start), end)
    if angle == math.pi / 4:
        # Keep exact ties stable when assigning the light-generation mass labels.
        return signs[0] * math.sqrt(0.5), signs[1] * math.sqrt(0.5), det
    return signs[0] * math.cos(angle), signs[1] * math.sin(angle), det


def _matrix(
    blocks: dict[str, list[str]], name: str, size: int
) -> tuple[list[list[float]], dict[tuple[int, int], str]]:
    if name not in blocks:
        raise ValueError(f"Missing MSSM mixing block {name}")
    rows = [[0.0] * size for _ in range(size)]
    printed = {}
    for i, j, value in _entries(blocks[name]):
        i, j = int(i) - 1, int(j) - 1
        if not 0 <= i < size or not 0 <= j < size or (i, j) in printed:
            raise ValueError(f"Invalid or duplicate index in {name}")
        printed[i, j] = value
        rows[i][j] = _number(value)
    return rows, printed


def _orthogonal(rows: list[list[float]]) -> bool:
    for i, row in enumerate(rows):
        for j in range(i + 1):
            dot = sum(a * b for a, b in zip(row, rows[j], strict=True))
            if not math.isclose(dot, float(i == j), abs_tol=_TOLERANCE, rel_tol=0.0):
                return False
    return True


def _check_charged_rotation(
    rows: list[list[float]],
    printed: dict[tuple[int, int], str],
    generations: list[list[int]],
    name: str,
) -> None:
    if _orthogonal(rows):
        return
    for g, pair in enumerate(generations):
        i, j = pair
        columns = (g, g + 3)
        if _orthogonal([[rows[row][col] for col in columns] for row in pair]):
            continue
        rotation = _rounded_pair(rows, pair, columns, printed)
        if rotation is None:
            raise ValueError(f"{name} is not real orthogonal for generation {g + 1}")
        x, y, det = rotation
        rows[i][g], rows[i][g + 3] = x, y
        rows[j][g], rows[j][g + 3] = -det * y, det * x
    if not _orthogonal(rows):
        raise ValueError(f"{name} is not real orthogonal")


def _check_model(blocks: dict[str, list[str]], sections: list[tuple[str, list[str]]]) -> None:
    for entry in _entries(blocks.get("SPINFO", [])):
        if int(entry[0]) == 4:
            raise ValueError(f"Spectrum generator reports an SPINFO error: {' '.join(entry[1:])}")
    for key, value in _entries(blocks.get("MODSEL", [])):
        if int(key) == 3 and _number(value) != 0:
            raise ValueError("MODSEL[3] selects non-MSSM particle content")
        if int(key) in (4, 5, 6) and _number(value) != 0:
            raise ValueError("Only R-parity, CP and flavour conserving MSSM spectra are supported")
    for name, block in sections:
        if name.startswith("IM") and any(
            abs(_number(row[-1])) > _TOLERANCE for row in _entries(block)
        ):
            raise ValueError(f"Cannot project nonzero imaginary entries in {name}")


def _alpha_block(sections: list[tuple[str, list[str]]]) -> list[str]:
    """Use a supplied ALPHA block or an unambiguous SARAH HMIX[11]."""
    for name, block in sections:
        if name == "ALPHA":
            return block
    angles = {
        _number(value)
        for name, block in sections
        if name == "HMIX"
        for key, value in _entries(block)
        if int(key) == 11
    }
    if len(angles) == 1:
        return ["Block ALPHA", f"  {angles.pop():.12e}"]
    if angles:
        raise ValueError("Ambiguous HMIX[11] at different scales; supply ALPHA")
    raise ValueError("Missing MSSM Higgs mixing angle in ALPHA or HMIX[11]")


def project_mssm_slha1(text: str) -> str:
    """Write an SLHA1 MSSM spectrum using the input's physical mass eigenstates.

    For the first two generations, label the state with the larger absolute
    left component L and its partner R. Equal magnitudes retain SLHA2 row
    order. The SLHA1 projection omits these generations' mixing angles.
    The third generation instead uses increasing mass and a 2-by-2 mixing
    matrix. The projection also reorders sneutrinos and keeps signed
    neutralino masses. The transformed file contains spectrum blocks.
    """
    sections = _read_blocks(text)
    blocks = dict(sections)
    _check_model(blocks, sections)
    for name in ("NMIX", "UMIX", "VMIX"):
        if not _entries(blocks.get(name, [])):
            raise ValueError(f"Missing MSSM mixing data in {name}")
    alpha = _alpha_block(sections)

    if "STOPMIX" in blocks:
        for _, name, _ in _SECTORS:
            if not _entries(blocks.get(name, [])):
                raise ValueError(f"Missing MSSM mixing data in {name}")
        return text if "ALPHA" in blocks else "\n".join((text.rstrip(), *alpha, ""))

    mass: dict[int, float] = {}
    for pdg, value in _entries(blocks.get("MASS", [])):
        label = int(pdg)
        if label in mass:
            raise ValueError(f"Duplicate MASS entry for PDG {label}")
        mass[label] = _number(value)
    mass_labels = (_SNEUTRINOS, *(sector[2] for sector in _SECTORS))
    for pdgs in mass_labels:
        for pdg in pdgs:
            if pdg not in mass:
                raise ValueError(f"Missing MASS entry for PDG {pdg}")

    output_mass = mass.copy()
    mixing_blocks = []
    for source, target, pdgs in _SECTORS:
        rows, printed = _matrix(blocks, source, 6)
        generations: list[list[int]] = [[], [], []]
        for i, amplitudes in enumerate(rows):
            generation = max(range(3), key=lambda g: amplitudes[g] ** 2 + amplitudes[g + 3] ** 2)
            if any(
                abs(value) > _TOLERANCE
                for column, value in enumerate(amplitudes)
                if column % 3 != generation
            ):
                raise ValueError(f"{source} state {i + 1} has intergenerational mixing")
            if mass[pdgs[i]] <= 0:
                raise ValueError(f"Unphysical sfermion mass in {source}")
            generations[generation].append(i)
        if any(len(pair) != 2 for pair in generations):
            raise ValueError(f"{source} must have two eigenstates per generation")

        _check_charged_rotation(rows, printed, generations, source)
        for generation, pair in enumerate(generations):
            if generation < 2:
                left, right = sorted(pair, key=lambda i: -abs(rows[i][generation]))
            else:
                left, right = sorted(pair, key=lambda i: mass[pdgs[i]])
                mixing_blocks.append(f"Block {target}")
                for i, row in enumerate((left, right), 1):
                    for j, column in enumerate((generation, generation + 3), 1):
                        mixing_blocks.append(f"  {i}  {j}  {rows[row][column]: .10E}")
            output_mass[pdgs[generation]] = mass[pdgs[left]]
            output_mass[pdgs[generation + 3]] = mass[pdgs[right]]

    sneutrinos, _ = _matrix(blocks, "SNUMIX", 3)
    if not _orthogonal(sneutrinos):
        raise ValueError("SNUMIX is not real orthogonal")
    for row_index, row in enumerate(sneutrinos):
        generation = max(range(3), key=lambda column: abs(row[column]))
        if any(abs(value) > _TOLERANCE for j, value in enumerate(row) if j != generation):
            raise ValueError("Nontrivial sneutrino flavour mixing")
        if mass[_SNEUTRINOS[row_index]] <= 0:
            raise ValueError("Unphysical sneutrino mass")
        output_mass[_SNEUTRINOS[generation]] = mass[_SNEUTRINOS[row_index]]

    lines = ["# Flavour-conserving real MSSM spectrum in SLHA1 mass conventions."]
    for name, block in sections:
        if name in _SPECTRUM_BLOCKS:
            lines.extend(block)
    if "ALPHA" not in blocks:
        lines.extend(alpha)
    lines.append("Block MASS")
    lines.extend(f"  {pdg:9d}  {value: .10E}" for pdg, value in output_mass.items())
    return "\n".join(lines + mixing_blocks) + "\n"
