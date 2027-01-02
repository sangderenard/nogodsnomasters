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


def test_each_mix_is_collected_to_a_level_and_an_out():
    """The matrix's master column: row k holds output k's LEVEL and OUT jack."""
    doc = synth.triple_oscillator().build_graph()
    nodes = {n["identity"]: n for n in doc["nodes"]}
    for k in (1, 2, 3):
        level = nodes[f"matrix/matrix-cell.knob_level_{k}"]
        gain = nodes[f"matrix/matrix-cell.knob_gain_{k}_1"]
        assert level["law_column"] == f"level_{k}"
        assert np.isclose(level["reference_position"][1], gain["reference_position"][1])
        jack = next(n for i, n in nodes.items() if i.startswith(f"matrix/matrix-cell.output_{k}"))
        assert jack["reference_position"][0] > level["reference_position"][0]
    with pytest.raises(ValueError):
        synth.matrix_cell(2, 3)


def test_triple_oscillator_fits_a_real_2u():
    """Measured on its mesh: everything in front of the panel stays inside the
    2U panel's height (88.1 mm, the neighbours' units untouched) and inside
    the ears' screws; everything behind it passes the rails' 450 mm opening."""
    import studio_parts
    entry = studio_parts.studio_part("triple-oscillator", synth.triple_oscillator())
    panel = next(n for n in entry["graph"]["nodes"] if n.get("hull") == "front-panel")
    assert np.isclose(2 * panel["loft_half_m"][1], 2 * lab.RACK_U - lab.RACK_CLEARANCE)
    y0 = panel["reference_position"][1] - panel["loft_half_m"][1]
    y1 = panel["reference_position"][1] + panel["loft_half_m"][1]
    face = panel["rack"]["origin_m"][2]
    v = np.asarray(entry["triangles"]["vertices_m"]).reshape(-1, 3)
    owner = np.repeat(entry["triangles"]["body"], 3)
    names = [entry["bodies"][i]["identity"] for i in range(len(entry["bodies"]))]
    # The clip-on face transfers the two rack mounts to separate steel plates.
    # Each plate must reach its rail. Its return flange and screws still have
    # to pass through the rail opening with the rest of the case.
    from synth_panel import EAR_T

    plates = [n["identity"] for n in entry["graph"]["nodes"] if n.get("part_role") == "rack-ear"
              and any(port["identity"].endswith(".rack_ear") for port in n.get("ports", ()))]
    assert len(plates) == 2
    for sign, name in zip((-1, 1), sorted(plates), strict=True):
        vertices = v[owner == names.index(name)]
        radial = sign * vertices[:, 0]
        assert 0 < radial.min() < lab.RACK_OPENING / 2 < lab.RACK_HOLE_SPAN / 2 < radial.max()
        assert radial.max() == lab.RACK_PANEL_WIDTH / 2
        assert y0 <= vertices[:, 1].min() and vertices[:, 1].max() <= y1
        assert vertices[:, 2].min() == face - EAR_T and vertices[:, 2].max() == face
    own = np.array([("front_panel" in names[i]) or ("rack_screw" in names[i]) or names[i] in plates for i in owner])
    ahead = v[(v[:, 2] > face + 1e-4) & ~own]
    behind = v[(v[:, 2] < face - 1e-4) & ~own]
    assert y0 < ahead[:, 1].min() and ahead[:, 1].max() < y1
    assert np.abs(ahead[:, 0]).max() < 0.5 * lab.RACK_HOLE_SPAN - 0.0045 - 0.002
    assert np.abs(behind[:, 0]).max() < 0.5 * lab.RACK_OPENING
    assert y0 <= behind[:, 1].min() and behind[:, 1].max() <= y1


def test_lathe_normals_point_out_of_the_turned_body():
    from mesh_primitives import lathe_mesh
    profile = [[0.0, 0.0], [0.0, 1.0], [2.0, 1.0], [2.0, 0.5], [1.0, 0.5], [1.0, 0.0]]
    verts, norms = lathe_mesh((0, 0, 0), (0, 0, 1), profile, 32)
    tris, tnorm = verts.reshape(-1, 3, 3), norms.reshape(-1, 3, 3)
    face = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    assert (np.einsum("ij,ij->i", face, tnorm.sum(1)) > 0).all()
    hexagon, _ = lathe_mesh((0, 0, 0), (0, 0, 1), [[0, 0], [0, 1], [1, 1], [1, 0]], 6,
                            smooth=False)
    assert len(np.unique(np.round(hexagon[:, :2], 9), axis=0)) == 7   # six corners and the axis


def test_detailed_bnc_keeps_every_jack_and_adds_its_parts():
    machine = synth.triple_oscillator()
    plain = machine.build_graph()
    dressed = lab.detailed_bnc(plain)
    jacks = [n for n in plain["nodes"] if n.get("part_role") == "bnc-jack"]
    assert jacks
    by_id = {n["identity"]: n for n in dressed["nodes"]}
    for jack in jacks:
        shell = by_id[jack["identity"]]
        assert shell["shape"] == "lathe" and shell["ports"] == jack["ports"]
        assert shell["carries"] == jack["carries"]
        for dress in ("nut", "dielectric", "socket", "lug_0", "lug_1"):
            assert f"{jack['identity']}.{dress}" in by_id
    assert len(dressed["nodes"]) == len(plain["nodes"]) + 5 * len(jacks)
    import studio_parts
    entry = studio_parts.studio_part("t", lab.with_detailed_bnc(synth.matrix_cell(3, 3)))
    assert {"metal_chrome", "metal_gold", "white_plaster"} <= {b["studio_material"]
                                                               for b in entry["bodies"]}
