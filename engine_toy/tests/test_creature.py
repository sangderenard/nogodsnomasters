"""The creature: look, skeleton, kinetics, cloth and its file, each against something outside itself."""
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import part_motion  # noqa: E402
from creature import Creature, Figure, LookConflict, LookLibrary, TickEnvelope, body, fabric, gltf_io, law, poses  # noqa: E402
from creature.dynamics import Dynamics  # noqa: E402
from creature.skeleton import Skeleton, axis_rotation, quaternion  # noqa: E402

needs_turing = pytest.mark.skipif(law.turing() is None, reason="turing is not alongside")
STILL = [name for name in poses.POSES if "alking" not in name]


# ---------------------------------------------------------------------------------------- the look
def test_every_option_can_be_drawn_and_no_look_breaks_a_rule():
    library = LookLibrary()
    for category in library.categories:
        for option in library.options(category):
            look = library.draw(1, locks={category: option})
            assert look[category] == option and not library.problems(look)


def test_locks_that_cannot_hold_together_are_refused():
    with pytest.raises(LookConflict):
        LookLibrary().draw(1, locks={"garment": "Turtleneck sweater", "neckline": "Sweetheart"})


def test_reroll_keeps_what_is_locked():
    c = Creature(seed=2, tensors="numpy")
    kept = c.look["hairstyle"]
    before = dict(c.look)
    assert c.reroll(9, keep=("hairstyle",))["hairstyle"] == kept and c.look != before


def test_the_body_can_draw_every_option():
    library = LookLibrary()
    for category, table in (("hairstyle", body.HAIR), ("garment", body.GARMENT), ("palette", body.PALETTE), ("makeup", body.MAKEUP), ("fabric", body.FABRIC), ("fabric", fabric.PROFILES), ("pose", poses.POSES)):
        assert set(library.options(category)) == set(table), category


# ------------------------------------------------------------------------------ skeleton and kinetics
def test_machine_sim_reads_every_pin_as_a_joint():
    s = Skeleton()
    assert len(part_motion.articulation(s.graph("c"))["joints"]) == len(s.pins)


def test_free_fall_keeps_its_energy():
    d = Dynamics(Skeleton(), tensors="numpy")
    d.place(poses.solve(d.skeleton, "Arms crossed").angles, (0, 5, 0))
    d.powered = False
    d.velocity[3:6] = 1., 2., .5
    d.step(1/1000, 1)
    start = d.energy()
    d.step(.1, 100)
    assert abs(d.energy()-start) < 2e-3*abs(start)


@needs_turing
def test_the_compiled_tick_is_the_reference_tick():
    s = Skeleton()
    placed = poses.solve(s, "Standing, arms relaxed")
    runs = [Dynamics(s, placed.surfaces, tensors=t) for t in ("compiled", "numpy")]
    for d in runs:
        d.place(placed.angles, placed.root, placed.turn)
        d.request(poses.solve(s, "Arms crossed").angles)
        d.step(.25, 60)
    a, b = runs
    assert np.abs(a.angles-placed.angles).max() > .2
    assert np.abs(a.angles-b.angles).max() < 1e-8 and np.abs(a.root-b.root).max() < 1e-8


@needs_turing
@pytest.mark.parametrize("name", STILL)
def test_the_drives_hold_every_still_pose(name):
    s = Skeleton()
    placed = poses.solve(s, name)
    d = Dynamics(s, placed.surfaces)
    d.place(placed.angles, placed.root, placed.turn)
    d.step(2., 480)
    assert abs(d.root[1]-placed.root[1]) < .01 and np.abs(d.angles-placed.angles)[d.pins].max() < .02
    assert d.support_n == pytest.approx(s.mass_kg*9.81, rel=.03)
    assert all(miss < .03 for miss in placed.missed.values())


@needs_turing
def test_unpowered_it_falls():
    c = Creature(seed=1, locks={"pose": "Standing, arms relaxed"})
    c.dynamics.powered = False
    start = c.root[1]
    for k in range(60):
        c.tick(TickEnvelope(k, 1/60, 1/240, 4))
    assert c.root[1] < start-.3


