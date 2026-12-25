"""Power and cooling fitted to a case (cooling_parts)."""
import numpy as np
import pytest

import connector_grid as cg
import cooling_parts as cp
import led_parts
import synth_rack_parts as srp

UNITS = {**led_parts.LED_PARTS, **{k: v for k, v in srp.SYNTH_RACK_PARTS.items()
                                    if k in ("band-split", "fft-combine")}}


def _inside(m):
    room = cp.interior(m)
    return room, room["y1"] - room["y0"]


@pytest.mark.parametrize("key", sorted(UNITS))
def test_the_supply_stands_inside_the_case(key):
    m = UNITS[key]()
    room, _h = _inside(m)
    supply = [p for p in m.parts if p.part_role in ("power-supply", "transformer", "power-dress", "heatsink")
              and not p.attributes.get("back_keepout")]
    assert any(p.part_role == "power-supply" for p in supply)
    for p in supply:
        (x, y, z), (ex, ey, ez) = p.position, p.half_extent_m
        assert y + ey <= room["y1"] + 1e-9, p.identity
        assert abs(x) + ex <= room["x"] + 1e-9, p.identity
        assert z - ez >= room["z_back"] - 1e-9, p.identity


@pytest.mark.parametrize("key", sorted(UNITS))
def test_the_law_board_gives_the_bay_its_corner(key):
    m = UNITS[key]()
    board = next(p for p in m.parts if p.part_role == "circuit-board")
    bay = next(p for p in m.parts if p.part_role == "power-supply")
    apart_x = board.position[0] + board.half_extent_m[0] <= bay.position[0] - bay.half_extent_m[0] + 1e-9
    apart_z = (board.position[2] - board.half_extent_m[2] >= bay.position[2] + bay.half_extent_m[2] - 1e-9)
    assert apart_x or apart_z


def test_a_1u_case_takes_a_switch_mode_board_and_a_2u_a_linear_supply():
    assert next(p for p in led_parts.signal_router().parts
                if p.part_role == "power-supply").attributes["supply"]["kind"] == "smps"
    kind = next(p for p in srp.SYNTH_RACK_PARTS["band-split"]().parts
                if p.part_role == "power-supply").attributes["supply"]["kind"]
    assert kind in ("toroid", "ei-open-frame", "pcb-encapsulated")


def test_choose_supply_respects_height_and_need():
    kind, va, *_ , y, _eff = cp.choose_supply(20.0, 0.060, 0.2)
    assert kind == "toroid" and va >= 25
    with pytest.raises(ValueError):
        cp.choose_supply(500.0, 0.020, 0.2)


@pytest.mark.parametrize("height,size", [(0.027, 0.025), (0.045, 0.040), (0.072, 0.060), (0.125, 0.120)])
def test_the_fan_is_the_largest_the_case_stands(height, size):
    assert cp.fit_fan_size(height) == size


def test_a_side_fan_stands_flush_and_inside():
    # short of a slide's length, so its side is free for the fan
    m, _xy, _z = srp.rack_chassis("unit", "unit", "", units=2, depth=0.14, rated_w=30.0, cooling="fan")
    room, h = _inside(m)
    fan = next(p for p in m.parts if p.part_role == "fan")
    assert fan.attributes["fan"]["size_m"] <= h
    assert fan.position[0] + fan.half_extent_m[0] <= room["x"] + 1e-9
    screws = [p for p in m.parts if p.identity.startswith(f"{fan.identity}_screw_")]
    assert len(screws) == 4
    for s in screws:
        assert s.attributes["fastener"]["head"] == "flat"
        assert s.position[0] + s.half_extent_m[0] <= room["hx"] + 1e-9
    holes = [p for p in m.parts if "fan_grille_hole_" in p.identity]
    assert holes and holes[0].attributes["thermal"]["flow"] == "out"


