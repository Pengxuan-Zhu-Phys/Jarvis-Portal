"""Read effective parameters from generator input cards and run metadata."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET

from jarvis_portal.adapters._scientific import MetadataAdapter, XMLStream, finite


def _scalar(text: str):
    value = text.strip()
    if not value:
        raise ValueError("Missing assignment value")
    if value.casefold() in {"true", ".true.", "false", ".false."}:
        return value.strip(".").casefold() == "true"
    if re.fullmatch(r"[+-]?\d+", value):
        return int(value)
    if re.fullmatch(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[EeDd][+-]?\d+)?", value):
        return finite(value)
    return value


def _card(lines, *, reverse=False):
    fields = {}
    for line in lines:
        line = line.split("#", 1)[0].split("!", 1)[0].strip()
        if "=" not in line:
            continue
        left, right = line.split("=", 1)
        key, raw = (right, left) if reverse else (left, right)
        key = key.strip().casefold()
        if key and raw.strip():
            fields[key] = _scalar(raw)
    return fields


class MG5RunCardAdapter(MetadataAdapter):
    format_name = "MG5RunCard"
    flat_keys = True

    def parse(self, stream, spec):
        return _card(stream, reverse=True)


class Pythia8CardAdapter(MetadataAdapter):
    format_name = "Pythia8Card"
    flat_keys = True

    def parse(self, stream, spec):
        return _card(stream)


class MG5BannerAdapter(MetadataAdapter):
    format_name = "MG5Banner"

    def parse(self, stream, spec):
        try:
            root = ET.parse(XMLStream(stream))
        except ET.ParseError as exc:
            raise ValueError(f"Invalid banner XML: {exc}") from exc
        fields = {}
        for tag in ("MGRunCard", "MGGenerationInfo"):
            blocks = root.findall(f".//{tag}")
            if len(blocks) > 1:
                raise ValueError(f"Ambiguous {tag} blocks")
            if not blocks:
                continue
            lines = (blocks[0].text or "").splitlines()
            if tag == "MGRunCard":
                run = _card(lines, reverse=True)
                fields["run"] = run
                if "iseed" in run:
                    fields["iseed"] = run["iseed"]
                continue
            for line in lines:
                label, _, value = line.lstrip("# ").partition(":")
                key = " ".join(label.casefold().split())
                if key == "number of events":
                    _unique_field(fields, "nevents", int(value))
                elif key == "integrated weight (pb)":
                    _unique_field(fields, "cross_section_pb", finite(value))
        return fields


def _unique_field(fields, key, value):
    if key in fields:
        raise ValueError(f"Duplicate banner field: {key}")
    fields[key] = value