@needs_turing
def test_effort_about_its_own_centre_keeps_the_head_level_through_a_shove():
    """The weight's lever on the body's centre is answered, the weight acting elsewhere than it is; the head stays level."""
    from creature.dynamics import turned
    s = Skeleton()
    placed = poses.solve(s, "Standing, arms relaxed")
    tilt, shift = {}, {}
    for balance in ("ankles", "whole"):
        d = Dynamics(s, placed.surfaces)
        d.place(placed.angles, placed.root, placed.turn)
        d.balance = balance
        d.step(.3, 72)
        assert np.linalg.norm((d.illusory()-d.center_of_mass())[[0, 2]]) < .015       # at rest the two agree
        level = s.forward(d.angles, d.root, d.turn)[0][d.head]
        d.velocity[:3] += (0, 0, -.3)
        tilt[balance] = shift[balance] = 0.
        for _ in range(30):
            d.step(.05, 12)
            now = s.forward(d.angles, d.root, d.turn)[0][d.head]
            tilt[balance] = max(tilt[balance], np.linalg.norm(turned(now @ level.T)))
            shift[balance] = max(shift[balance], np.linalg.norm((d.illusory()-d.center_of_mass())[[0, 2]]))
        assert abs(d.root[1]-placed.root[1]) < .03                                    # still standing
    assert tilt["whole"] < .6*tilt["ankles"] and shift["whole"] > .02


def test_the_solved_effort_is_what_the_drives_really_make():
    """At rest in a lean, each pin's debt from the lever solve is the torque its drive settled at.

    Front to back, toes aside: two planted feet can also squeeze sideways against each other, and a foot can share
    its load between ball and toes as it likes. Balance decides neither.
    """
    from creature import righting
    s = Skeleton()
    p = poses.solve(s, "Leaning forward slightly")
    d = Dynamics(s, p.surfaces)
    d.place(p.angles, p.root, p.turn)
    d.step(4., 960)
    rotations, positions = s.forward(d.angles, d.root, d.turn)
    solve = righting.Righting(d)
    owed = solve.effort(rotations, positions, d._weight(rotations, positions), np.zeros(3))*solve.stiffness
    assert np.abs(d.velocity).max() < .01 and np.abs(d.torque).max() > 25
    lean = [s.pins[k].stage.letter == "x" and "Toes" not in s.bones[b].name for k, b in zip(d.pins, d.pin_bone)]
    assert np.abs(owed-d.torque)[lean].max() < 1.


@needs_turing
def test_the_lever_solve_is_the_same_on_abstract_tensor():
    from creature import righting
    r = np.random.default_rng(0)
    at, inside = r.normal(size=(8, 2))*.1, np.array([1., 1, 1, 0, 1, 1, 0, 1])
    here = righting.share(law.tensors("numpy"), at, np.array([.01, -.02]), 600., inside)
    xp = law.tensors("abstract")
    there = xp.host(righting.share(xp, xp.array(at), xp.array(np.array([.01, -.02])), 600., xp.array(inside)))
    assert np.allclose(here, there, atol=1e-9) and np.isclose(here.sum(), 600) and not here[inside == 0].any()


def test_the_trained_reflex_steadies_a_pose_it_never_practised():
    from creature import reflex
    s = Skeleton()
    p = poses.solve(s, "Arms crossed")
    assert "Arms crossed" in reflex.HELD_OUT

    def swing(balance):
        d = Dynamics(s, p.surfaces)
        d.place(p.angles, p.root, p.turn)
        d.balance, d.nerve = balance, reflex.NERVE
        if balance == "reflex":
            d.reflex = reflex.Reflex(d, tensors="numpy")
        before, most = s.forward(d.angles, d.root, d.turn)[0][d.head], 0.
        d.velocity[2] += .25
        for _ in range(240):
            d.step(1/120, 2)
            now = s.forward(d.angles, d.root, d.turn)[0][d.head]
            most = max(most, np.degrees(np.arccos(np.clip((np.trace(now@before.T)-1)/2, -1, 1))))
        assert d.root[1] > p.root[1]-.05
        return most
    assert swing("reflex") < swing("intent")


