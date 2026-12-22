"""Regression for the projectile laws and their CPU-law-row ABI."""
import ctypes
import math
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ballistics import (FluidLayer, ProjectileState, advance_projectile,
                        material_profile, resolve_impact, declared_terminal_profile,
                        impact_classification_columns, impact_path_lengths)
from projectile_laws import LAWS, compile_law, scalar


@pytest.mark.parametrize("angle,normal_energy,energy,ductility,partial,expected", [
    (70., 50., 120., .5, .5, (4, False, True, 0.)),
    (20., 50., 100., .5, .5, (2, True, False, 1.)),
    (20., 50., 141., .2, .5, (3, True, False, 1.)),
    (20., 50., 90., .5, .5, (1, False, False, .5)),
    (20., 50., 90., .5, .1, (0, False, False, .1)),
])
def test_terminal_classification_columns(angle,normal_energy,energy,ductility,partial,expected):
    outcome = impact_classification_columns(
        angle,60.,normal_energy,100.,energy,ductility,1.,partial,
        13.,70.,.3,.9,30.,5.,40.,.2,8.,.08,2.)
    assert outcome[:4] == expected
    assert outcome[4:] == ((13.,0.,70.,.3,2.,.9,False) if expected[2]
                           else (35.,5.,40.,.2,8.,.08,True))


def test_impact_path_lengths_preserves_shell_wall():
    assert impact_path_lengths(.5,.5,False,0.) == (.25,0.)
    assert impact_path_lengths(.5,.5,True,.0625) == (.125,.25)


@pytest.mark.parametrize("normal",[(1.,0.,0.),(.6,.8,0.),(.1,.9,math.sqrt(.18))])
@pytest.mark.parametrize("has_shell",[False,True])
def test_compiled_preparation_source_retains_ray_and_terminal_geometry(normal,has_shell):
    from engine_rays import impact_path_from_ray, prepare_impact_geometry_columns
    from ballistics import _unit, impact_incidence, impact_direction_after
    ray_direction=_unit((1.,2.,3.))
    velocity=(20.,10.,5.)
    expected_path=impact_path_lengths(.5,max(.15,abs(float(np.dot(ray_direction,normal)))),has_shell,.0625)
    np.testing.assert_allclose(impact_path_from_ray(.5,ray_direction,normal,has_shell,.0625),expected_path,rtol=1e-14,atol=1e-15)
    expected_cos=min(1.,max(0.,abs(float(np.dot(_unit(velocity),_unit(normal))))))
    expected_angle=math.degrees(math.acos(expected_cos))
    np.testing.assert_allclose(impact_incidence(velocity,normal),(expected_cos,expected_angle),rtol=1e-14,atol=1e-13)
    expected=(*expected_path,expected_cos,expected_angle,*_unit(velocity),*impact_direction_after(velocity,normal,True))
    np.testing.assert_allclose(prepare_impact_geometry_columns(.5,(1.,2.,3.),velocity,normal,has_shell,.0625),expected,rtol=1e-14,atol=1e-15)


def test_explicit_flight_material_profiles_are_native_settings(tmp_path):
    from struct import unpack_from
    from projectile_machine import write_flight_profiles
    from material_physics import PHYSICS
    profiles=write_flight_profiles(tmp_path,PHYSICS)
    assert any(name=="steel-plate" and key=="plate" for name,key,_ in profiles)
    assert declared_terminal_profile("clear-glass") is None
    assert all(name!="clear-glass" for name,_,_ in profiles)
    from material_physics import SUBSTANCES
    key, avatar = declared_terminal_profile("avatar-sim-tissue")
    assert key == "avatar_sim_tissue"
    assert avatar.shell_wall_m is None
    assert avatar.density_kg_m3 == SUBSTANCES["elastomer"].density_kg_m3
    assert avatar.yield_strength_pa == SUBSTANCES["elastomer"].yield_pa
    assert any(name=="avatar-sim-tissue" and name_key==key for name,name_key,_ in profiles)
    settings=(tmp_path/"flight.settings").read_bytes()
    magic,version,capacity,count=unpack_from("<4sIQQ",settings)
    assert (magic,version,capacity,count)==(b"HPFL",1,64,len(profiles))
    cursor=24
    for name,key,profile in profiles:
        for expected in (name,key):
            size,=unpack_from("<Q",settings,cursor);cursor+=8
            assert settings[cursor:cursor+size].decode("utf-8")==expected
            cursor+=size
        values=unpack_from("<6dIId",settings,cursor);cursor+=64
        assert values==(profile.toughness_j_m3,profile.yield_strength_pa,profile.hardness_pa,
            profile.density_kg_m3,profile.ductility,profile.ricochet_angle_deg,
            int(profile.shell_wall_m is not None),0,profile.shell_wall_m or 0.)
    assert cursor==len(settings)


