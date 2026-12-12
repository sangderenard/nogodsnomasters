"""A composed light table: placed parts, wires between their ports, the
drive circuit stepped by the dt system, the materials bridged to the
Studio, and the Studio photo job authored from it."""
import math
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import light_table_parts as ltp  # noqa: E402
import light_table_scene as lts  # noqa: E402
import studio_materials  # noqa: E402

POST = 0.0762


def _table(routing="table"):
    lamp = ltp.lamp_housing()
    lens = next(n for n in lamp.build_graph()["nodes"] if n.get("drawn_by"))
    lamp_at = (0.0, POST, 0.0)
    image_point = [a + b for a, b in zip(lamp_at, lens["image_point_m"])]
    card = ltp.sensor_card(sensor_height_m=image_point[1])
    placements = [
        lts.Placement("lamp_post", ltp.post_mount(post_top_m=POST), (0, 0, 0)),
        lts.Placement("lamp", lamp, lamp_at),
        lts.Placement("card", card, lts.port_landing(card, "sensor-face", image_point)),
        lts.Placement("supply", ltp.bench_supply(), (0.15, 0, -0.15))]
    wires = [lts.Wire("drive_pos", "supply/light_table.supply.case.jack_positive",
                      "lamp/light_table.lamp.back_mirror.contact_positive", "laser_drive",
                      routing=routing),
             lts.Wire("drive_neg", "supply/light_table.supply.case.jack_negative",
                      "lamp/light_table.lamp.back_mirror.contact_negative", "laser_drive",
                      routing=routing)]
    return lts.compose(placements, wires)


def _ports(doc):
    return {p["identity"]: p for n in doc["nodes"] for p in n.get("ports", ())}


def test_compose_carries_every_declaration_into_the_table_frame():
    doc = _table()
    ports = _ports(doc)
    lamp = ltp.lamp_housing().build_graph()
    for n in lamp["nodes"]:
        placed = next(m for m in doc["nodes"] if m["identity"] == "lamp/" + n["identity"])
        assert placed["reference_position"][1] == pytest.approx(n["reference_position"][1] + POST)
        for p in n.get("ports", ()):
            assert ports["lamp/" + p["identity"]]["position"][1] == pytest.approx(p["position"][1] + POST)
        if "emitter" in n:
            assert placed["emitter"]["face_center_m"][1] == pytest.approx(
                n["emitter"]["face_center_m"][1] + POST)
    lens = next(n for n in doc["nodes"] if n.get("drawn_by") == "studio-optic")
    face = next(p for p in ports.values() if p["port_role"] == "sensor-face")
    # the card is placed so its sensor-face port meets the lamp's image point
    assert np.allclose(face["position"], lens["image_point_m"], atol=1e-12)


def test_wires_run_from_port_to_port_along_the_table():
    doc = _table()
    ports = _ports(doc)
    nodes = {n["identity"]: n for n in doc["nodes"]}
    for w in doc["wires"]:
        chain = [nodes[f"wire/{w['identity']}/{k}"]["reference_position"] for k in range(6)]
        assert np.allclose(chain[0], ports[w["a_port"]]["position"])
        assert np.allclose(chain[-1], ports[w["b_port"]]["position"])
        assert chain[2][1] == chain[3][1] == pytest.approx(0.002)
        length = sum(np.linalg.norm(np.subtract(b, a)) for a, b in zip(chain, chain[1:]))
        assert w["length_m"] == pytest.approx(length)
        segs = [e for e in doc["edges"] if e.get("circuit_identity") == w["circuit"]
                and e["identity"].startswith(f"wire/{w['identity']}/")]
        assert segs and all(e["in_view"] and e["material"] == "pvc-insulation" for e in segs)


def test_relaxed_wire_length_feeds_the_existing_drive_circuit():
    doc = _table(routing="relaxed")
    nodes = {n["identity"]: n for n in doc["nodes"]}
    for w in doc["wires"]:
        chain = [nodes[f"wire/{w['identity']}/{k}"]["reference_position"]
                 for k in range(27)]
        length = sum(math.dist(a, b) for a, b in zip(chain, chain[1:]))
        assert w["routing"] == "relaxed"
        assert w["length_m"] == pytest.approx(length)
        assert min(p[1] for p in chain) >= 0.002
    circuit = lts.drive_circuit(doc, "laser_drive")
    for role, wire in (("wire_pos", doc["wires"][0]), ("wire_neg", doc["wires"][1])):
        branch = next(b for b in circuit.branches if b.identity == role)
        from dc_power import Conductor
        expected = Conductor(awg=wire["awg"], length_m=wire["length_m"],
                             both_directions=False).resistance_ohm
        assert branch.value == pytest.approx(expected)


