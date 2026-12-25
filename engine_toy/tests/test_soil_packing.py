"""The soil packing laws, evaluated as the symbols they are written in: nothing here is compiled."""
import math

import pytest
import sympy as sp

import excavation_water as soil

CELL = .6
CELL_L = 1000. * CELL**3
STATE = ("past_pa", "void_ratio", "compression_index", "densest_void_ratio", "loose_packing")


def _call(law, inputs, outputs):
    symbols = [sp.Symbol(name, nonnegative=True) for name in inputs]
    equations = law()
    assert tuple(str(e.lhs) for e in equations) == outputs
    assert set().union(*(e.rhs.free_symbols for e in equations)) == set(symbols)
    function = sp.lambdify(symbols, [e.rhs for e in equations], "math")
    return lambda **values: dict(zip(outputs, function(*(values[name] for name in inputs)), strict=True))


wall = _call(soil.wall_press, soil.WALL_PRESS_INPUTS, soil.WALL_PRESS_OUTPUTS)
wheel = _call(soil.wheel_press, soil.WHEEL_PRESS_INPUTS, soil.WHEEL_PRESS_OUTPUTS)
pack = _call(soil.soil_packing, soil.PACKING_INPUTS, soil.PACKING_OUTPUTS)


def settings(material):
    return soil.packing_settings(material)


def press_row(material, closed, *, depth=1.5, height=2.4, packing=1., water=0., cells=8):
    """A wall closes `closed` of the first cell of a row `depth` under the grade; each cell hands on to the next."""
    numbers = settings(material)
    resting = numbers["dry_density_kg_m3"] * 9.81 * depth
    carried, wet, row = 0., 0., []
    for i in range(cells):
        force = wall(resting_pa=resting, friction_rad=numbers["friction_rad"], cohesion_pa=numbers["cohesion_pa"],
                     distance_m=(i + .5) * CELL, rise_m=height - depth, cell_m=CELL)
        cell = pack(solid=packing + carried, packing=packing, room=1. - closed if i == 0 else 1., settle=0.,
                    resting_pa=resting, water_l=water + wet, cell_l=CELL_L, **force,
                    **{name: numbers[name] for name in STATE})
        carried, wet = cell["pushed_on"], cell["water_on_l"]
        row.append(cell)
    return row


@pytest.mark.parametrize("material", ("topsoil", "clay-loam-subsoil", "clay", "concrete-sand"))
@pytest.mark.parametrize("packing", (.8, 1.))
def test_no_solid_and_no_water_is_made_or_lost(material, packing):
    row = press_row(material, .5, packing=packing, water=90.)
    assert sum(c["solid_next"] for c in row) + row[-1]["pushed_on"] == pytest.approx(8 * packing)
    assert sum(c["water_next_l"] for c in row) + row[-1]["water_on_l"] == pytest.approx(8 * 90.)
    assert all(c["height"] <= 1. + 1e-9 and c["packing_next"] >= packing for c in row)


def test_the_nearest_cells_pack_first_and_only_as_far_as_they_must():
    most = press_row("topsoil", .5, packing=.85)[0]["packing_next"]
    row = [c["packing_next"] for c in press_row("topsoil", .08, packing=.85, depth=.9)]
    assert row == sorted(row, reverse=True) and row[0] > .86 and row[-1] == .85
    # a small push is taken whole by the first cell, which stops short of what it could take
    slight = press_row("topsoil", .02, packing=.85)
    assert slight[0]["pushed_on"] == pytest.approx(0., abs=1e-12)
    assert .85 < slight[0]["packing_next"] < most and slight[1]["packing_next"] == .85


def test_empty_room_in_a_cell_is_filled_before_anything_packs():
    numbers = settings("topsoil")
    cell = pack(solid=.5, packing=1., room=.6, settle=0., reach=1., pressure_pa=9e4, resting_pa=2e4, water_l=0.,
                cell_l=CELL_L, **{name: numbers[name] for name in STATE})
    assert cell["packing_next"] == 1. and cell["pushed_on"] == 0. and cell["height"] == .5


def test_loose_fill_takes_a_wall_that_undisturbed_ground_pushes_out():
    def packed(packing):
        closed = .1 / CELL
        return 1. - press_row("topsoil", closed, packing=packing)[-1]["pushed_on"] / (closed * packing)
    assert .02 < packed(1.) < .35                       # little, but not nothing: a wall presses harder than feet have
    assert packed(1. / 1.17) == pytest.approx(1.)       # fill dug out and put back: this project's loam swells by .17