# Original terminal-ballistics outputs, recorded before adopting the
# shared symbolic equations. Includes spalling, ricochet, fluid work,
# a stopped round, deformation and angular evolution of both signs.
SHOTS = [
    (ProjectileState(.0095, .00762, 820, (1., 0., 0.), .028, .07, .4),
     "case", .003, None, 0.,
     ("spalling-puncture", 622.9608919108829, 735.6971785626729, .00991517575,
      .07000146341463415, .8435559821158498, 0., .003, .4), (820., .35)),
    (ProjectileState(.01, .008, 450, (.1, .994987437, 0.), .028, .3, 3),
     "rod", .02, None, 0.,
     ("ricochet", 1012.5, 0., .008, .6490658503988659, .9193039062498524, 0., 0., 3.), (450., 2.4)),
    (ProjectileState(.03, .0127, 1000, (.8, .6, 0.), .045, .2, 20.),
     "head", .001, FluidLayer("oil", 850, 300000, .8), .015,
     ("puncture", 1769.8031684859952, 939.1555366929025, .0148336, .20230252675395202,
      .976404839889886, 1035.3234763423682, .00125, 20.759175584650674),
     (.5905341079375485, 1.6336293856408268)),
    (ProjectileState(.0095, .00762, 120, (1., 0., 0.), .028, .07, -9),
     "crank", .025, None, 0.,
     ("dent", 68.4, 0., .00762, .068125, .15, 0., .000199257186103999, -9.),
     (120., .053185307179586694)),
]


@pytest.mark.parametrize("shot", SHOTS)
def test_scalar_reference(shot):
    projectile, material, thickness, fluid, path, expected, expected_advance = shot
    impact = resolve_impact(projectile, material_profile(material), thickness, (1., 0., 0.),
                            fluid=fluid, fluid_path_m=path)
    assert impact.mode.value == expected[0]
    np.testing.assert_allclose(
        (impact.energy_spent_j, impact.speed_after_m_s, impact.diameter_after_m,
         impact.yaw_after_rad, impact.integrity_after, impact.fluid_energy_spent_j,
         impact.penetration_depth_m, impact.projectile_after.tumble_rad_s),
        expected[1:], rtol=2e-13, atol=2e-13)
    advanced = advance_projectile(projectile, .7, fluid)
    np.testing.assert_allclose((advanced.speed_m_s, advanced.yaw_rad),
                               expected_advance, rtol=2e-13, atol=2e-13)


def _inputs(shot):
    projectile, material, thickness, fluid, path, _, _ = shot
    target = material_profile(material)
    direction = np.asarray(projectile.direction)
    cosine = abs(direction[0] / np.linalg.norm(direction))
    return dict(
        dt=.0002, dt_s=.7, mass_kg=projectile.mass_kg, diameter_m=projectile.diameter_m,
        length_m=projectile.length_m, speed_m_s=projectile.speed_m_s, yaw_rad=projectile.yaw_rad,
        tumble_rad_s=projectile.tumble_rad_s, hardness_pa=projectile.hardness_pa,
        integrity=projectile.integrity, crossed_thickness_m=thickness,
        incidence_cos=float(cosine), incidence_angle_deg=math.degrees(math.acos(cosine)),
        target_toughness_j_m3=target.toughness_j_m3, target_hardness_pa=target.hardness_pa,
        target_ductility=target.ductility, target_ricochet_angle_deg=target.ricochet_angle_deg,
        fluid_density_kg_m3=fluid.density_kg_m3 if fluid else 0.,
        fluid_drag_coefficient=fluid.drag_coefficient if fluid else 0.,
        fluid_pressure_pa=fluid.pressure_pa if fluid else 101325.,
        fluid_path_m=path if fluid else 0.,
        gravity_m_s2=9.80665, air_density_kg_m3=1.225, drag_coefficient=.3,
        position_x_m=0., position_y_m=1.5, position_z_m=0.,
        velocity_x_m_s=projectile.direction[0]*projectile.speed_m_s,
        velocity_y_m_s=projectile.direction[1]*projectile.speed_m_s,
        velocity_z_m_s=projectile.direction[2]*projectile.speed_m_s,
        wind_x_m_s=1., wind_y_m_s=-2., wind_z_m_s=.5,
    )