def test_programmer_declares_bench_input_laser_outputs_and_remote_pots():
    graph = ltp.stage_programmer(3).build_graph()
    ports = [p for n in graph["nodes"] for p in n.get("ports", ())]
    by_role = {p["port_role"]: p for p in ports}
    assert len(by_role) == len(ports) == 26
    assert {"supply-input-positive", "supply-input-negative"} <= by_role.keys()
    for channel in range(3):
        assert {f"laser-{channel}-positive", f"laser-{channel}-negative",
                f"pot-{channel}-reference", f"pot-{channel}-wiper",
                f"pot-{channel}-return"} <= by_role.keys()
    for mount in ("gimbal", "post"):
        assert {f"pose-{mount}-{role}" for role in
                ("power-positive", "power-negative", "data-a", "data-b")} <= by_role.keys()
    assert all(p["kind"] == "electrical-contact" for p in ports if p["port_role"] != "ground-anchor")


def test_pose_mixer_routes_data_to_declared_machine_joints():
    placements = [lts.Placement("supply", ltp.bench_supply(), (-.5, 1., 0.)),
                  lts.Placement("programmer", ltp.stage_programmer(), (.5, 1., 0.)),
                  lts.Placement("holder", ltp.gimbal_mount(), (0., 1., .5)),
                  lts.Placement("riser", ltp.post_mount(), (0., 1., -.5))]
    knobs = {"gimbal-yaw": .75, "gimbal-pitch": .25, "post-height": .5}
    doc = lts.compose_programmed_poses(placements, {"gimbal": "holder", "post": "riser"},
                                       knobs, floor_y_m=0.)
    signals = {signal["field"]: signal["value"] for signal in doc["pose_signals"]}
    assert signals["jointYaw"] == 90. and signals["jointPitch"] == -45.
    travel = next(node["travel_m"] for node in ltp.post_mount().build_graph()["nodes"]
                  if node.get("motion_group") == "height")
    assert signals["jointHeightM"] == pytest.approx(sum(travel) / 2)
    runs = {edge["identity"] for edge in doc["edges"]
            if edge.get("constraint") == "insulated-copper-wire"}
    assert {"bench-feed/bench-feed.run", "pose-gimbal-lead/pose-gimbal-lead.run",
            "pose-post-lead/pose-post-lead.run"} <= runs
    contacts = {port["connected_to"] for node in doc["nodes"]
                for port in node.get("ports", ()) if port.get("connected_to")}
    assert any("holder/light_table.gimbal.plate.control-data-a" == identity for identity in contacts)
    assert any("riser/light_table.post_mount.base.control-power-positive" == identity for identity in contacts)
    off = [lts.Placement("supply", ltp.bench_supply(output_enabled=False), (-.5, 1., 0.)),
           *placements[1:]]
    assert lts.compose_programmed_poses(off, {"gimbal": "holder"}, knobs,
                                        floor_y_m=0.)["pose_signals"] == []


def test_optical_transform_box_wires_selected_laser_gimbal_and_post_directly():
    placements = [lts.Placement("supply", ltp.bench_supply(), (-.5, 1., 0.)),
                  lts.Placement("controller", ltp.optical_transform_controller(), (-.25, 1., 0.)),
                  lts.Placement("red", ltp.laser_module(), (0., 1., 0.)),
                  lts.Placement("holder", ltp.gimbal_mount(), (.25, 1., 0.)),
                  lts.Placement("riser", ltp.post_mount(), (.5, 1., 0.))]
    targets = {"laser": "red", "gimbal": "holder", "post": "riser"}
    knobs = {"gimbal-yaw": .5, "gimbal-pitch": .5, "post-height": .5}
    doc = lts.compose_programmed_poses(placements, targets, knobs, floor_y_m=0.)
    assert doc["transform_targets"] == targets
    contacts = {port["connected_to"] for node in doc["nodes"]
                for port in node.get("ports", ()) if port.get("connected_to")}
    assert "red/light_table.laser.back_plate.contact_positive" in contacts
    assert "holder/light_table.gimbal.plate.control-data-a" in contacts
    assert "riser/light_table.post_mount.base.control-data-a" in contacts
    assert not any("programmer/" in contact for contact in contacts)
    assert {signal["target"] for signal in doc["pose_signals"]} == {"holder", "riser"}


