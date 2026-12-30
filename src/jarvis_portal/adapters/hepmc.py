"""Streaming metadata and weight statistics for HepMC ASCII 2 and 3."""

from __future__ import annotations

import math
import re
import shlex
from dataclasses import dataclass

from jarvis_portal.adapters._scientific import MetadataAdapter, finite

_START = {"HepMC::IO_GenEvent-START_EVENT_LISTING": 2, "HepMC::Asciiv3-START_EVENT_LISTING": 3}


def _names(line):
    fields = shlex.split(line)
    if len(fields) < 2 or int(fields[1]) != len(fields) - 2:
        raise ValueError("Invalid HepMC weight name count")
    return fields[2:]


@dataclass
class _Event:
    vertices: int
    expected_particles: int
    weights: list[str] | None
    names: list[str] | None
    particles: int = 0
    seen_vertices: int = 0

    def check(self, version):
        if self.vertices < 0 or not self.particles or self.particles != self.expected_particles:
            raise ValueError("Inconsistent HepMC particle count")
        # HepMC3 can omit explicit V records for vertices with one incoming particle.
        if self.seen_vertices > self.vertices or (
            version == 2 and self.seen_vertices != self.vertices
        ):
            raise ValueError("Inconsistent HepMC vertex count")
        if self.names is not None and len(self.names) != len(self.weights or []):
            raise ValueError("HepMC name and weight counts differ")

    def nominal(self, requested):
        if not self.weights:
            raise ValueError("Missing HepMC weights")
        names = self.names or []
        if requested is None:
            if len(self.weights) != 1:
                raise ValueError("Multiple HepMC weights require weight_name")
            return (names[0] if names else None), finite(self.weights[0])
        if names.count(requested) != 1:
            raise ValueError(f"Missing or ambiguous HepMC weight: {requested!r}")
        return requested, finite(self.weights[names.index(requested)])


def _event(line, version, run_names):
    parts = line.split()
    if version == 3:
        if len(parts) < 4:
            raise ValueError("Incomplete HepMC3 event")
        int(parts[1])
        return _Event(int(parts[2]), int(parts[3]), None, run_names)
    if len(parts) < 13:
        raise ValueError("Incomplete HepMC2 event")
    int(parts[1])
    index = 12 + int(parts[11])
    if index < 12 or index >= len(parts) or int(parts[index]) != len(parts) - index - 1:
        raise ValueError("Invalid HepMC2 weight count")
    return _Event(int(parts[8]), 0, parts[index + 1 :], None)


def _events(stream):
    version = None
    end = None
    finished = False
    current = None
    run_names = None
    last_names = None
    parsed_names = None
    for raw in stream:
        line = raw.strip()
        if not line:
            continue
        if finished:
            raise ValueError("Data after HepMC end marker")
        if version is None:
            if line.startswith("HepMC::Version "):
                continue
            if line not in _START:
                raise ValueError("Expected HepMC start marker")
            version = _START[line]
            end = line.replace("-START_", "-END_")
            continue
        if line.startswith("E ") or line == end:
            if current is not None:
                current.check(version)
                yield current
            if line == end:
                finished = True
                continue
            current = _event(line, version, run_names)
        elif line.startswith("W ") and version == 3:
            if current is None:
                if run_names is not None:
                    raise ValueError("Duplicate HepMC run weight names")
                run_names = line[2:].split(r"\|")
            elif current.weights is None:
                current.weights = line.split()[1:]
            else:
                raise ValueError("Duplicate HepMC weights")
        elif line.startswith("N ") and version == 2:
            if current is None or current.names is not None:
                raise ValueError("Unexpected HepMC weight names")
            if line != last_names:
                parsed_names = _names(line)
                last_names = line
            current.names = parsed_names
        elif line.startswith("V "):
            if current is None:
                raise ValueError("Vertex outside HepMC event")
            current.seen_vertices += 1
            if version == 2:
                parts = line.split()
                if current.particles != current.expected_particles:
                    raise ValueError("Inconsistent HepMC vertex particle count")
                if (
                    len(parts) < 10
                    or min(int(parts[7]), int(parts[8])) < 0
                    or len(parts) != 10 + int(parts[9])
                ):
                    raise ValueError("Invalid HepMC vertex")
                current.expected_particles += int(parts[7]) + int(parts[8])
        elif line.startswith("P "):
            parts = line.split()
            if current is None or len(parts) < (13 if version == 2 else 10):
                raise ValueError("Invalid HepMC particle")
            if version == 2:
                # HepMC2 stores each flow as a pair of integer codes.
                if current.particles >= current.expected_particles or len(parts) != 13 + 2 * int(
                    parts[12]
                ):
                    raise ValueError("Invalid HepMC vertex particle or flow count")
            current.particles += 1
        elif not re.match(r"^(?:[AUCFHT] |#)", line):
            raise ValueError(f"Unexpected HepMC record: {line[:40]}")
    if not finished:
        raise ValueError("Incomplete HepMC listing")


class HepMCAdapter(MetadataAdapter):
    format_name = "HepMC"

    def parse(self, stream, spec):
        need_weights = any(
            v["entry"] == "nominal" or v["entry"].startswith("nominal.")
            for v in spec.get("variables", [])
        )
        count = 0
        low, high = math.inf, -math.inf
        total = squared = correction = 0.0
        name = None
        for event in _events(stream):
            if need_weights:
                key, weight = event.nominal(spec.get("weight_name"))
                if count and key != name:
                    raise ValueError("HepMC nominal weight name changed")
                name = key
                low, high = min(low, weight), max(high, weight)
                # Compensated summation for samples with negative weights.
                updated = total + weight
                if abs(total) >= abs(weight):
                    correction += (total - updated) + weight
                else:
                    correction += (weight - updated) + total
                total = updated
                squared += weight * weight
            count += 1
        if not count:
            raise ValueError("No HepMC events")
        if not math.isfinite(total + correction) or not math.isfinite(squared):
            raise ValueError("Non-finite HepMC weight statistics")
        result = {"events": count}
        if need_weights:
            result["nominal"] = {
                "name": name,
                "min": low,
                "max": high,
                "sum": total + correction,
                "sum_squared": squared,
            }
        return result