def test_oscillators_know_where_a_sway_will_be():
    from creature import reflex
    t = np.arange(600)/120
    for hz in (.7, 1.5, 3., 6.):
        ear = reflex.Oscillators(1, 120, reflex.NERVE)
        heard = np.array([ear.feel(np.array([v]))[:, 0] for v in np.sin(2*np.pi*hz*t)])[200:]
        then = np.sin(2*np.pi*hz*(t+reflex.NERVE/120))[200:]
        assert max(abs(np.corrcoef(h, then)[0, 1]) for h in heard.T) > .98


def test_two_ears_tell_a_turn_from_a_nod():
    from types import SimpleNamespace
    from creature import reflex
    from creature.dynamics import axis_rotation
    s = Skeleton()
    head = s.index["Head"]

    def apart(axis):
        ears = reflex.Ears(SimpleNamespace(skeleton=s, head=head), 120)
        for i in range(6):
            rotations = np.repeat(np.eye(3)[None], len(s.bones), 0)
            rotations[head] = axis_rotation(axis, 10*(i/120)**2)       # 20 rad/s2
            _, differ = ears.feel(rotations, s.heads)
        return np.linalg.norm(differ), 20*ears.apart/9.81
    for axis in ((0, 1, 0), (0, 0, 1)):
        felt, due = apart(axis)
        assert np.isclose(felt, due, rtol=.02)
    assert apart((1, 0, 0))[0] < 1e-9


def test_a_case_of_the_reflex_is_its_general_network_until_it_learns():
    from creature import reflex
    general, case = reflex.fresh(44, reflex.FEATURES), reflex.fresh_case(44, reflex.FEATURES)
    x = np.random.default_rng(0).normal(size=(2, 44, reflex.FEATURES))
    same = reflex.reference(reflex.corrected(general, case), x)
    assert np.array_equal(same, reflex.reference(general, x))
    case["O_u"] = case["O_u"]+.1
    assert not np.allclose(reflex.reference(reflex.corrected(general, case), x), same)
    assert sum(v.size for v in case.values()) < .25*sum(v.size for v in general.values())


@needs_turing
def test_a_shake_is_found_and_opposed_ahead_of_time():
    """A tone's RMS, and its velocity `lead` samples on, from the window alone, the same on AbstractTensor."""
    from creature import resonance
    hz, tone, lead, size = 120., 9.3, 6, .002
    when = np.arange(resonance.WINDOW+1)/hz
    x = size*np.sin(2*np.pi*tone*when[:, None]+np.array([[0., 1., 2., 4.]]))
    answers = []
    for name in ("numpy", "abstract"):
        xp = law.tensors(name)
        k = {**{a: xp.array(b) for a, b in resonance.basis().items()}, "bin": 2*np.pi/resonance.WINDOW}
        answers.append([xp.host(v) for v in resonance.cancel(xp, k, xp.array(x[1:]), xp.array(x[:-1]), lead)])
    rms, speed = answers[0][:2]
    turn = 2*np.pi*tone/hz
    true = size*turn*np.cos(2*np.pi*tone*(when[-1]+lead/hz)+np.array([0., 1., 2., 4.]))
    assert np.abs(rms/(size/np.sqrt(2))-1).max() < .1 and np.abs(speed-true).max() < .12*size*turn
    assert all(np.allclose(a, b, atol=1e-12) for a, b in zip(*answers))


# -------------------------------------------------------------------------------------------- cloth
def test_what_is_cloth_says_so_and_nothing_else_does():
    rig, _ = Creature(seed=3, locks={"garment": "Casual sundress"}, tensors="numpy").character()
    named = {rig.materials[p.material]["name"]: p.fabric for m in rig.meshes for p in m.primitives}
    assert named["Top"] in fabric.PROFILES
    assert not any(named.get(k) for k in ("Skin", "Face", "Hair", "BaseLayer", "Shoes"))


def test_a_grid_gets_its_own_four_neighbours_back():
    rows, columns = np.meshgrid(np.arange(6), np.arange(7), indexing="ij")
    points = np.stack([columns*.02, rows*-.03, 0.*rows], -1).reshape(-1, 3)
    faces = body.grid(6, 6)
    table, used = fabric.neighbours(points, faces)
    middle = 2*7+3
    assert used[middle].all() and set(table[middle]) == {middle-1, middle+1, middle-7, middle+7}


