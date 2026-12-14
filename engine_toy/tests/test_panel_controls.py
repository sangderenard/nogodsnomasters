"""Knobs on their pots and fader caps on their tabs, in detail."""
import numpy as np

import fasteners
import panel_controls
import synth_rack_parts as srp
import tone_generator_parts as tone


def _by_id(doc):
    return {n["identity"]: n for n in doc["nodes"]}


def test_every_knob_sits_on_its_pot_with_its_set_screw_on_the_shafts_flat():
    doc = panel_controls.detailed_controls(tone.tone_generator().build_graph())
    nodes = _by_id(doc)
    knobs = [n for n in doc["nodes"] if n.get("part_role") == "control-knob"]
    assert knobs
    for k in knobs:
        ident = k["identity"]
        assert k["shape"] == "lathe" and k["control_detailed"]
        for part in ("pot_bushing", "pot_nut", "pot_shaft", "set_screw", "skirt_line"):
            assert f"{ident}.{part}" in nodes, (ident, part)
        shaft, screw = nodes[f"{ident}.pot_shaft"], nodes[f"{ident}.set_screw"]
        assert shaft["lathe_flat_m"] == panel_controls.D_FLAT
        # the set screw points along the flat's normal, from the knob's axis
        out = np.asarray(screw["reference_position"]) - np.asarray(k["reference_position"])
        out[2] = 0.0
        assert np.dot(out / np.linalg.norm(out), shaft["lathe_u"]) > 0.99
        assert screw["fastener"]["head"] == "set"
    # idempotent
    assert len(panel_controls.detailed_controls(doc)["nodes"]) == len(doc["nodes"])


def test_the_skirt_line_runs_under_the_pointer():
    a = _by_id(panel_controls.detailed_controls(tone.tone_generator().build_graph()))
    line = np.asarray(a["tone-generator.knob_coarse.skirt_line"]["reference_position"])
    centre = np.asarray(a["tone-generator.knob_coarse"]["reference_position"])
    pointer = np.asarray(a["tone-generator.pointer_coarse"]["reference_position"])
    d1, d2 = (line - centre)[:2], (pointer - centre)[:2]
    assert np.dot(d1, d2) / np.linalg.norm(d1) / np.linalg.norm(d2) > 0.99


def test_printed_knob_mount_uses_the_linked_board_and_shaft_key():
    from crt_bench import cabinet_bench
    from printed_parts import KNOB_SEAT_M, PARTS
    from studio_property import _inventory_parts, _knob_inventory

    cabinet = cabinet_bench(cabled=False,speakers=False,binder=False,live_lcd=True).build_graph()
    nodes = _by_id(cabinet)
    inventory = _inventory_parts(nodes)
    # A keyed D cap cannot be seated on an otherwise identical splined shaft.
    nodes["tone_ch1/tone-generator.knob_coarse"]["pot"] = "9mm-6K18"
    seats = {seat["part"]:seat["knob_mount"] for seat in _knob_inventory(cabinet,nodes,inventory)}
    assert "tone_ch1/tone-generator.knob_coarse" not in seats
    mount = seats["tone_ch1/tone-generator.knob_fine"]
    assert mount["board"] == "tone_ch1/tone-generator.front_board_1"
    assert mount["revision"] == PARTS["knob"].revision
    np.testing.assert_allclose(max(x for x,z in PARTS["knob"].holes[0]),panel_controls.D_FLAT+.0001,rtol=0.,atol=1e-9)
    assert panel_controls.SHAFT_BASE < KNOB_SEAT_M < nodes["tone_ch1/tone-generator.knob_fine"]["drum_length_m"]-.003
    shaft = nodes[mount["shaft"]]
    np.testing.assert_allclose(mount["mesh_frame"][0],shaft["lathe_u"])
    np.testing.assert_allclose(mount["mesh_frame"][1],shaft["lathe_axis"])


def test_a_fader_cap_rides_its_tab():
    doc = fasteners.detailed(srp.band_split().build_graph())
    nodes = _by_id(doc)
    caps = [n for n in doc["nodes"] if n.get("part_role") == "control-fader"]
    assert caps
    for cap in caps:
        host, name = cap["identity"].rsplit(".fader_", 1)
        stem = nodes[f"{host}.fader_stem_{name}"]
        assert stem["material"] == "nickel-plate"
        assert stem["body_half_extent_m"][0] < 0.0005        # thin across the slot
        assert f"{cap['identity']}.rib_0" in nodes
