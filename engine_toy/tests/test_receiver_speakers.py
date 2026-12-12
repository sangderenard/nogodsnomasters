"""The receiver's RCA back, its power amplifier and speaker terminals; the
passive speakers on spring clips; the speaker wire and the earth leads'
lugs."""
import numpy as np

import amplifier_parts as ap
import bench_cables as bc
import lab_instrument as lab
import speaker_parts


def _nodes(m):
    return m.build_graph()["nodes"]


def test_the_receiver_s_line_sockets_are_rca_in_the_colour_code():
    nodes = {n["identity"]: n for n in _nodes(ap.amplifier())}
    jacks = [n for n in nodes.values() if n.get("part_role") == "rca-jack"]
    assert len(jacks) == len(ap.BACK_SOCKETS)
    assert not any(n.get("part_role") == "bnc-jack" for n in nodes.values())
    colour = {n["identity"].rsplit(".", 1)[1]: n["rca_colour"] for n in jacks}
    assert colour["audio_1_left"] == "white" and colour["audio_1_right"] == "red"
    assert colour["video_1_g"] == "green" and colour["y_output"] == "yellow"


def test_the_receiver_has_a_power_amplifier_and_spring_clip_speaker_outputs():
    nodes = _nodes(ap.amplifier())
    assert any(n.get("part_role") == "amplifier-board" for n in nodes)
    assert sum(n.get("package") == "TO-3P" for n in nodes) == 4
    terms = [n for n in nodes if n.get("part_role") == "speaker-terminal"]
    assert sorted(n["carries"] for n in terms) == ["speaker_left", "speaker_right"]
    assert all({p.get("port_role", p.get("role")) for p in n["ports"]} == {"speaker-plus", "speaker-minus"} for n in terms)


def test_a_passive_speaker_has_no_amplifier_knob_or_mains():
    nodes = _nodes(speaker_parts.speaker_cabinet("left"))
    roles = {n.get("part_role") for n in nodes}
    assert "power-inlet" not in roles and "ground-terminal-block" not in roles
    assert not any("knob" in n["identity"] for n in nodes)
    term = next(n for n in nodes if n.get("part_role") == "speaker-terminal")
    assert term["carries"] == "input" and term["connector_flow"] == "in"


def _clip(ident, x, pole):
    return {"identity": f"{ident}.{pole}", "position": (x, 0.2, 0.0), "direction": (0.0, 0.0, -1.0),
            "role": f"speaker-{pole}"}


def test_speaker_wire_pushes_bare_twisted_ends_into_each_clip():
    m = bc.speaker_wire("w", _clip("rx.speaker_left", 0.0, "plus"), _clip("rx.speaker_left", 0.014, "minus"),
                        _clip("sp.input", 0.5, "plus"), _clip("sp.input", 0.514, "minus"))
    g = m.build_graph()
    bare = {n["identity"]: n for n in g["nodes"] if n.get("part_role") == "wire-end"}
    assert len(bare) == 4
    for name, clip in (("w.plus_a_bare", "rx.speaker_left.plus"), ("w.minus_b_bare", "sp.input.minus")):
        assert bare[name]["connected_to"] == clip
    run = next(e for e in g["edges"] if e.get("cable") == "16 AWG zip cord")
    assert run["connects"] == ["rx.speaker_left.plus", "sp.input.plus"]
    # the bare end goes into its clip's hole
    pts = np.asarray(bare["w.plus_a_bare"]["sweep_points_m"]) + np.asarray(bare["w.plus_a_bare"]["reference_position"])
    assert pts[-1][2] > 0.0 and abs(pts[-1][0]) < 1e-9


def test_lab_coax_reaches_an_rca_socket_through_a_bnc_to_rca_adapter():
    jack = lab.rca_jack("rx", "rec_left", 0.0, 0.1, -0.2, (0.0, 0.0, -1.0), label="REC L", carries="rec_left",
                        flow="out", colour="white")
    port = {"identity": jack.ports[0].identity, "position": tuple(jack.ports[0].position),
            "direction": tuple(jack.ports[0].direction), "role": "rca-centre"}
    assert bc.plug_kind(port) == "RCA" and bc.rca_colour(port) == "white"
    other = {"identity": "x/y.out.centre", "position": (0.3, 0.1, 0.0), "direction": (0.0, 0.0, 1.0),
             "role": "bnc-centre"}
    m = bc.bnc_cable("c", other, port)
    g = m.build_graph()
    roles = {n["identity"]: n.get("part_role") for n in g["nodes"]}
    assert roles["c.plug_b"] == "bnc-plug" and roles["c.adapter_b"] == "bnc-rca-adapter"
    nodes = {n["identity"]: n for n in g["nodes"]}
    assert nodes["c.adapter_b"]["connected_to"] == port["identity"]
    run = next(e for e in g["edges"] if e.get("cable") == "RG-58 coax")
    assert run["connects"] == ["x/y.out.centre", port["identity"]]