def test_convenience_pot_declares_its_three_contacts_and_wiper_setting():
    graph = ltp.convenience_pot(fraction=.35).build_graph()
    controller = next(node for node in graph["nodes"] if node.get("part_role") == "controller")
    assert controller["pot_fraction"] == .35
    assert controller["pot_resistance_ohm"] == 10_000
    contacts = {port["port_role"] for node in graph["nodes"] for port in node.get("ports", ())
                if port["kind"] == "electrical-contact"}
    assert contacts == {"pot-reference", "pot-wiper", "pot-return"}
    placements = [lts.Placement("supply", ltp.bench_supply(), (-.5, 1, 0)),
                  lts.Placement("programmer", ltp.stage_programmer(1), (.5, 1, 0)),
                  lts.Placement("green", ltp.laser_module(), (0, 1, 1)),
                  lts.Placement("trim", ltp.convenience_pot(.35), (.2, 1, .4))]
    doc = lts.compose_programmed_lasers(placements, {0: "green"},
                                        pot_channels={0: "trim"}, floor_y_m=0)
    run = next(e for e in doc["edges"] if e["identity"] == "pot-0-lead/pot-0-lead.run")
    assert [core["role"] for core in run["conductors"]] == ["reference", "wiper", "return"]
    assert run["cable_length_m"] > 0
    connected = {p["connected_to"] for node in doc["nodes"]
                 if node.get("placement") == "pot-0-lead" for p in node.get("ports", ())}
    assert "trim/light_table.pot.case.jack_wiper" in connected
    assert "programmer/light_table.programmer.console.pot_0_return" in connected
    _, gains = lts.programmed_steady_gains(doc, {0: 1.0})
    assert .34 < gains[0] < .36
    _, turned = lts.programmed_steady_gains(doc, {0: 1.0}, {0: .7})
    assert .69 < turned[0] < .71
    moved = [*placements[:-1], lts.Placement("trim", ltp.convenience_pot(.35), (2, 1, .4))]
    longer = lts.compose_programmed_lasers(moved, {0: "green"},
                                           pot_channels={0: "trim"}, floor_y_m=0)
    assert next(e["cable_length_m"] for e in longer["edges"] if e["identity"] ==
                "pot-0-lead/pot-0-lead.run") > run["cable_length_m"]
    assert lts.programmed_steady_gains(longer, {0: 1.0})[1][0] != gains[0]


