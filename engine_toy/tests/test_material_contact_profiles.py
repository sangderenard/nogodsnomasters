"""The physics-profile database (material_physics.CONTACT_PROFILES): light-table sand first."""
import math

import pytest

import material_physics as mp


def test_every_material_profile_including_contact_checks():
    mp.check()


def test_light_table_sand_is_one_material_with_bed_and_contact():
    p = mp.profile("light-table-sand")
    assert p["substance"] == "silica-sand"
    assert p["granular"]["granular"] == "silica-sand"
    assert p["contact"]["contact"] == "light-table-sand"
    # one dry density for the bed as a body and as a granular record
    assert mp.SUBSTANCES["silica-sand"].density_kg_m3 == mp.AGGREGATES["silica-sand"].dry_density_kg_m3


def test_sand_friction_is_derived_from_the_bed_friction_angle():
    phi = mp.AGGREGATES["silica-sand"].friction_deg
    c = mp.CONTACT_PROFILES["light-table-sand"]
    assert c.static_friction == pytest.approx(math.tan(math.radians(.76 * phi)))
    assert c.kinetic_friction == pytest.approx(math.tan(math.radians(.54 * phi)))
    assert c.kinetic_friction < c.static_friction
    assert mp.contact("light-table-sand")["numbers"] == pytest.approx([
        c.static_friction, c.kinetic_friction, c.restitution, c.rolling_resistance,
    ])


def test_materials_without_a_contact_profile_say_so():
    for name in ("water", "cutaway-section-wall", "garden-leaf"):
        assert mp.profile(name)["contact"] is None
        assert mp.surface(name) is None


def test_every_solid_surface_material_has_its_surfaces_profile():
    """A bridge material carries the profile of the surface it shows: the coat's friction and roughness, the substrate's bounce."""
    for name, (base, coat) in mp.PHYSICS.items():
        top = mp.COATS[coat].substance if coat else base
        if name in mp.GRANULAR_OF or base not in mp.SURFACES or top not in mp.SURFACES:
            continue
        c = mp.CONTACT_PROFILES[mp.CONTACT_OF[name]]
        s = mp.SURFACES[top]
        assert (c.static_friction, c.kinetic_friction) == (s.static_friction, s.kinetic_friction), name
        bounce = s.restitution if s.restitution is not None else mp.SURFACES[base].restitution
        assert c.restitution == bounce, name
        assert mp.surface(name)["surface"] == top


def test_looks_and_emitters_carry_contact_profiles():
    """The materials a lamp shines from, and the looks of the studio's own surfaces, are attached."""
    for name in ("fluorescent-envelope", "tungsten-filament", "technical-opal-emitter", "crt-phosphor", "led-lens-red",
                 "darkroom-felt", "studio-oak", "white-enamel", "clear-quartz"):
        assert mp.profile(name)["contact"] is not None, name


def test_every_surface_has_a_source_and_coats_bounce_with_their_substrate():
    for key, s in mp.SURFACES.items():
        assert s.source, key
    for coat in mp.COATS.values():
        assert mp.SURFACES[coat.substance].restitution is None, coat.substance


def test_rolling_breakaway_is_the_rigid_step_of_the_combined_roughness():
    """Below first yield the step is the composite roughness alone: mu = sqrt(2 R h - h^2) / R."""
    r, n = .01, mp.reference_load_n()
    h = math.hypot(mp.PROBE_SURFACE.roughness_ra_m, mp.SURFACES["soda-lime-glass"].roughness_ra_m)
    assert mp.rolling_breakaway(("probe", None), ("soda-lime-glass", None), r, n) == pytest.approx(math.sqrt(2 * r * h - h * h) / r)
    assert mp.CONTACT_PROFILES["soda-lime-glass"].rolling_resistance == pytest.approx(math.sqrt(2 * r * h - h * h) / r)


def test_rolling_breakaway_adds_the_plastic_dimple_past_first_yield():
    """A load that passes 1.6 Y (Y = H / 3) on lead presses a dimple N / (2 pi R H) into it, and the step grows by it."""
    r, n, hard = .01, 2000.0, mp.SURFACES["lead"].hardness_pa
    rough = math.hypot(mp.PROBE_SURFACE.roughness_ra_m, mp.SURFACES["lead"].roughness_ra_m)
    h = rough + n / (2 * math.pi * r * hard)
    assert mp.rolling_breakaway(("probe", None), ("lead", None), r, n) == pytest.approx(math.sqrt(2 * r * h - h * h) / r)
    light = mp.rolling_breakaway(("probe", None), ("lead", None), r, 1e-6)
    assert light == pytest.approx(math.sqrt(2 * r * rough - rough * rough) / r)


def test_a_natural_grain_surface_has_its_bodys_bulk():
    """The quartz sand grain's own surface (rougher and lower in friction than polished quartz) rolls on the quartz substance's bulk."""
    g = mp.SURFACES["quartz-grain"]
    assert g.body == "quartz" and "quartz-grain" not in mp.SUBSTANCES
    r = .009
    n = mp.substance("quartz").density_kg_m3 * 4 / 3 * math.pi * r ** 3 * mp.STANDARD_GRAVITY
    h = math.hypot(g.roughness_ra_m, g.roughness_ra_m)
    assert mp.rolling_breakaway(("quartz-grain", None), ("quartz-grain", None), r, n) == pytest.approx(math.sqrt(2 * r * h - h * h) / r)