@needs_turing
def test_cloth_settles_on_the_body_and_keeps_its_length():
    c = Creature(seed=4, locks={"garment": "Casual sundress", "pose": "Sitting sideways in a chair"})
    rig, stands = c.character()
    pose = c._clip("Pose", [0.], [c.angles], [c.root], [c.turn], rig, stands)
    turns, places = gltf_io.pose_matrices(rig, pose.rotations[0], pose.root[0])
    wardrobe = fabric.Wardrobe(rig)
    (settled, *_), cloth = wardrobe.settle(turns, places), wardrobe.cloths[0]
    carried, _ = gltf_io.skinned(rig, wardrobe.garments[0][1], turns, places)
    at = settled[cloth.first]
    lengths = np.linalg.norm(at[cloth.table]-at[:, None], axis=2)[cloth.used]
    loose = (cloth.used & (cloth.hold[:, None] < .5))[cloth.used]          # between held nodes the skeleton does the stretching
    strain = (lengths/np.maximum(cloth.length[cloth.used], 1e-9)-1)[loose]
    assert np.percentile(strain, 95) < 2.5*cloth.profile.stretch
    points, normals = (np.concatenate(x) for x in zip(*(gltf_io.skinned(rig, p, turns, places) for p in wardrobe.body)))
    near = fabric.nearest(at, points)
    away = at-points[near]
    inside = (np.einsum("ij,ij->i", away, normals[near]) < -.004) & (np.linalg.norm(away, axis=1) < .05) & (cloth.hold < .5)
    assert inside.mean() < .02
    held = cloth.hold[cloth.node] > .999
    assert np.abs(settled-carried)[held].max() < 1e-9
    assert settled[:, 1].mean() < carried[:, 1].mean()-.005                # it came down


# --------------------------------------------------------------------------------------------- hair
def test_every_hairstyle_type_and_product_makes_a_groom():
    from creature.hair import TABLE, Groom, Profile
    for style in body.HAIR:
        g = Groom(Creature(seed=4, locks={"hairstyle": style}, tensors="numpy"), 2048)
        lengths = np.linalg.norm(np.diff(g.path, axis=1), axis=2).sum(1)
        assert np.isfinite(g.path).all() and lengths.min() > .02 and lengths.max() < 1.5, style
        assert np.isfinite(g.strands()).all()
    held = {p: Profile.of("Fine straight", p) for p in TABLE["products"]}
    assert held["Hairspray"].holds_m > 2*held["None"].holds_m and held["Gel"].damping > held["None"].damping
    assert Profile.of("Coarse straight").holds_m > held["None"].holds_m > held["Oil"].holds_m
    with pytest.raises(KeyError):
        Profile.of("Plastic")


@needs_turing
def test_hair_falls_to_rest_at_its_own_length_outside_the_body(tmp_path):
    from creature.hair import CELL, GRID, Groom
    looks = {"hairstyle": "60s-inspired flipped ends", "pose": "Standing, arms relaxed", "garment": "Knit sweater"}
    moved = {}
    for product in ("None", "Hairspray"):
        g = Groom(Creature(seed=4, locks=looks, figure=Figure(hair_product=product)), 2048).settle(threads=1, drape=0)
        lengths = np.linalg.norm(np.diff(g.positions, axis=1), axis=2)
        assert np.abs(lengths-g.length[:, 1:]).max() < 1e-6
        assert np.percentile(g.drift[g.free > 0], 95) < .02
        cell = np.clip(((g.positions-g.low)/CELL).round().astype(int), 0, np.array(GRID)-1)
        deep = g.field.reshape(GRID)[tuple(np.moveaxis(cell, -1, 0))] < -.004
        assert (deep & (g.free > 0)).mean() < .01
        moved[product] = np.linalg.norm(g.positions-g._carried()[0], axis=2)[:, -1].mean()
    assert moved["Hairspray"] < .85*moved["None"]                          # held where it was combed, or let hang
    text = g.save(tmp_path/"h.usda").read_text()
    assert text.startswith("#usda 1.0") and "BasisCurves" in text


