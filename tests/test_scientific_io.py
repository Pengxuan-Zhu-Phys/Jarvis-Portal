import asyncio
import gzip
import shutil
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator

from jarvis_portal import IOContext
from jarvis_portal.cli import render_manual
from jarvis_portal.v1 import create_entry_point_registry as v1
from jarvis_portal.v2 import EXPOSED_FORMATS, create_default_registry, create_entry_point_registry

ROOT = Path(__file__).resolve().parents[1] / "examples" / "formats"
FORMATS = ("YAML", "MG5RunCard", "MG5Banner", "Pythia8Card", "LHE", "HepMC")
REGISTRY = create_default_registry()


def read(path, fmt, entries, **opts):
    spec = dict(
        name="result",
        path=str(path),
        type=fmt,
        variables=[dict(name=k, entry=v) for k, v in entries.items()],
        **opts,
    )
    Draft202012Validator(REGISTRY.schema_for(fmt, "output")).validate(spec)
    return asyncio.run(REGISTRY.get(fmt, "output").read_output(IOContext(), spec))


@pytest.mark.parametrize("fmt", FORMATS)
def test_v2_only_and_examples(tmp_path, fmt):
    registry = create_entry_point_registry(on_error="raise")
    assert fmt.lower() in EXPOSED_FORMATS
    assert fmt not in v1().available_formats()
    assert (fmt in registry.available_formats("input")) == (fmt == "YAML")
    assert fmt in registry.available_formats("output")
    assert fmt in render_manual(fmt, registry_factory=create_default_registry)
    root = tmp_path / fmt.lower()
    shutil.copytree(ROOT / fmt.lower(), root)
    doc = yaml.safe_load((root / "adapter-spec.yaml").read_text())
    context = IOContext(project_root=root)
    for spec in doc.get("input", []):
        asyncio.run(registry.get(fmt, "input").write_input(context, spec, doc["observables"]))
    for spec in doc["output"]:
        out = asyncio.run(registry.get(fmt, "output").read_output(context, spec))
        assert set(out) == {v["name"] for v in spec["variables"]}


@pytest.mark.parametrize(
    "fmt,source,entry,expected",
    [
        ("MG5RunCard", "1d-2 = ptj ! jet\n = custom_fcts\n", "ptj", 0.01),
        ("MG5RunCard", "False = use_syst # test", "use_syst", False),
        ("Pythia8Card", "random:seed = 1\nRandom:Seed = 42 ! actual", "Random:seed", 42),
        ("Pythia8Card", "output:file = sample.hepmc", "output:file", "sample.hepmc"),
    ],
)
def test_effective_card_values(tmp_path, fmt, source, entry, expected):
    path = tmp_path / "card"
    path.write_text(source)
    assert read(path, fmt, dict(x=entry)) == dict(x=expected)
    with pytest.raises(ValueError, match="Missing field"):
        read(path, fmt, dict(x="absent"))


def test_banner_distinguishes_requested_and_generated_events(tmp_path):
    path = tmp_path / "banner.txt"
    path.write_text(
        "<header>\x1b[31mnote\x1b[0m<MGRunCard>\n"
        "12 = nevents\n88 = iseed\n = custom_fcts\n</MGRunCard>"
        "<MGGenerationInfo>\n# Number of Events : 11\n"
        "# Integrated weight (pb) : 1.25D-02\n</MGGenerationInfo></header>"
    )
    assert read(
        path,
        "MG5Banner",
        dict(seed="iseed", requested="run.nevents", n="nevents", xsec="cross_section_pb"),
    ) == dict(seed=88, requested=12, n=11, xsec=0.0125)
    path.write_text(path.read_text().replace("(pb)", "(fb)"))
    with pytest.raises(ValueError, match="Missing field"):
        read(path, "MG5Banner", dict(xsec="cross_section_pb"))


def test_lhe_multi_process_compressed(tmp_path):
    source = (
        (ROOT / "lhe/events.lhe")
        .read_text()
        .replace("-4 1\n0.25 0.01 1.0 1", "-4 2\n0.25 0.03 1.0 1\n0.15 0.04 1.0 2")
    )
    path = tmp_path / "events.lhe.gz"
    path.write_bytes(gzip.compress(source.encode()))
    fields = read(
        path,
        "LHE",
        dict(
            count="events",
            sigma="cross_section_pb",
            error="cross_section_uncert_pb",
            second=["processes", 1, "id"],
        ),
    )
    assert fields == dict(count=1, sigma=0.4, error=0.05, second=2)


@pytest.mark.parametrize(
    "before,after",
    [
        ("</LesHouchesEvents>", ""),
        ("0.25", "NaN"),
        ("0.01", "-0.1"),
        ("-4 1", "-4 2"),
        ("1 1 1.0", "2 1 1.0"),
        (" 0 0 9", " 0 0"),
    ],
)
def test_corrupted_lhe_is_not_a_count(tmp_path, before, after):
    path = tmp_path / "events.lhe"
    path.write_text((ROOT / "lhe/events.lhe").read_text().replace(before, after))
    with pytest.raises(ValueError):
        read(path, "LHE", dict(n="events"))


