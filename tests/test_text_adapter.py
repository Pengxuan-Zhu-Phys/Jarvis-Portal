from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from jarvis_portal.adapters.text import TextAdapter
from jarvis_portal.context import IOContext
from jarvis_portal.v1 import create_default_registry


def test_text_is_registered_as_input_only():
    registry = create_default_registry()

    assert registry.get("Text", "input").format_name == "Text"
    assert "Text" not in registry.available_formats("output")


def test_text_replace_uses_runtime_values(tmp_path: Path):
    path = tmp_path / "hdecay.in"
    path.write_text("MHIGGS = >>>HIGGS_MASS<<<\nMT = >>>TOP_MASS<<<\n", encoding="utf-8")

    observables = asyncio.run(
        TextAdapter().write_input(
            IOContext(),
            {
                "path": str(path),
                "actions": [
                    {
                        "type": "Replace",
                        "variables": [
                            {"name": "HiggsMass", "placeholder": ">>>HIGGS_MASS<<<"},
                            {"name": "TopMass", "placeholder": ">>>TOP_MASS<<<"},
                        ],
                    }
                ],
            },
            {"HiggsMass": 125.25, "TopMass": 172.5},
        )
    )

    assert observables == {}
    assert path.read_text(encoding="utf-8") == (
        "MHIGGS = 1.25250000E+02\nMT = 1.72500000E+02\n"
    )


def test_text_replace_delegates_expression_evaluation(tmp_path: Path):
    path = tmp_path / "hdecay.in"
    path.write_text("MC = >>>CHARM_MASS<<<\n", encoding="utf-8")
    calls = []

    def evaluate(expression, values):
        calls.append((expression, values))
        return 0.986

    observables = asyncio.run(
        TextAdapter().write_input(
            IOContext(evaluate_expression=evaluate),
            {
                "path": str(path),
                "actions": [
                    {
                        "type": "Replace",
                        "variables": [
                            {
                                "name": "CharmMass",
                                "placeholder": ">>>CHARM_MASS<<<",
                                "expression": "anything Jarvis-HEP understands",
                            }
                        ],
                    }
                ],
            },
            {"HiggsMass": 125.0},
        )
    )

    assert calls == [
        ("anything Jarvis-HEP understands", {"HiggsMass": 125.0}),
    ]
    assert observables == {"CharmMass": pytest.approx(0.986)}
    assert path.read_text(encoding="utf-8") == "MC = 9.86000000E-01\n"


def test_text_file_action_copies_upstream_output_byte_for_byte(tmp_path: Path):
    source = tmp_path / "upstream.out"
    destination = tmp_path / "nested" / "input.dat"
    payload = b"plain text\x00with arbitrary bytes\r\n"
    source.write_bytes(payload)

    observables = asyncio.run(
        TextAdapter().write_input(
            IOContext(),
            {
                "path": str(destination),
                "actions": [{"type": "File", "source": "upstream_output"}],
            },
            {"upstream_output": str(source)},
        )
    )

    assert observables == {}
    assert destination.read_bytes() == payload


def test_text_expression_requires_jarvis_hep_evaluator(tmp_path: Path):
    path = tmp_path / "input.txt"
    path.write_text("x = @X@\n", encoding="utf-8")

    with pytest.raises(ValueError, match="evaluate_expression is not set"):
        asyncio.run(
            TextAdapter().write_input(
                IOContext(),
                {
                    "path": str(path),
                    "actions": [
                        {
                            "type": "Replace",
                            "variables": [
                                {"name": "x", "placeholder": "@X@", "expression": "x * 2"}
                            ],
                        }
                    ],
                },
                {"x": 2.0},
            )
        )
