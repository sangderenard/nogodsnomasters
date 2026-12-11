"""The rack's earth: no ground posts on the fronts, terminals on every
powered back, the rack's bar, the straps, the solve and its law; and the
fasteners they are made of."""
import copy

import numpy as np
import pytest
import sympy as sp

import fasteners
import ground_law
import lab_instrument as lab
import rack_ground
import rack_parts
import studio_parts


@pytest.fixture(scope="module")
def catalogue():
    out = {}
    for key, build in studio_parts.instrument_builders().items():
        if key.startswith(("crt-", "synth-rack")):
            continue
        out[key] = build()
    return out


def _nodes(machine):
    return machine.build_graph()["nodes"]


def test_no_instrument_has_a_ground_post_on_its_front(catalogue):
    for key, m in catalogue.items():
        assert not [n for n in _nodes(m) if n.get("part_role") == "ground-post"], key


def test_every_powered_instrument_has_its_ground_terminals_on_its_back(catalogue):
    for key, m in catalogue.items():
        nodes = _nodes(m)
        inlets = [n for n in nodes if n.get("part_role") == "power-inlet"]
        blocks = [n for n in nodes if n.get("part_role") == "ground-terminal-block"]
        assert len(blocks) == len(inlets), key
        for block in blocks:
            assert block["ground_terminals"]["mode"] == "linked"
            green = [n for n in nodes if n["identity"].endswith("ground_chassis_screw")]
            assert green and green[0]["material"] == "green-earth-screw"
            assert green[0]["fastener"]["thread"] == "10-32"
            # on the back, facing out of it
            assert block["reference_position"][2] <= inlets[0]["reference_position"][2] + 0.01


def test_a_ground_mode_takes_the_link_out_and_puts_it_back():
    import tone_generator_parts as tone
    m = tone.tone_generator()
    links = lambda: [p for p in m.parts if p.part_role == "ground-link"]  # noqa: E731
    assert len(links()) == 1
    lab.set_ground_mode(m, "floating")
    assert not links()
    lab.set_ground_mode(m, "linked")
    assert len(links()) == 1
    assert abs(lab.ground_common_admittance("linked")) > 100.0
    assert abs(lab.ground_common_admittance("floating")) < 1e-6
    lifted = lab.ground_common_admittance("lifted")
    assert lifted.real == pytest.approx(0.01) and lifted.imag > 0.0


def test_the_rack_has_an_earth_bar_a_tap_per_unit_and_a_stud():
    m = rack_parts.equipment_rack(16)
    roles = [p.part_role for p in m.parts]
    assert roles.count("earth-bar") == 1
    assert roles.count("earth-tap") == 16
    assert roles.count("earth-stud") == 1
    taps = [p for p in m.parts if p.part_role == "earth-tap"]
    for u, tap in enumerate(taps):
        assert tap.ports[0].role == "rack-ground"
        assert tap.position[1] == pytest.approx(rack_parts.bottom_of_units() + (u + 0.5) * lab.RACK_U)


def test_fasteners_are_real_sizes_and_detail_into_turned_parts():
    assert fasteners.THREADS["10-32"][0] == pytest.approx(0.004826)
    assert fasteners.THREADS["1/4-20"][1] == pytest.approx(0.00127)
    screw = fasteners.fastener("s", (0, 0, 0), (0, 0, 1), thread="10-32", head="oval", washer="cup")
    from machines import Machine
    host = Machine(identity="h", label="h", power="self-contained", medium="mechanical", note="")
    host.parts = [screw]
    doc = fasteners.detailed_fasteners(host.build_graph())
    names = sorted(n["identity"] for n in doc["nodes"])
    assert names[0] == "s" and "s.washer" in names and any(".drive_" in n for n in names)
    assert next(n for n in doc["nodes"] if n["identity"] == "s")["shape"] == "lathe"
    # idempotent
    assert len(fasteners.detailed_fasteners(doc)["nodes"]) == len(doc["nodes"])


def test_lathe_teeth_cut_a_star():
    from mesh_primitives import lathe_mesh
    v, _n = lathe_mesh((0, 0, 0), (0, 0, 1), [(0, 0.001), (0, 0.002), (0.0005, 0.002), (0.0005, 0.001),
                                              (0, 0.001)], 20, smooth=False, lobes=(0.0015, 0.0))
    r = np.hypot(v[:, 0], v[:, 1])
    assert r.max() == pytest.approx(0.002) and np.isclose(r, 0.0015).any()


@pytest.fixture(scope="module")
def rack():
    import crt_bench
    return crt_bench.whole_bench().document


def test_the_rack_ears_land_on_the_rails_holes(rack):
    holes = np.array([n["reference_position"][:2] for n in rack["nodes"]
                      if n["identity"].startswith("rack/") and ".hole_" in n["identity"]])
    screws = [n for n in rack["nodes"] if ".rack_screw_" in n["identity"]]
    assert screws
    for n in screws:
        d = np.min(np.hypot(*(holes - np.asarray(n["reference_position"][:2])).T))
        assert d < 1e-6, n["identity"]


def test_every_instrument_is_strapped_to_the_bar_and_the_bar_to_the_strip(rack):
    blocks = rack_ground.ground_blocks(rack)
    assert blocks
    for pl in blocks:
        assert rack_ground._lead_ohm(rack, f"earth_strap_{pl}") is not None, pl
    assert rack_ground._lead_ohm(rack, "earth_bond") is not None


def _law_potentials(doc, outlet_v):
    node = rack_ground.ground_law_node(doc)
    values = {**ground_law.PARAMS, **node["law"]["parameters"],
              **{f"outlet_{k}_v": outlet_v for k in range(ground_law.OUTLETS)}}
    subs = {sp.Symbol(k, real=True): v for k, v in values.items()}
    return {str(eq.lhs): float(eq.rhs.xreplace(subs))
            for eq in ground_law.stage_laws()["earth"]}, node["law"]["slots"]


def test_the_earth_law_is_the_network_solved(rack):
    law, slots = _law_potentials(rack, 120.0)
    ref = rack_ground.solve_earth(rack)
    assert slots
    for k, pl in slots.items():
        for kind in ("chassis", "common"):
            assert law[f"{kind}_{k}_v"] == pytest.approx(abs(ref[f"{kind}@{pl}"]), rel=1e-6, abs=1e-12)
    assert law["rack_bar_v"] == pytest.approx(abs(ref["rack_bar"]), rel=1e-6)
    # leakage only: microvolts to millivolts on the chassis, never more
    assert 0.0 < law["rack_bar_v"] < 0.05


def test_lifting_a_ground_opens_its_loop(rack):
    doc = copy.deepcopy(rack)
    before = rack_ground.cable_hum(doc)
    pl = next(iter(rack_ground.ground_blocks(doc)))
    rack_ground.set_ground_mode(doc, pl, "floating")
    after = rack_ground.cable_hum(doc)
    common = rack_ground.solve_earth(doc)
    chassis = rack_ground.solve_earth(rack)
    assert common[f"chassis@{pl}"] != chassis[f"chassis@{pl}"] or before != after
    link = [n for n in doc["nodes"] if n.get("placement") == pl and n.get("part_role") == "ground-link"]
    assert link and link[0]["in_view"] is False


def test_a_fault_lifts_the_chassis_and_the_earth_carries_it(rack):
    pl = next(iter(rack_ground.ground_blocks(rack)))
    phi = rack_ground.solve_earth(rack, faults={pl: 10.0})
    # 10 A through milliohms of earth: tens of millivolts, not mains
    assert 0.001 < abs(phi[f"chassis@{pl}"]) < 1.0