# --------------------------------------------------------------------------------------- the file
def _same_pose(a, b, tolerance=1e-4):
    assert np.abs(a.angles-b.angles).max() < tolerance and np.abs(a.root-b.root).max() < tolerance


def test_a_file_comes_back_as_the_same_creature(tmp_path):
    c = Creature(seed=5, tensors="numpy", figure=Figure(height_m=1.58))
    c.save(tmp_path/"c.vrm", drape=0)
    b = Creature.load(tmp_path/"c.vrm", tensors="numpy")
    _same_pose(b, c)
    assert b.look == c.look and b.figure.height_m == pytest.approx(1.58, abs=1e-3)
    assert {x[0] for x in b.clips} == {"Idle", "Walk", "Wave"}
    assert [f[:3] for f in b.fabrics()] == [f[:3] for f in c.fabrics()]


def test_the_file_is_sound_gltf(tmp_path):
    Creature(seed=6, tensors="numpy").save(tmp_path/"c.glb", drape=0)
    raw = (tmp_path/"c.glb").read_bytes()
    assert raw[:4] == b"glTF" and int.from_bytes(raw[8:12], "little") == len(raw)
    doc = json.loads(raw[20:20+int.from_bytes(raw[12:16], "little")])
    for a in doc["accessors"]:
        size = {5121: 1, 5123: 2, 5125: 4, 5126: 4}[a["componentType"]]*{"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}[a["type"]]
        view = doc["bufferViews"][a["bufferView"]]
        assert a.get("byteOffset", 0)+size*a["count"] <= view["byteLength"] and view.get("byteOffset", 0) % 4 == 0
    human = doc["extensions"]["VRMC_vrm"]["humanoid"]["humanBones"]
    assert {"hips", "spine", "head", "leftUpperArm", "rightFoot"} <= set(human)
    for mesh in doc["meshes"]:
        for p in mesh["primitives"]:
            assert doc["accessors"][p["attributes"]["POSITION"]]["count"] == doc["accessors"][p["attributes"]["JOINTS_0"]]["count"]


@needs_turing
def test_the_drape_is_a_shape_key_of_the_pose_alone():
    rig = Creature(seed=4, locks={"garment": "Casual sundress"}).export(drape=.05)
    top = next(m for m in rig.meshes if m.name == "Top")
    k = top.target_names.index("Drape")
    assert top.target_weights[k] == 0 and {c.name: c.shapes["Top"][k] for c in rig.clips} == {"Pose": 1., "Idle": 0., "Walk": 0., "Wave": 0.}


MIXAMO = {"Hips": "Hips", "Spine": "Spine", "Chest": "Spine1", "UpperChest": "Spine2", "Neck": "Neck", "Head": "Head", "Shoulder": "Shoulder", "UpperArm": "Arm", "LowerArm": "ForeArm", "Hand": "Hand",
          "UpperLeg": "UpLeg", "LowerLeg": "Leg", "Foot": "Foot", "Toes": "ToeBase"}


def test_a_foreign_rig_in_an_a_pose_moves_on_our_drives(tmp_path):
    """Mixamo's names, no VRM record, no fingers, arms 45 degrees down, facing backwards."""
    from creature.creature import _bake
    c = Creature(seed=7, tensors="numpy")
    rig, _ = c.character()
    names = [n for n, _, _ in rig.bones]
    turns = [np.eye(3)]*len(names)
    turns[names.index("UpperArm.L")], turns[names.index("UpperArm.R")] = axis_rotation((0, 0, 1), -.785), axis_rotation((0, 0, 1), .785)
    turns[0] = axis_rotation((0, 1, 0), np.pi)
    _bake(rig, turns)
    above = [p for _, p, _ in rig.bones]
    keep = [i for i, n in enumerate(names) if n.partition(".")[0] in MIXAMO]
    new = {i: k for k, i in enumerate(keep)}

    def onto(i):
        while i not in new:
            i = above[i]
        return new[i]
    side = {"L": "Left", "R": "Right", "": ""}
    rig.bones = [("mixamorig:"+side[n.partition(".")[2]]+MIXAMO[n.partition(".")[0]], onto(p) if p >= 0 else -1, at) for n, p, at in (rig.bones[i] for i in keep)]
    for m in rig.meshes:
        for p in m.primitives:
            p.joints = np.vectorize(onto)(p.joints)
    rig.vrm = {"none": "none"}
    data = gltf_io.write(rig)
    b = Creature.load(data, tensors="numpy")
    s = b.skeleton
    assert len(b.stands_for) == len(keep)
    assert s.heads[s.index["LowerArm.L"]][1] == pytest.approx(s.heads[s.index["UpperArm.L"]][1], abs=1e-3)      # straightened
    assert s.heads[s.index["UpperArm.L"]][0] > .1 and s.heads[s.index["Toes.L"]][2] > .05                        # facing us
    b.pose("Standing, hands on hips")
    assert max(b.missed.values()) < .03
    b.save(tmp_path/"b.glb", drape=0)
    again = Creature.load(tmp_path/"b.glb", tensors="numpy")
    _same_pose_of_segments(again, b)


def _same_pose_of_segments(a, b):
    for name in ("Hand.L", "Hand.R", "Foot.L", "Head"):
        ends = [c.skeleton.forward(c.angles, c.root, c.turn)[1][c.skeleton.index[name]] for c in (a, b)]
        assert np.linalg.norm(ends[0]-ends[1]) < .005, name


BLENDER = os.environ.get("CREATURE_BLENDER_PYTHON", sys.executable)      # a python with the bpy module
HAS_BLENDER = subprocess.run([BLENDER, "-c", "import bpy"], capture_output=True).returncode == 0
SCRIPT = """
import bpy, json, sys
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=sys.argv[1])
arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
arm.data.pose_position = 'POSE'
act = next(a for a in bpy.data.actions if a.name.startswith('Pose'))
arm.animation_data_create()
for t in arm.animation_data.nla_tracks: t.mute = True
arm.animation_data.action = act
if act.slots: arm.animation_data.action_slot = act.slots[0]
bpy.context.scene.frame_set(1)
out = {b.name: list(arm.matrix_world @ b.head) for b in arm.pose.bones}
meshes = {o.name: [k.name for k in o.data.shape_keys.key_blocks] if o.data.shape_keys else [] for o in bpy.data.objects if o.type == 'MESH'}
for t in arm.animation_data.nla_tracks: t.mute = False
arm.animation_data.action = None
bpy.ops.export_scene.gltf(filepath=sys.argv[2], export_format='GLB')
print('RESULT' + json.dumps([out, meshes]))
"""


@pytest.mark.skipif(not HAS_BLENDER, reason="no bpy; set CREATURE_BLENDER_PYTHON to test against Blender")
def test_blender_shows_the_same_pose_and_its_own_export_comes_back(tmp_path):
    c = Creature(seed=4, locks={"garment": "Casual sundress", "pose": "Standing, hands on hips"}, tensors="numpy")
    c.save(tmp_path/"c.glb", drape=.05 if law.turing() else 0)
    done = subprocess.run([BLENDER, "-c", SCRIPT, str(tmp_path/"c.glb"), str(tmp_path/"b.glb")], capture_output=True, text=True)
    heads, meshes = json.loads(next(x for x in done.stdout.splitlines() if x.startswith("RESULT"))[6:])
    s = c.skeleton
    _, ours = s.forward(c.angles, c.root, c.turn)
    for name, (x, y, z) in heads.items():                 # Blender's Z is up
        assert np.linalg.norm(np.array([x, z, -y])-ours[s.index[name]]) < 1e-3, name
    assert "Smile" in meshes["Face"]
    back = Creature.load(tmp_path/"b.glb", tensors="numpy")
    _same_pose_of_segments(back, c)
    assert {f[2] for f in back.fabrics()} or not back.look
    back.pose("Arms crossed").save(tmp_path/"again.glb", drape=0)
    assert Creature.load(tmp_path/"again.glb", tensors="numpy").posed == "Arms crossed"