def test_programmed_lasers_are_connected_by_real_routed_machine_cables():
    placements = [lts.Placement("supply", ltp.bench_supply(), (-0.5, 1, 0)),
                  lts.Placement("programmer", ltp.stage_programmer(), (0.5, 1, 0)),
                  lts.Placement("green", ltp.laser_module(), (0, 1, 1)),
                  lts.Placement("violet", ltp.laser_module(profile="laser_405nm_violet"),
                                (0.25, 1, 1))]
    doc = lts.compose_programmed_lasers(placements, {0: "green", 1: "violet"}, floor_y_m=0)
    runs = {e["identity"]: e for e in doc["edges"]
            if e.get("constraint") == "insulated-copper-wire"}
    assert set(runs) == {"bench-feed/bench-feed.run",
                         "laser-0-lead/laser-0-lead.run",
                         "laser-1-lead/laser-1-lead.run"}
    for run in runs.values():
        assert run["transport_domain"] == "electrical"
        assert [core["role"] for core in run["conductors"]] == ["positive", "return"]
        assert all(core["resistance_ohm"] > 0 for core in run["conductors"])
    contacts = {p["connected_to"] for n in doc["nodes"]
                if n.get("placement") in {"bench-feed", "laser-0-lead", "laser-1-lead"}
                for p in n.get("ports", ())}
    assert "supply/light_table.supply.case.jack_positive" in contacts
    assert "programmer/light_table.programmer.console.input_negative" in contacts
    assert "programmer/light_table.programmer.console.laser_1_positive" in contacts
    assert "violet/light_table.laser.back_plate.contact_negative" in contacts
    shifted = [*placements[:2], lts.Placement("green", ltp.laser_module(), (0, 1, 1.5)),
               placements[3]]
    moved = lts.compose_programmed_lasers(shifted, {0: "green", 1: "violet"}, floor_y_m=0)
    moved_run = next(e for e in moved["edges"]
                     if e["identity"] == "laser-0-lead/laser-0-lead.run")
    assert moved_run["cable_length_m"] > runs["laser-0-lead/laser-0-lead.run"]["cable_length_m"]
    currents, gains = lts.programmed_steady_gains(doc, {0: 1.0, 1: 0.5})
    assert 0.94 < gains[0] < 1.0
    assert 0.48 < gains[1] < 0.51
    assert currents[0] > currents[1] > 0
    _, off = lts.programmed_steady_gains(doc, {0: 0.0, 1: 0.5})
    assert off[0] == 0
    assert off[1] > gains[1]  # the shared bench lead drops less voltage
    lts.sync_programmed_emitters(doc, gains)
    emitters = {n["placement"]: n["emitter"] for n in doc["nodes"] if n.get("emitter")}
    assert emitters["green"]["gain"] == gains[0]
    assert emitters["violet"]["gain"] == gains[1]
    _, transient = lts.run_programmed_table(doc, {0: 1.0, 1: 0.0},
                                            seconds=3e-6, switch_on_s=2e-6, dt=1e-6)
    assert transient[0][2] == {0: 0.0, 1: 0.0}
    assert transient[-1][1][0] > 0
    assert transient[-1][2][1] == 0.0
    # An earlier loose supply belongs to the composed scene but has no cable.
    # Both DC and dt paths must still take the wired placement named supply.
    loose = lts.Placement("loose-supply", ltp.bench_supply(volts=3.0), (-1, 1, 0))
    with_loose = lts.compose_programmed_lasers([loose, *placements],
                                               {0: "green", 1: "violet"}, floor_y_m=0)
    _, wired_gains = lts.programmed_steady_gains(with_loose, {0: 1.0, 1: 0.0})
    assert wired_gains[0] > 0.9
    engine, loose_log = lts.run_programmed_table(with_loose, {0: 1.0, 1: 0.0},
                                                 seconds=3e-6, switch_on_s=2e-6, dt=1e-6)
    assert engine.driven["supply"](3e-6) == ltp.kit("cps_supply_v")
    assert loose_log[-1][1][0] == transient[-1][1][0]
    tick0, _, first = lts.programmed_state_at_tick(placements, {0: "green", 1: "violet"},
                                                  {0: 1.0, 1: 0.5}, floor_y_m=0)
    tick1, _, second = lts.programmed_state_at_tick(shifted, {0: "green", 1: "violet"},
                                                   {0: 0.25, 1: 0.5}, floor_y_m=0)
    assert first[0] > second[0] > 0
    assert tick1["programmed_lasers"] == tick0["programmed_lasers"]
    assert next(e for e in tick1["edges"] if e["identity"] ==
                "laser-0-lead/laser-0-lead.run")["cable_length_m"] > next(
                e for e in tick0["edges"] if e["identity"] ==
                "laser-0-lead/laser-0-lead.run")["cable_length_m"]


def test_the_drive_circuit_lights_the_lamp_through_the_dt_system():
    doc = _table()
    engine, log = lts.run_drive(doc, "laser_drive", seconds=20e-6, switch_on_s=2e-6, dt=1e-6)
    assert log[0][1] == pytest.approx(0.0, abs=1e-12)         # before switch-on
    # steady state: the supply across its own resistance, both wires and the module
    circuit = lts.drive_circuit(doc, "laser_drive")
    series = sum(b.value for b in circuit.branches if b.kind == "resistor")
    current = ltp.kit("cps_supply_v") / series
    assert log[-1][1] == pytest.approx(current, rel=1e-6)
    assert 0.99 < log[-1][2] < 1.0                             # the wires drop a little
    lts.sync_emitters(doc, "laser_drive", log[-1][2])
    (emitter,) = [n["emitter"] for n in doc["nodes"] if n.get("emitter")]
    assert emitter["gain"] == log[-1][2] and emitter["circuit"] == "laser_drive"


