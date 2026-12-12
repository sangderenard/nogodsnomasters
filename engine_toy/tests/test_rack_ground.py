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
    """Every powered rack unit (a rack-form front panel and a mains entry: an inlet, or a UPS's own cord) has
    one ground terminal block on its back. A monolight or other free-standing gear is earthed through its
    inlet alone, and a rack is checked unit by unit."""
    for key, m in catalogue.items():
        units = {}
        for n in _nodes(m):
            unit = n["identity"].split("/", 1)[0] if "/" in n["identity"] else ""
            units.setdefault(unit, []).append(n)
        for unit, nodes in units.items():
            if not any(n.get("hull") == "front-panel" and n.get("rack") for n in nodes):
                continue
            inlets = [n for n in nodes if n.get("part_role") in ("power-inlet", "mains-cord")]
            blocks = [n for n in nodes if n.get("part_role") == "ground-terminal-block"]
            if not inlets:
                continue
            assert len(blocks) == 1, (key, unit)
            block = blocks[0]
            assert block["ground_terminals"]["mode"] == "linked"
            green = [n for n in nodes if n["identity"].endswith("ground_chassis_screw")]
            assert green and green[0]["material"] == "green-earth-screw"
            assert green[0]["fastener"]["thread"] == "10-32"
            # on the back, facing out of it
            assert block["face_normal"][2] < 0, (key, unit)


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


def _earth_law(doc, outlet_v=120.0, faults=None):
    """ground_law's outputs at the columns wire_ground and the helpers set,
    its one linear solve done by numpy (as test_rack_power does the strip's)."""
    from src.common.tensors.symbolic_linalg import LinearSolve, LinearSolveComponent
    node = rack_ground.ground_law_node(doc)
    slots = {pl: int(k) for k, pl in node["law"]["slots"].items()}
    values = {**ground_law.PARAMS, **node["law"]["parameters"],
              **{f"outlet_{k}_v": outlet_v for k in range(ground_law.OUTLETS)},
              **{f"chassis_{slots[pl]}_fault_a": a for pl, a in (faults or {}).items()}}
    sub = {sp.Symbol(k, real=True): v for k, v in values.items()}
    eqs = _EARTH[0] if _EARTH else _EARTH.append(ground_law.stage_laws()["earth"]) or _EARTH[0]
    solve = next(iter(eqs[0].rhs.atoms(LinearSolve)))
    x = np.linalg.solve(np.array(solve.matrix.xreplace(sub).tolist(), dtype=float),
                        np.array(solve.rhs.xreplace(sub).tolist(), dtype=float).ravel())
    comp = {c: x[c.index] for e in eqs for c in e.rhs.atoms(LinearSolveComponent)}
    return {str(e.lhs): float(e.rhs.xreplace(comp).xreplace(sub)) for e in eqs}, node["law"]


_EARTH = []


def _agrees(doc, faults=None):
    law, meta = _earth_law(doc, faults=faults)
    ref = rack_ground.solve_earth(doc, faults=faults)
    assert meta["slots"]
    for k, pl in meta["slots"].items():
        for kind in ("chassis", "common"):
            want = abs(ref[f"{kind}@{pl}"])
            assert law[f"{kind}_{k}_v"] == pytest.approx(want, rel=1e-6, abs=1e-12), (kind, pl)
    assert law["rack_bar_v"] == pytest.approx(abs(ref["rack_bar"]), rel=1e-6, abs=1e-12)
    assert law["strip_earth_v"] == pytest.approx(abs(ref["strip_earth"]), rel=1e-6, abs=1e-12)
    return law, meta


def test_the_earth_law_is_a_nodal_law_on_the_power_canvas():
    from src.common.tensors.symbolic_linalg import LinearSolve
    assert ground_law.CANVAS == "power"
    eqs = ground_law.stage_laws()["earth"]
    assert len({a for e in eqs for a in e.rhs.atoms(LinearSolve)}) == 1
    # its modes are the terminals' own components
    for mode, comps in (("linked", [("resistor", ground_law.LINK_OHM)]),
                        ("lifted", [("resistor", ground_law.LIFT_OHM), ("capacitor", ground_law.LIFT_F)]),
                        ("floating", [("resistor", ground_law.FLOAT_OHM), ("capacitor", ground_law.FLOAT_F)])):
        assert lab.ground_common_components(mode) == comps


def test_the_earth_law_solves_the_network_the_placed_conductors_make(rack):
    law, _meta = _agrees(rack)
    # leakage only: microvolts to millivolts on the chassis, never more
    assert 0.0 < law["rack_bar_v"] < 0.05


@pytest.mark.parametrize("mode", ["lifted", "floating"])
def test_a_ground_mode_is_a_column_and_the_law_follows_it(rack, mode):
    doc = copy.deepcopy(rack)
    pl = next(iter(rack_ground.ground_blocks(doc)))
    before, meta = _earth_law(doc)
    rack_ground.set_ground_mode(doc, pl, mode)
    after, _ = _agrees(doc)
    k = next(k for k, p in meta["slots"].items() if p == pl)
    assert after[f"common_{k}_v"] != pytest.approx(before[f"common_{k}_v"], rel=1e-9)
    link = [n for n in doc["nodes"] if n.get("placement") == pl and n.get("part_role") == "ground-link"]
    assert link and link[0]["in_view"] is False


def test_a_strap_taken_off_is_a_column_and_the_law_follows_it(rack):
    doc = copy.deepcopy(rack)
    pl = next(iter(rack_ground.ground_blocks(doc)))
    rack_ground.unstrap(doc, pl)
    _agrees(doc)


def test_a_cable_unpatched_is_a_column_and_the_law_follows_it(rack):
    doc = copy.deepcopy(rack)
    runs = rack_ground._shield_runs(doc)
    assert runs
    rack_ground.unpatch(doc, runs[0][0])
    _agrees(doc)


def test_a_fault_lifts_the_chassis_and_the_earth_carries_it(rack):
    pl = next(iter(rack_ground.ground_blocks(rack)))
    law, meta = _agrees(rack, faults={pl: 10.0})
    k = next(k for k, p in meta["slots"].items() if p == pl)
    # 10 A through milliohms of earth: tens of millivolts, not mains
    assert 0.001 < law[f"chassis_{k}_v"] < 1.0


def test_a_chassis_that_has_lost_its_earth_sits_under_line_volts(rack):
    """Its cord's earth broken, its strap off and no cable patched to it: the chassis floats on its Y-capacitor against its strays, a
    capacitive divider: a real, dangerous fraction of line volts, never more than the line itself."""
    import power_strip_law
    doc = copy.deepcopy(rack)
    pl = next(iter(rack_ground.ground_blocks(doc)))
    rack_ground.unstrap(doc, pl)
    _law, meta = _earth_law(doc)
    k = next(k for k, p in meta["slots"].items() if p == pl)
    node = rack_ground.ground_law_node(doc)
    params = node["law"]["parameters"]
    params[f"outlet_{k}_earth_s"] = 0.0
    for name in params:                            # and nothing patched to it (its shields would earth it)
        if name.startswith("shield_") and f"common_{k}__" in name or name.endswith(f"__common_{k}_s"):
            params[name] = 0.0
    lost, _ = _earth_law(doc)
    line = power_strip_law.PARAMS["wall_v"]
    assert 1.0 < lost[f"chassis_{k}_v"] < line
