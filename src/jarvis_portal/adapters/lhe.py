"""Stream Les Houches Event files, retaining only init metadata and counters."""

from __future__ import annotations

import math
import xml.etree.ElementTree as ET

from jarvis_portal.adapters._scientific import MetadataAdapter, XMLStream, finite


def _rows(text, width):
    rows = []
    for line in (text or "").splitlines():
        parts = line.partition("#")[0].split()
        if parts:
            rows.append(parts)
    if not rows or len(rows[0]) != width:
        raise ValueError(f"Expected a {width}-field LHE header")
    return rows


def _processes(text):
    head, *records = _rows(text, 10)
    if not records or len(records) != int(head[-1]):
        raise ValueError("Inconsistent LHE subprocess count")
    processes = []
    for row in records:
        if len(row) != 4:
            raise ValueError("Invalid LHE subprocess record")
        xsec, error = finite(row[0]), finite(row[1])
        if error < 0:
            raise ValueError("Negative LHE cross section uncertainty")
        processes.append(
            {
                "id": int(row[3]),
                "cross_section_pb": xsec,
                "cross_section_uncert_pb": error,
            }
        )
    return processes


class LHEAdapter(MetadataAdapter):
    format_name = "LHE"

    def parse(self, stream, spec):
        stack = []
        processes = None
        count = 0
        try:
            for action, node in ET.iterparse(XMLStream(stream), events=("start", "end")):
                if action == "start":
                    if not stack and node.tag != "LesHouchesEvents":
                        raise ValueError("Expected LesHouchesEvents root")
                    stack.append(node)
                    continue
                stack.pop()
                if node.tag == "init":
                    if processes is not None or len(stack) != 1:
                        raise ValueError("Unexpected init block")
                    processes = _processes(node.text)
                elif node.tag == "eventgroup":
                    if len(stack) != 1 or processes is None:
                        raise ValueError("Unexpected LHE event group")
                elif node.tag == "event":
                    if processes is None or stack[-1].tag not in ("LesHouchesEvents", "eventgroup"):
                        raise ValueError("Event outside initialized LHE stream")
                    header, *particles = _rows(node.text, 6)
                    if not particles or len(particles) != int(header[0]):
                        raise ValueError("Inconsistent LHE particle count")
                    finite(header[2])
                    if any(len(row) != 13 for row in particles):
                        raise ValueError("Malformed LHE particle")
                    count += 1
                if stack:
                    stack[-1].remove(node)
                node.clear()
        except ET.ParseError as exc:
            raise ValueError(f"Invalid LHE XML: {exc}") from exc
        if not processes or not count:
            raise ValueError("Missing LHE initialization or events")
        try:
            total = math.fsum(p["cross_section_pb"] for p in processes)
        except OverflowError as exc:
            raise ValueError("Non-finite LHE cross section") from exc
        # Combine independent integration errors, keeping the original rows available.
        error = math.hypot(*(p["cross_section_uncert_pb"] for p in processes))
        if not math.isfinite(error):
            raise ValueError("Non-finite LHE cross section uncertainty")
        return {
            "events": count,
            "processes": processes,
            "cross_section_pb": total,
            "cross_section_uncert_pb": error,
        }
