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
    assert mp.profile("darkroom-felt")["contact"] is None
