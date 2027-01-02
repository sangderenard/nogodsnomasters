from pathlib import Path

import numpy as np
import pytest

import light_table_layout as table
from light_table_fold_joint import ARM_M, LINK_M, Collar, frames, linkage, part


def test_half_angle_fold_remains_aligned_under_both_rolls():
    incoming = np.array([0.,0.,1.])
    for bend in (45.,60.,90.,120.):
        for a,b in ((0.,0.),(45.,300.),(725.,-220.)):
            _, outlet, mirror = frames(bend, Collar(a), Collar(b))
            normal = mirror[:,2]
            reflected = incoming-2*(incoming@normal)*normal
            np.testing.assert_allclose(reflected,outlet[:,2],atol=1e-12)


def test_the_equal_links_close_without_changing_length():
    for bend in np.linspace(45.,120.,31):
        inlet,outlet,mirror = frames(bend,Collar(147.),Collar(15.))
        A,B,shuttle,pivot = linkage(inlet,outlet,mirror)
        np.testing.assert_allclose([np.linalg.norm(A-pivot),np.linalg.norm(B-pivot)],ARM_M)
        np.testing.assert_allclose([np.linalg.norm(shuttle-A),np.linalg.norm(shuttle-B)],LINK_M)
        np.testing.assert_allclose(np.cross(shuttle-pivot,mirror[:,2]),0.,atol=1e-12)
        assert .012 < np.linalg.norm(shuttle-pivot) < .110
    doc = part(75.).build_graph()
    assert sum(n.get("part_role")=="rigid-fold-link" for n in doc["nodes"])==2
    assert any(e["identity"]=="mirror.shuttle-guide" and e["constraint"]=="prismatic" for e in doc["edges"])


def test_table_controls_turn_the_optic_and_latch_the_collar():
    path = Path(__file__).resolve().parents[1]/"examples/optical-fold-joint.json"
    scene = table.load(path)
    scene = table.set_joint(scene,"fold","bend",120.)
    scene = table.set_joint(scene,"fold","inlet-roll",37.)
    scene = table.set_joint(scene,"fold","inlet-catch",0.)
    with pytest.raises(ValueError,match="Release the inlet catch"):
        table.nudge(scene,"fold","inlet-roll",1)
    doc = table.document(scene)
    incoming, = (n["emitter"]["direction"] for n in doc["nodes"] if n["placement"]=="green" and "emitter" in n)
    normal, = (n["optic"]["normal"] for n in doc["nodes"] if n["placement"]=="fold" and "optic" in n)
    outlet, = (p["direction"] for n in doc["nodes"] if n["placement"]=="fold"
              for p in n.get("ports",[]) if p["port_role"]=="outlet-beam")
    normal = np.asarray(normal)
    np.testing.assert_allclose(np.asarray(incoming)-2*(incoming@normal)*normal,outlet,atol=1e-12)