def test_hepmc3_stream_with_multiple_and_negative_weights(tmp_path):
    path = tmp_path / "events.hepmc.gz"
    source = (
        "HepMC::Version 3.02.05\nHepMC::Asciiv3-START_EVENT_LISTING\n"
        "W up\\|nominal\n"
        "E 0 1 1\nW 10 -1\nP 1 0 22 0 0 1 1 0 1\n"
        "E 1 1 1\nW 20 2\nP 1 0 22 0 0 1 1 0 1\n"
        "HepMC::Asciiv3-END_EVENT_LISTING\n"
    )
    path.write_bytes(gzip.compress(source.encode()))
    assert read(path, "HepMC", dict(n="events")) == dict(n=2)
    assert read(path, "HepMC", dict(weights="nominal"), weight_name="nominal") == dict(
        weights=dict(name="nominal", min=-1, max=2, sum=1, sum_squared=5)
    )
    with pytest.raises(ValueError, match="weight_name"):
        read(path, "HepMC", dict(x="nominal.sum"))
    with pytest.raises(ValueError, match="ambiguous"):
        read(path, "HepMC", dict(x="nominal.sum"), weight_name="absent")
    extra_vertex = source.replace("E 0 1 1", "E 0 0 1\nV -1 0 [1]")
    path.write_bytes(gzip.compress(extra_vertex.encode()))
    with pytest.raises(ValueError, match="vertex count"):
        read(path, "HepMC", dict(n="events"))
    path.write_bytes(gzip.compress(source.encode())[:-5])
    with pytest.raises(ValueError):
        read(path, "HepMC", dict(n="events"))


def test_hepmc2_weight_selection_by_name(tmp_path):
    path = tmp_path / "events.hepmc"
    path.write_text(
        (ROOT / "hepmc/events.hepmc")
        .read_text()
        .replace('0 1 1.5\nN 1 "central"', '0 2 100 1.5\nN 2 "variation" "central"')
    )
    assert read(path, "HepMC", dict(x="nominal.sum_squared"), weight_name="central") == dict(x=2.25)
    with pytest.raises(ValueError, match="weight_name"):
        read(path, "HepMC", dict(x="nominal.sum"))


@pytest.mark.parametrize(
    "before,after",
    [
        ("HepMC::IO_GenEvent-END_EVENT_LISTING", ""),
        ("END_EVENT_LISTING", "END_EVENT_LISTING\nE 1"),
        ("N 1", "N 2"),
        ("0 1 1.5", "0 3 1.5"),
        ("0 1 0\nP", "0 2 0\nP"),
        ("P 1 22", "X 1 22"),
        ("P 1 22 0 0 1 1 0 1 0 0 0 0", "P 1"),
        ("1.5", "inf"),
    ],
)
def test_corrupted_hepmc_rejected(tmp_path, before, after):
    path = tmp_path / "events.hepmc"
    path.write_text((ROOT / "hepmc/events.hepmc").read_text().replace(before, after))
    with pytest.raises(ValueError):
        read(path, "HepMC", dict(n="events", weight="nominal.sum"))


@pytest.mark.parametrize("row", ["1.5e308 0.01", "0.25 1.5e308"])
def test_nonfinite_lhe_aggregate_is_rejected(tmp_path, row):
    path = tmp_path / "events.lhe"
    path.write_text(
        (ROOT / "lhe/events.lhe")
        .read_text()
        .replace("-4 1\n0.25 0.01 1.0 1", f"-4 2\n{row} 1.0 1\n{row} 1.0 2")
    )
    with pytest.raises(ValueError, match="Non-finite LHE"):
        read(path, "LHE", dict(sigma="cross_section_pb"))


def test_lhe_event_group_must_be_at_root(tmp_path):
    path = tmp_path / "events.lhe"
    source = (ROOT / "lhe/events.lhe").read_text()
    grouped = source.replace("<event>", "<eventgroup><event>").replace(
        "</event>", "</event></eventgroup>"
    )
    path.write_text(grouped)
    assert read(path, "LHE", dict(n="events")) == dict(n=1)
    path.write_text(
        grouped.replace("<eventgroup>", "<extra><eventgroup>").replace(
            "</eventgroup>", "</eventgroup></extra>"
        )
    )
    with pytest.raises(ValueError, match="event group"):
        read(path, "LHE", dict(n="events"))


def test_hepmc2_vertex_and_particle_variable_length_records(tmp_path):
    path = tmp_path / "events.hepmc"
    source = (ROOT / "hepmc/events.hepmc").read_text()
    valid = source.replace("0 1 0\nP", "0 1 1 0.9\nP").replace(
        "0 0 0 0\nHepMC", "0 0 0 1 1 502\nHepMC"
    )
    path.write_text(valid)
    assert read(path, "HepMC", dict(n="events")) == dict(n=1)
    for malformed in (valid.replace(" 0.9\n", "\n"), valid.replace(" 502\n", "\n")):
        path.write_text(malformed)
        with pytest.raises(ValueError, match="Invalid HepMC"):
            read(path, "HepMC", dict(n="events"))
