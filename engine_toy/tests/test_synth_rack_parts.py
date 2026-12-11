"""The slide fader, the tone generator's insert, and the machines built of
them (synth_rack_parts)."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import lab_instrument as lab
import modular_assembly as modular
import rack_control_pose
import synth_rack_parts as synth
import tone_generator_parts as tone


def _nodes(machine):
    return {n["identity"]: n for n in machine.build_graph()["nodes"]}


def test_the_cell_is_the_generators_row():
    """Every control of the generator's row stands in the cell where it stands
    on the generator, relative to the row: one row, two hosts."""
    gen = _nodes(tone.tone_generator())
    cell = _nodes(tone.tone_cell())
    shift = np.subtract(gen["tone-generator.readout"]["reference_position"],
                        cell["tone-cell.readout"]["reference_position"])
    row = [i for i in gen if i.startswith("tone-generator.") and
           any(k in i for k in (".knob_", ".pointer_", ".scale_", ".readout", ".lcd_"))]
    assert len(row) > 20
    for ident in row:
        twin = ident.replace("tone-generator.", "tone-cell.", 1)
        assert twin in cell, twin
        assert np.allclose(np.subtract(gen[ident]["reference_position"],
                                       cell[twin]["reference_position"]), shift)
    assert cell["tone-cell.card"]["law"]["module"] == "crt_tone_source"


def test_triple_oscillator_is_three_cells_and_a_matrix_in_2u():
    machine = synth.triple_oscillator()
    doc = machine.build_graph()
    report = modular.assembly_report(doc)
    assert report["loose_mounts"] == [] and report["pinout_faults"] == []
    panel = next(n for n in doc["nodes"] if n.get("hull") == "front-panel")
    assert panel["rack"]["units"] == 2
    top = panel["reference_position"][1] + panel["loft_half_m"][1]
    bottom = panel["reference_position"][1] - panel["loft_half_m"][1]
    plates = [n for n in doc["nodes"] if n["identity"].endswith(".faceplate")]
    assert sorted(n["identity"].split("/")[0] for n in plates) == ["matrix", "osc_1", "osc_2",
                                                                 "osc_3"]
    for n in plates:
        y, h = n["reference_position"][1], n["body_half_extent_m"][1]
        assert bottom + synth.RIM < y - h and y + h < top - synth.RIM
    rows = sorted(n["reference_position"][1] for n in doc["nodes"]
                  if n["identity"].endswith("tone-cell.readout"))
    assert len(rows) == 3
    assert np.allclose(np.diff(rows), synth.MATRIX_PITCH)
    # each matrix row beside the oscillator that feeds it
    knobs = sorted({round(n["reference_position"][1], 6) for n in doc["nodes"]
                    if n["identity"].startswith("matrix/") and n.get("part_role") == "control-knob"})
    assert np.allclose(knobs, rows)


@pytest.mark.parametrize("key", ["band-split", "band-combine", "fft-split", "fft-combine",
                                 "matrix-mixer"])
def test_each_unit_fits_its_rack_form(key):
    doc = synth.SYNTH_RACK_PARTS[key]().build_graph()
    panel = next(n for n in doc["nodes"] if n.get("hull") == "front-panel")
    assert panel["rack"]["units"] in (2, 3)
    assert modular.assembly_report(doc)["loose_mounts"] == []


def test_a_fader_slides_along_its_travel():
    machine = synth.band_split()
    faders = rack_control_pose.fader_extents(machine)
    assert [f["id"].rsplit("_", 1)[1] for f in faders] == [str(k) for k in range(1, 11)]
    cap = faders[0]["id"]
    before = {i: n["reference_position"][1] for i, n in _nodes(machine).items()}
    rack_control_pose.pose_fader(machine, cap, 1.0)
    after = {i: n["reference_position"][1] for i, n in _nodes(machine).items()}
    moved = {i for i in before if not np.isclose(before[i], after[i])}
    assert moved == {cap, *faders[0]["riders"]}
    assert np.isclose(after[cap] - before[cap], 0.5 * lab.FADER_TRAVEL)
    with pytest.raises(ValueError):
        rack_control_pose.pose_fader(machine, cap, 1.2)


def test_faders_are_page_controls():
    import machine_obj
    import studio_parts
    entry = studio_parts.studio_part("band-split", synth.band_split(positions=synth.SMILE))
    regions = machine_obj.part_regions(entry)
    controls = [r for r in regions if r["role"] == "control" and "control_travel_m" in r]
    travels = [r for r in regions if r["role"] == "fader-travel"]
    assert len(controls) == len(travels) == len(synth.BANDS)
    assert [r["control_position"] for r in controls] == list(synth.SMILE)