@pytest.mark.parametrize("mode", ["passive", "rear", "heatsink"])
def test_every_mode_fits_and_a_back_mounted_part_keeps_the_grid_off_it(mode):
    import lab_instrument as lab
    m, _xy, depth = srp.rack_chassis("unit", "unit", "", units=2, depth=0.14, rated_w=30.0, cooling=mode)
    keep = [p for p in m.parts if p.attributes.get("back_keepout")]
    if mode == "passive":
        assert not keep and any(p.attributes.get("grille") for p in m.parts)
        return
    assert keep
    (x0, x1, _y0, _y1), _z = cg.back_region(m)
    for p in keep:
        assert p.position[0] + p.half_extent_m[0] < x0 or p.position[0] - p.half_extent_m[0] > x1
    if mode == "heatsink":
        sink = next(p for p in m.parts if p.part_role == "heatsink" and "thermal" in p.attributes
                    and "r_th_k_per_w" in p.attributes["thermal"])
        assert 0.1 < sink.attributes["thermal"]["r_th_k_per_w"] < 20.0


def test_the_cover_takes_its_grilles_and_fan_screws_with_it():
    import lab_instrument as lab
    m = srp.SYNTH_RACK_PARTS["band-split"]()
    nodes = lab.case_open(m.build_graph())["nodes"]
    assert not [n for n in nodes if n.get("hull") == "wrapper-grille"]
    assert [n for n in nodes if n.get("part_role") == "fan"]


def test_detailed_fans_are_drawn_as_built():
    import fasteners
    doc = fasteners.detailed(srp.SYNTH_RACK_PARTS["band-split"]().build_graph())
    fan = next(n for n in doc["nodes"] if n.get("part_role") == "fan")
    assert fan["shape"] == "rounded-loft"
    names = {n["identity"] for n in doc["nodes"]}
    assert {f"{fan['identity']}.hub", f"{fan['identity']}.bore"} <= names
    assert sum(f"{fan['identity']}.blade_" in i for i in names) == cp.BLADES


@pytest.mark.parametrize("key", sorted(UNITS))
@pytest.mark.parametrize("mode", cp.LATCH_MODES)
def test_every_power_board_carries_its_latch(key, mode):
    m = UNITS[key]()
    for p in list(m.parts):
        if p.part_role in ("power-supply", "transformer", "power-dress", "heatsink", "fan", "grille"):
            m.parts.remove(p)
    cp.fit_power(m, latch={"mode": mode})
    board = next(p for p in m.parts if p.part_role == "power-supply")
    latch = board.attributes["power_latch"]
    assert latch["mode"] == mode
    assert 0.0 < latch["off_v"] <= latch["on_v"] <= latch["nominal_v"]
    assert latch["good_turns"] >= 0
    assert board.attributes["nodus_row"]["row"] == "power_latch"


def test_a_power_board_with_a_rear_rocker_is_switched_by_it():
    m = UNITS[sorted(UNITS)[0]]()
    rocker = next((p for p in m.parts if p.attributes.get("power_switch")), None)
    latch = cp.power_latch(m)
    assert latch["switch"] == (rocker.identity if rocker else None)
    assert latch["mode"] == "auto"                    # the rocker breaks the latch's supply, it does not order it
    board = next(p for p in m.parts if p.part_role == "power-supply").attributes
    circuit = board["switch_circuit"]
    assert circuit["switch"] == rocker.identity
    assert board["nodus_row"]["flow"][:2] == ["power_switch", "power_latch"]
    parts = {p.identity: p for p in m.parts}
    inlet = next(p for p in m.parts if p.part_role == "power-inlet")
    assert [(c["name"], c["pin"]) for c in circuit["conductors"]] == [("line", 1), ("common", 2), ("ground", 3)]
    assert [c.get("through") for c in circuit["conductors"]] == [rocker.identity, None, None]
    header, = {c["to"] for c in circuit["conductors"]}
    for c in circuit["conductors"]:
        wire = parts[c["wire"]]
        ends = np.asarray(wire.attributes["sweep_points_m"])[[0, -1]] + wire.position
        source = rocker if c.get("through") else inlet
        assert np.all(np.abs(ends[0] - source.position)[:2] <= 0.015)
        assert np.all(np.abs(ends[1] - parts[header].position) <= np.asarray(parts[header].half_extent_m) + 1e-6)


def test_a_latch_with_its_volts_backwards_is_refused():
    m = UNITS[sorted(UNITS)[0]]()
    with pytest.raises(ValueError):
        cp.power_latch(m, latch={"on_fraction": 0.5, "off_fraction": 0.9})
    with pytest.raises(ValueError):
        cp.power_latch(m, latch={"mode": "sometimes"})