def compare_native_product(manifest, cases):
    """Call the already compiled product through Nodus's law-row buffer ABI."""
    rows = [line.split(" ") for line in Path(manifest).read_text().splitlines()]
    batch = int(next(row[1] for row in rows if row[0] == "batch"))
    name = next(row[1] for row in rows if row[0] == "law")
    assert len(cases) == batch
    inputs = [row[3] for row in rows if row[0] == "input"]
    outputs = [row[3] for row in rows if row[0] == "output"]
    library = ctypes.CDLL(" ".join(next(row[1:] for row in rows if row[0] == "dll")))
    entry = getattr(library, next(row[1] for row in rows if row[0] == "entry"))
    pointer = ctypes.c_void_p
    entry.argtypes = [ctypes.POINTER(pointer), ctypes.POINTER(ctypes.c_int32)]
    entry.restype = None
    cases = [_inputs(case) for case in cases]
    buffers = [np.asarray([case[field] for case in cases], dtype=np.float64) for field in inputs]
    buffers.extend(np.full(batch, np.nan) for _ in outputs)
    entry((pointer * len(buffers))(*(buffer.ctypes.data for buffer in buffers)), None)
    reference = [scalar(LAWS[name](), **case) for case in cases]
    expected = np.array([[case[field] for case in reference] for field in outputs])
    observed = np.array(buffers[len(inputs):])
    np.testing.assert_allclose(observed, expected, rtol=2e-13, atol=2e-13)
    return float(np.max(np.abs(observed - expected)))


@pytest.mark.parametrize("name", tuple(LAWS))
@pytest.mark.parametrize("batch", (1, 4))
def test_native_batch(tmp_path, name, batch):
    product = compile_law(name, tmp_path, batch)
    compare_native_product(product["manifest"], SHOTS[:batch])


def test_posed_triangle_entry_matches_engine_mesh():
    from engine_mesh import EngineMesh, MATERIALS
    from engine_rays import Ray, RayMesh
    from mesh_primitives import cuboid_mesh

    def box(name, center, half, material):
        vertices, normals = cuboid_mesh(center, half)
        n = len(vertices) // 3
        material_id = next(i for i, row in enumerate(MATERIALS) if row.name == material)
        return EngineMesh(vertices, normals, np.arange(3*n).reshape(n,3),
                          np.full(n, material_id), [name], [(0,n)])

    static = box("house.panel", (1., 0., 0.), (.003, .25, .25), "plate")
    moving = box("actor.fixture", (2., 0., 0.), (.005, .25, .25), "cover")
    original = RayMesh(static, moving)
    triangles = np.concatenate([mesh.tri_vertices() for mesh in (static, moving)])
    normals = np.concatenate([mesh.tri_normals() for mesh in (static, moving)])
    parts = [name for mesh in (static, moving) for name in mesh.part_names for _ in range(mesh.n_triangles)]
    materials = [MATERIALS[int(i)].name for mesh in (static,moving) for i in mesh.material_ids]
    scene = RayMesh.from_triangles(triangles, normals, parts, materials)
    ray = Ray.from_points((0., .03, .07), (1., .03, .07))
    # The direct entry owns its immutable posed snapshot.
    triangles[:] = 0.
    hits = original.hits(ray)
    posed_hits = scene.hits(ray)
    assert len(hits) == len(posed_hits) == 4
    for reference, actual in zip(hits, posed_hits):
        assert (reference.t, reference.part, reference.material, reference.entering) == (
            actual.t, actual.part, actual.material, actual.entering)
        np.testing.assert_array_equal(reference.point, actual.point)
        np.testing.assert_array_equal(reference.normal, actual.normal)
    picked = scene.pick(ray)
    assert picked is not None
    assert (picked.t,picked.part,picked.material,picked.entering) == (
        posed_hits[0].t,posed_hits[0].part,posed_hits[0].material,posed_hits[0].entering)
    traversals = original.traversals(ray)
    posed_traversals = scene.traversals(ray)
    assert [(x.part, x.material, x.thickness_m) for x in traversals] == [
        (x.part, x.material, x.thickness_m) for x in posed_traversals]
    projectile = ProjectileState.from_energy(3000., .00762, direction=ray.direction)
    before = original.penetrate(ray, projectile.energy_j, projectile=projectile)
    after = scene.penetrate(ray, projectile.energy_j, projectile=projectile)
    assert before.impacts == after.impacts
    assert before.log == after.log
    assert before.energy_left_j == after.energy_left_j
