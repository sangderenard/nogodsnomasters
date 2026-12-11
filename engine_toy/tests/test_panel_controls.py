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