@pytest.mark.parametrize("name", sorted(studio_materials.BRIDGE))
def test_every_bridged_material_has_a_studio_transport_row(name):
    row = studio_materials.transport_row(name)
    assert set(row) >= {"albedo", "rough", "metal", "trans", "ior", "opacity", "glass"}
    assert all(0.0 <= a <= 1.0 for a in row["albedo"])


def test_the_bridge_reads_the_physical_record_first():
    mirror = studio_materials.transport_row("aluminum_mirror")
    rec = studio_materials.optical_record("aluminum_mirror")
    r = ((rec.n_d - 1) ** 2 + rec.k ** 2) / ((rec.n_d + 1) ** 2 + rec.k ** 2)
    assert mirror["metal"] == 1.0 and mirror["albedo"] == (r, r, r)
    glass = studio_materials.transport_row("N-BK7")
    assert glass["opacity"] == 0.0 and glass["glass"] == "BK7"
    assert glass["ior"] == pytest.approx(1.5168, abs=1e-3)
    with pytest.raises(KeyError):
        studio_materials.transport_row("unobtainium")


def test_every_material_the_table_uses_is_bridged():
    doc = _table()
    used = {n["material"] for n in doc["nodes"] if not n.get("render_primitive") is False}
    used |= {e["material"] for e in doc["edges"] if e.get("in_view")}
    assert used <= set(studio_materials.BRIDGE)


def test_the_lamp_images_its_face_where_a_traced_ray_crosses_the_axis():
    """The part's paraxial thick-lens image against an exact Snell trace of
    a near-axis ray through the flat and the sphere."""
    graph = ltp.lamp_housing().build_graph()
    lens = next(n for n in graph["nodes"] if n.get("drawn_by"))
    face = next(n for n in graph["nodes"] if n.get("emitter"))["emitter"]["face_center_m"]
    optic = lens["optic"]
    n = ltp.kit("nbk7_nd")
    radius = optic["radius_of_curvature_m"]
    z0, zf, zv = face[2], optic["flat_m"][2], optic["vertex_m"][2]
    slope = 1e-4
    y = (zf - z0) * slope                                   # at the flat
    d = np.array([slope, 1.0]) / math.hypot(slope, 1.0)     # (y, z) direction
    d = np.array([d[0] / n, 0.0]); d[1] = math.sqrt(1 - d[0] ** 2)   # Snell at the flat (normal z)
    centre = zv - radius
    # meet the sphere |p - (0, centre)| = R from p = (y, zf)
    p = np.array([y, zf])
    q = p - np.array([0.0, centre])
    t = -q @ d + math.sqrt((q @ d) ** 2 - (q @ q - radius ** 2))
    p = p + t * d
    normal = (p - np.array([0.0, centre])) / radius
    cos_i = d @ normal
    sin_t = n * math.sqrt(1 - cos_i ** 2)
    tangent = d - cos_i * normal
    tangent /= np.linalg.norm(tangent)
    out = math.sqrt(1 - sin_t ** 2) * normal + sin_t * tangent
    z_axis = p[1] - p[0] * out[1] / out[0]
    assert z_axis == pytest.approx(lens["image_point_m"][2], rel=1e-5)
    assert lens["image_distance_m"] > optic["focal_length_m"]


def test_every_shape_direction_turns_with_its_placement():
    """Lofts, folded sheets, rings and flow plates are drawn along declared directions: a turned placement
    turns all of them (else they draw unturned among turned neighbours)."""
    import vehicle_mesh  # noqa: F401  (the mesher that reads them)
    quarter = np.array([[0.0, 0.0, 1.0], [0.0, 1.0, 0.0], [-1.0, 0.0, 0.0]])
    keys = ("loft_normal", "loft_u", "sheet_axis", "sheet_u", "sheet_v", "ring_axis", "flow_axis",
            "port_direction", "lathe_axis", "keyed_axis", "drum_axis")
    node = {k: [1.0, 0.0, 0.0] for k in keys}
    placed = lts._placed(node, quarter, np.array([5.0, 0.0, 0.0]))
    for k in keys:
        assert placed[k] == pytest.approx([0.0, 0.0, -1.0]), k