def test_packed_soil_stays_packed_and_a_second_pass_adds_nothing():
    numbers = {name: settings("topsoil")[name] for name in STATE}
    press = wheel(resting_pa=3.8e3, contact_pa=230e3, contact_radius_m=.12, depth_m=.3)
    first = pack(solid=.85, packing=.85, room=1., settle=1., reach=1., resting_pa=3.8e3, water_l=0., cell_l=CELL_L,
                 **press, **numbers)
    again = pack(solid=first["solid_next"], packing=first["packing_next"], room=1., settle=1., reach=1.,
                 resting_pa=3.8e3, water_l=0., cell_l=CELL_L, **press, **numbers)
    rested = pack(solid=first["solid_next"], packing=first["packing_next"], room=1., settle=1., reach=1.,
                  pressure_pa=3.8e3, resting_pa=3.8e3, water_l=0., cell_l=CELL_L, **numbers)
    assert first["packing_next"] > .95 and first["height"] < .9
    assert again["packing_next"] == pytest.approx(first["packing_next"]) == rested["packing_next"]


def test_no_pressure_packs_past_the_proctor_density():
    for material in ("topsoil", "clay-loam-subsoil", "clay", "concrete-sand"):
        numbers = settings(material)
        cell = pack(solid=1., packing=1., room=1., settle=1., reach=1., pressure_pa=1e12, resting_pa=1e4, water_l=0.,
                    cell_l=CELL_L, **{name: numbers[name] for name in STATE})
        dense = cell["packing_next"] * numbers["dry_density_kg_m3"]
        assert dense == pytest.approx(max(soil.PROCTOR_DENSEST_KG_M3[soil_class(material)],
                                          numbers["dry_density_kg_m3"]))


def soil_class(material):
    from material_physics import AGGREGATES
    return AGGREGATES[material].uscs


def test_the_line_gives_the_strain_measured_at_120_kpa_on_loam():
    """Schjonning (2023) equation 6, where the soil's past pressure is read from it; and near it up to 180 kPa."""
    numbers = {name: settings("topsoil")[name] for name in STATE}

    def strain(pressure):
        return 1. - pack(solid=1., packing=1., room=1., settle=1., reach=1., pressure_pa=pressure, resting_pa=3.8e3,
                         water_l=0., cell_l=CELL_L, **numbers)["height"]

    def measured(kpa):
        return 1.02 * 10 ** (.677 + .00524 * kpa - 6.272 * .027 - 1.443 * 1.3 - .392 * 2 + .408 * 2 * .107)
    assert strain(120e3) == pytest.approx(measured(120.))
    assert strain(180e3) == pytest.approx(measured(180.), abs=.025)
    assert strain(60e3) == pytest.approx(measured(60.), abs=.015)


def test_loose_fill_bears_its_own_weight_and_a_faint_pressure_packs_it_faintly():
    numbers = {name: settings("topsoil")[name] for name in STATE}
    loose = numbers["loose_packing"]

    def packed(extra):
        return pack(solid=loose, packing=loose, room=1., settle=1., reach=1., pressure_pa=1.9e4 + extra, resting_pa=1.9e4,
                    water_l=0., cell_l=CELL_L, **numbers)["packing_next"]
    assert packed(0.) == pytest.approx(loose)
    assert loose < packed(1e3) < loose + .01 < packed(1e4) < packed(1e5)


def test_loose_fill_packs_as_the_measured_tests_did():
    """Tang et al. 2009, figure 3, test 25: sieved silty clay loam put in at void ratio 0.98 and pressed from 15 kPa. The
    measured values are read by eye off the figure, to about 0.02."""
    natural, start = settings("clay-loam-subsoil")["void_ratio"], .98
    numbers = {name: settings("clay-loam-subsoil")[name] for name in STATE}
    numbers["loose_packing"] = loose = (1. + natural) / (1. + start)
    for pressure, measured in ((30e3, .93), (50e3, .875), (100e3, .765)):
        cell = pack(solid=loose, packing=loose, room=1., settle=1., reach=1., pressure_pa=pressure, resting_pa=15e3,
                    water_l=0., cell_l=CELL_L, **numbers)
        assert (1. + natural) / cell["packing_next"] - 1. == pytest.approx(measured, abs=.04)


