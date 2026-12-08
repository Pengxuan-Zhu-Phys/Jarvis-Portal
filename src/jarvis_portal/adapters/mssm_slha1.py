"""Project a real, flavour-conserving MSSM spectrum from SLHA2 to SLHA1."""

from __future__ import annotations

import math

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


def _number(value: str) -> float:
    number = float(value.replace("D", "E").replace("d", "e"))
    if not math.isfinite(number):
        raise ValueError("Nonfinite SLHA value")
    return number


def _read_blocks(text: str) -> dict[str, list[str]]:
    blocks: dict[str, list[str]] = {}
    name = None
    for line in text.splitlines():
        fields = line.split("#", 1)[0].split()
        if fields and fields[0].upper() in ("BLOCK", "DECAY", "DECAY1L", "XSECTION"):
            name = None
            if fields[0].upper() == "BLOCK":
                if len(fields) < 2:
                    raise ValueError("Missing name in SLHA BLOCK header")
                name = fields[1].upper()
                if name in blocks:
                    raise ValueError(f"Repeated BLOCK {name}; select a single spectrum scale first")
                blocks[name] = [line]
        elif name:
            blocks[name].append(line)
    return blocks


def _entries(block: list[str]) -> list[list[str]]:
    return [
        fields for line in block[1:] if (fields := line.split("#", 1)[0].split())
    ]


def _matrix(blocks: dict[str, list[str]], name: str, size: int) -> list[list[float]]:
    if name not in blocks:
        raise ValueError(f"Missing MSSM mixing block {name}")
    rows = [[0.0] * size for _ in range(size)]
    seen = set()
    for i, j, value in _entries(blocks[name]):
        i, j = int(i) - 1, int(j) - 1
        if not 0 <= i < size or not 0 <= j < size or (i, j) in seen:
            raise ValueError(f"Invalid or duplicate index in {name}")
        seen.add((i, j))
        rows[i][j] = _number(value)
    for i, row in enumerate(rows):
        for j in range(i + 1):
            dot = sum(a * b for a, b in zip(row, rows[j], strict=True))
            if abs(dot - float(i == j)) > _TOLERANCE:
                raise ValueError(f"{name} is not real orthogonal at ({i + 1}, {j + 1})")
    return rows


def _check_model(blocks: dict[str, list[str]]) -> None:
    for entry in _entries(blocks.get("SPINFO", [])):
        if entry[0] == "4":
            raise ValueError(f"Spectrum generator reports an SPINFO error: {' '.join(entry[1:])}")
    for key, value in _entries(blocks.get("MODSEL", [])):
        if int(key) in (4, 5, 6) and _number(value) != 0:
            raise ValueError("Only R-parity, CP and flavour conserving MSSM spectra are supported")
    for name, block in blocks.items():
        if name.startswith("IM") and any(
            abs(_number(row[-1])) > _TOLERANCE for row in _entries(block)
        ):
            raise ValueError(f"Cannot project nonzero imaginary entries in {name}")


def _alpha_block(blocks: dict[str, list[str]]) -> list[str]:
    """Use a supplied ALPHA block or the SARAH convention for HMIX[11]."""
    if "ALPHA" in blocks:
        return blocks["ALPHA"]
    for key, value in _entries(blocks.get("HMIX", [])):
        if int(key) == 11:
            return ["Block ALPHA", f"  {_number(value):.12e}"]
    raise ValueError("Missing MSSM Higgs mixing angle in ALPHA or HMIX[11]")


def project_mssm_slha1(text: str) -> str:
    """Write an SLHA1 MSSM spectrum using the input's physical mass eigenstates.

    For the first two sfermion generations, SLHA1 uses L/R mass labels.
    The third generation instead uses increasing mass and a 2-by-2 mixing
    matrix. The projection also reorders sneutrinos and keeps signed
    neutralino masses. The transformed file contains spectrum blocks.
    """
    blocks = _read_blocks(text)
    _check_model(blocks)
    for name in ("NMIX", "UMIX", "VMIX"):
        if not _entries(blocks.get(name, [])):
            raise ValueError(f"Missing MSSM mixing data in {name}")
    alpha = _alpha_block(blocks)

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
        rows = _matrix(blocks, source, 6)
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

        for generation, pair in enumerate(generations):
            if generation < 2:
                left, right = sorted(pair, key=lambda i: -abs(rows[i][generation]))
                if min(rows[left][generation] ** 2, rows[right][generation + 3] ** 2) < 0.99:
                    raise ValueError(
                        f"{source} generation {generation + 1} has substantial L/R mixing"
                    )
            else:
                left, right = sorted(pair, key=lambda i: mass[pdgs[i]])
                mixing_blocks.append(f"Block {target}")
                for i, row in enumerate((left, right), 1):
                    for j, column in enumerate((generation, generation + 3), 1):
                        mixing_blocks.append(f"  {i}  {j}  {rows[row][column]: .10E}")
            output_mass[pdgs[generation]] = mass[pdgs[left]]
            output_mass[pdgs[generation + 3]] = mass[pdgs[right]]

    for row_index, row in enumerate(_matrix(blocks, "SNUMIX", 3)):
        generation = max(range(3), key=lambda column: abs(row[column]))
        if any(abs(value) > _TOLERANCE for j, value in enumerate(row) if j != generation):
            raise ValueError("Nontrivial sneutrino flavour mixing")
        if mass[_SNEUTRINOS[row_index]] <= 0:
            raise ValueError("Unphysical sneutrino mass")
        output_mass[_SNEUTRINOS[generation]] = mass[_SNEUTRINOS[row_index]]

    lines = ["# Flavour-conserving real MSSM spectrum in SLHA1 mass conventions."]
    for name, block in blocks.items():
        if name in _SPECTRUM_BLOCKS:
            lines.extend(block)
    if "ALPHA" not in blocks:
        lines.extend(alpha)
    lines.append("Block MASS")
    lines.extend(f"  {pdg:9d}  {value: .10E}" for pdg, value in output_mass.items())
    return "\n".join(lines + mixing_blocks) + "\n"
