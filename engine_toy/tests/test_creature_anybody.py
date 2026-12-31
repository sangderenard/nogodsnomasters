"""Creatures nobody described: random armatures in capsules, weighed and stood up from their file alone."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from creature import anybody, gltf_io                              # noqa: E402


def capsule(a, b, r, bone, sides=20, caps=6):
    a, b = np.array(a, float), np.array(b, float)
    u = (b-a)/np.linalg.norm(b-a)
    x = np.cross(u, [0, 0, 1.] if abs(u[2]) < .9 else [1., 0, 0])
    x /= np.linalg.norm(x)
    turn = np.arange(sides)*2*np.pi/sides
    ring = np.outer(np.cos(turn), x)+np.outer(np.sin(turn), np.cross(u, x))
    rows = np.linspace(-np.pi/2, np.pi/2, 2*caps+2)[1:-1]
    at = np.concatenate([(a-u*r)[None], *((a if k < caps else b)+u*r*np.sin(p)+ring*r*np.cos(p) for k, p in enumerate(rows)), (b+u*r)[None]])
    faces, last = [], 1+(len(rows)-1)*sides
    for j in range(sides):
        n = (j+1) % sides
        faces += [(0, 1+n, 1+j), (last+j, last+n, last+sides)]
        for q in range(1, last, sides):
            faces += [(q+j, q+n, q+sides+n), (q+j, q+sides+n, q+sides+j)]
    faces = np.array(faces)
    way = np.cross(at[faces[:, 1]]-at[faces[:, 0]], at[faces[:, 2]]-at[faces[:, 0]])
    if (way*(at[faces].mean(1)-(a+b)/2)).sum() < 0:
        faces = faces[:, ::-1]
    joints, weights = np.zeros((len(at), 4), int), np.tile([1., 0, 0, 0], (len(at), 1))
    joints[:, 0] = bone
    return gltf_io.Primitive(at, gltf_io.smooth_normals(at, faces), faces, joints, weights, 0)


def file_of(parts):
    """A .glb of (name, parent, head, tail, radius) rows."""
    skin = [capsule(h, t, r, i) for i, (_, _, h, t, r) in enumerate(parts)]
    return gltf_io.write(gltf_io.Character([(n, p, np.array(h, float)) for n, p, h, _, _ in parts], [gltf_io.Mesh("Skin", skin)],
                                           [{"name": "Hide", "pbrMetallicRoughness": {}}]))


def hound():
    parts = [("pelvis", -1, (0, .55, -.35), (0, .56, -.12), .095), ("belly", 0, (0, .56, -.12), (0, .57, .08), .10), ("ribs", 1, (0, .57, .08), (0, .58, .32), .125),
             ("nape", 2, (0, .60, .36), (0, .74, .50), .06), ("skull", 3, (0, .76, .52), (0, .74, .68), .065), ("tail", 0, (0, .57, -.40), (0, .50, -.72), .018)]
    for side, x in (("l", 1), ("r", -1)):
        for at, z, up in (("fore", .30, 2), ("hind", -.33, 0)):
            k = len(parts)
            parts += [(f"{at}{side}a", up, (x*.10, .50, z), (x*.11, .30, z-.03), .045), (f"{at}{side}b", k, (x*.11, .28, z-.03), (x*.11, .09, z), .028),
                      (f"{at}{side}c", k+1, (x*.11, .07, z), (x*.11, .025, z+.05), .025)]
    return parts


def stranger(seed):
    """A body of one to three trunk bones on three to eight legs, at random; with a neck and a tail or without."""
    r = np.random.default_rng(seed)
    legs, size, spine = int(r.integers(3, 9)), r.uniform(.4, 2.2), int(r.integers(1, 4))
    high, long = r.uniform(.35, .8)*size, r.uniform(.4, 1.1)*size
    z = np.linspace(-long/2, long/2, spine+1)
    parts = [(f"b{k}", k-1, (0, high, z[k]), (0, high+r.uniform(-.03, .05)*size, z[k+1]), r.uniform(.07, .14)*size) for k in range(spine)]
    for k in range(legs):
        side, at = 1 if k % 2 == 0 else -1, (-.45+.9*(k//2)/max((legs-1)//2, 1))*long
        up, hip, foot, step = int(np.clip(np.searchsorted(z, at)-1, 0, spine-1)), side*.09*size, side*r.uniform(.1, .35)*size, at+r.uniform(-.1, .1)*size
        if legs % 2 and k == legs-1:
            hip, foot, at, step, up = 0, 0, .45*long, .45*long, spine-1
        thick, q = r.uniform(.02, .045)*size, len(parts)
        knee = np.array([(hip+foot)/2+side*.03*size, high*.52, (at+step)/2+r.uniform(-.05, .05)*size])
        parts += [(f"l{k}u", up, (hip, high*.93, at), knee, thick), (f"l{k}d", q, knee, (foot, thick*.8, step), thick*.8)]
    if r.uniform() < .8:
        a = np.array([0, high*1.02, z[-1]])
        b, q = a+np.array([0, r.uniform(.05, .4), r.uniform(.1, .35)])*size, len(parts)
        parts += [("n", spine-1, a, b, .04*size), ("top", q, b, b+np.array([0, .02, .12])*size, r.uniform(.05, .10)*size)]
    if r.uniform() < .6:
        a = np.array([0, high, z[0]])
        parts.append(("w", 0, a, a+np.array([0, -.1, -r.uniform(.2, .6)])*size, .02*size))
    return parts, legs


def darts(parts, count=300000):
    """(volume, centre) of the union of capsules, straight from their definition."""
    heads, tails, radii = (np.array([p[k] for p in parts], float) for k in (2, 3, 4))
    low, high = np.minimum(heads, tails).min(0)-radii.max(), np.maximum(heads, tails).max(0)+radii.max()
    at, inside = np.random.default_rng(0).uniform(low, high, (count, 3)), np.zeros(count, bool)
    for h, t, r in zip(heads, tails, radii):
        d = t-h
        k = np.clip((at-h)@d/(d@d), 0, 1)
        inside |= ((at-h-k[:, None]*d)**2).sum(1) < r*r
    return inside.mean()*np.prod(high-low), at[inside].mean(0)


@pytest.mark.parametrize("seed", range(8))
def test_a_strangers_mass_and_feet_are_found(seed):
    parts, legs = stranger(seed)
    body = anybody.load(file_of(parts), made=anybody.Composition(field=lambda depth, surrounded, off, place: 1000.))
    volume, centre = darts(parts)
    s = body.skeleton
    assert np.isclose(s.masses.sum(), 1000*volume, rtol=.06)
    assert np.linalg.norm(body.center_of_mass()-centre) < .012*s.height
    assert len(s.parts.feet) == legs and all(name.startswith("l") for name in body.stance()["feet"])
    assert body.stance()["margin"] > 0


def test_a_hound_is_read_and_stands_a_shove():
    body = anybody.load(file_of(hound()))
    s, named = body.skeleton, lambda row: {body.skeleton.bones[i].name for i in row}
    assert named(s.parts.trunk) == {"pelvis", "belly", "ribs"} | (named(s.parts.trunk) & {"nape"}) and s.bones[s.parts.head].name == "skull"
    d = body.dynamics()
    high = d.root[1]
    for i in range(240):
        if i == 60:
            assert np.abs(d.velocity).max() < .02
            d.velocity[:3] += [.2, 0, .15]
        d.step(1/120, 2)
    assert abs(d.root[1]-high) < .02 and np.abs(d.velocity).max() < .1
    assert np.isclose(d.support_n, 9.81*s.masses.sum(), rtol=.05)


def test_what_a_body_is_made_of_can_be_set():
    body = anybody.load(file_of(hound()))
    plain, shares = body.skeleton.masses.sum(), body.composition()
    assert np.isclose(sum(shares.values()), 1) and min(shares.values()) > 0
    assert body.remake(bone_thickness=.45).skeleton.masses.sum() > plain
    assert body.remake(bone_thickness=.3, fat=.45).skeleton.masses.sum() < plain
    # heavy only where it is well surrounded: the legs go light, and the weight rises into the trunk
    body.remake(field=lambda depth, surrounded, off, place: 200+2000*surrounded)
    legs = [i for i, b in enumerate(body.skeleton.bones) if b.name.startswith(("fore", "hind"))]
    heavy = body.skeleton.masses[legs].sum()/body.skeleton.masses.sum()
    body.remake(field=lambda depth, surrounded, off, place: 1000.)
    assert heavy < .8*body.skeleton.masses[legs].sum()/body.skeleton.masses.sum()


def test_a_person_read_as_a_stranger_is_still_a_person():
    from creature.creature import Creature
    body = anybody.load(gltf_io.write(Creature(seed=3).export(moves=False)))
    s = body.skeleton
    assert body.stance()["feet"] == ["Foot.L", "Foot.R"] and s.bones[s.parts.head].name == "Head"
    assert [s.bones[i].name for i in s.parts.trunk] == ["Hips", "Spine", "Chest", "UpperChest"]
    assert 45 < s.masses.sum() < 75 and .53 < (body.center_of_mass()[1]-s.floor)/s.height < .60


def test_a_machine_is_as_heavy_as_it_is_built_and_stands():
    from pathlib import Path
    from creature import machines
    for name, tonnes, high in (("heron", 30., 7.4), ("bastion", 80., 11.9)):
        body = anybody.load(Path(machines.__file__).with_name("stock")/"machines"/f"{name}.glb")
        rows, s = machines.parts(machines.MACHINES[name]), body.skeleton
        assert abs(s.masses.sum()/1e3-tonnes) < 1e-6 and abs(s.height-high) < .1
        for i, bone in enumerate(s.bones):                      # every part its own weight, and a moment a solid of its size could have
            assert abs(s.masses[i]-rows[bone.name][2]) < 1e-6*s.masses[i]
            reach = np.ptp(np.concatenate([shape[0] for shape, _ in rows[bone.name][4]]), axis=0).max()
            moments = np.linalg.eigvalsh(s.segment_inertia(i))
            assert moments.min() > 0 and moments.max() < s.masses[i]*reach**2/2
        assert body.stance()["margin"] > .5 and sorted(body.stance()["feet"]) == ["Foot.L", "Foot.R"]