def test_undisturbed_ground_keeps_its_own_line_and_fill_is_done_after_two_presses():
    """One packing number cannot tell fill packed past its natural density from old ground, so there a second press goes on
    along the old ground's line, by at most .02 where wheels and walls press. A third adds nothing."""
    for material in ("topsoil", "clay-loam-subsoil", "clay", "concrete-sand"):
        numbers = {name: settings(material)[name] for name in STATE}
        loose, past = numbers["loose_packing"], numbers["past_pa"]

        def packed(packing, pressure, resting=8e3):
            return pack(solid=.8, packing=packing, room=1., settle=1., reach=1., pressure_pa=pressure, resting_pa=resting,
                        water_l=0., cell_l=CELL_L, **numbers)["packing_next"]
        assert packed(1., .9 * past) == 1. < packed(1., 1.5 * past)
        soil_of = {"friction_rad": settings(material)["friction_rad"], "cohesion_pa": settings(material)["cohesion_pa"]}
        by_wheel = [(resting, resting + contact) for resting in (2e3, 3e3, 4e3) for contact in (3e4, 1e5, 2.3e5)]
        by_wall = [(resting, wall(resting_pa=resting, distance_m=.3, rise_m=1., cell_m=CELL, **soil_of)["pressure_pa"])
                   for resting in (4e3, 1e4, 2e4, 4e4, 7e4)]
        for resting, pressure in by_wheel + by_wall:
            once = packed(loose, pressure, resting)
            twice = packed(once, pressure, resting)
            assert loose < once <= max(1., packed(1., pressure, resting)) + 1e-9
            assert once <= twice < once + .02 and packed(twice, pressure, resting) == pytest.approx(twice)


def test_the_one_product_the_ground_calls_is_the_three_laws():
    press = _call(soil.soil_press, soil.PRESS_INPUTS, soil.PRESS_OUTPUTS)
    numbers = settings("clay-loam-subsoil")
    state = {name: numbers[name] for name in STATE}
    cell = {"solid": 1.1, "packing": .9, "room": .8, "water_l": 30., "cell_l": CELL_L, "resting_pa": 2e4, **state}
    at = {"distance_m": .4, "rise_m": 1.5, "cell_m": CELL}
    soil_of = {"friction_rad": numbers["friction_rad"], "cohesion_pa": numbers["cohesion_pa"]}
    patch = {"contact_pa": 230e3, "contact_radius_m": .12, "depth_m": .3}
    by_wall = press(settle=0., **cell, **at, **soil_of, **patch)
    parts = pack(settle=0., **cell, **wall(resting_pa=2e4, **at, **soil_of))
    assert {name: by_wall[name] for name in parts} == pytest.approx(parts)
    by_wheel = press(settle=1., **cell, **at, **soil_of, **patch)
    parts = pack(settle=1., reach=1., **cell, **wheel(resting_pa=2e4, **patch))
    assert {name: by_wheel[name] for name in parts} == pytest.approx(parts) and by_wheel["reach"] == 1.


def test_the_grounds_soils_and_the_fill_beside_the_house():
    rows, (fill, depth) = soil.ground_soils(("topsoil", "stone"))
    assert len(rows) == 3 and fill == 2 and depth == 1.5            # clay loam is added when no stratum is made of it
    assert soil.ground_soils(("topsoil", "clay-loam-subsoil", "stone"))[1] == (1, 1.5)
    named = [dict(zip(soil.GROUND_SOIL, row, strict=True)) for row in rows]
    assert named[0]["loose_packing"] == pytest.approx(1. / 1.17)
    stone = named[1]                                                # it does not pack, whole or broken
    numbers = {name: stone[name] for name in STATE}
    for packing in (1., stone["loose_packing"]):
        cell = pack(solid=packing, packing=packing, room=1., settle=1., reach=1., pressure_pa=1e9, resting_pa=1e4,
                    water_l=0., cell_l=CELL_L, **numbers)
        assert cell["packing_next"] == pytest.approx(packing) and cell["pushed_on"] == pytest.approx(0., abs=1e-12)


def test_a_wall_reaches_the_wedge_over_its_foot_and_a_wheel_fades_with_depth():
    high = [wall(resting_pa=1e4, friction_rad=math.radians(30), cohesion_pa=0., distance_m=x, rise_m=2.1,
                 cell_m=CELL) for x in (.3, 2.1, 3.6, 4.5)]
    assert high[0]["pressure_pa"] == pytest.approx(3e4)         # Kp = 3 at 30 degrees
    assert high[0]["reach"] == high[1]["reach"] == 1. and 0. < high[2]["reach"] < 1. and high[3]["reach"] == 0.
    under = [wheel(resting_pa=0., contact_pa=1., contact_radius_m=.12, depth_m=z)["pressure_pa"] for z in (0., .12, .6)]
    assert under[0] == 1. and under[1] == pytest.approx(1. - 2. ** -1.5) and under[2] < .06
