"""First-interface optical transport, optional shutter hardware, and angular coverage."""
from types import SimpleNamespace
import numpy as np
import pytest
from drone_dock_coverage import bin_returns


def test_seam_poles_and_repeated_observations():
    grid=np.full((12,24),np.inf)
    center=np.array([[0.,0.,-1.],[-0.,0.,-2.],[0.,2.,0.],[0.,-3.,0.],[np.nan,0.,0.]])
    assert bin_returns(center,grid)==4
    assert np.isfinite(grid).sum()==3
    assert grid[6,0]==1.
    assert grid[0,12]==3. and grid[-1,12]==2.


def test_single_site_guide_head_shutter_and_standard_cover():
    pytest.importorskip("camera_designer.volume_march")
    from scatter_ball import aimable
    from drone_guide_lamp import lamp_exposure
    from light_table_scene import compose,Placement
    default=aimable(zoom=0.)
    assert sum(n.get("part_role")=="beam-barrel" for n in default.document["nodes"])==3
    part=aimable(zoom=0.,guide_ir=True)
    doc=compose([Placement("left",part,(0.,0.,0.))])
    roles=[p.get("part_role") for p in doc["nodes"]]
    for role in ("guide-ir-die","beam-barrel","range-source","collimator-envelope"):
        assert roles.count(role)==1
    assert "rgb-package-envelope" not in roles
    off,_,_=lamp_exposure(doc,"left")
    full,_,_=lamp_exposure(doc,"left",enabled=True)
    part,_,_=lamp_exposure(doc,"left",enabled=True,duty=.25)
    shut,_,_=lamp_exposure(doc,"left",enabled=True,shutter=False)
    assert not off.any() and not shut.any()
    assert full.sum()==4*part.sum()>0 and not full[0].any() and not full[-1].any()


def test_guides_use_dielectric_normal_reflection():
    pytest.importorskip("camera_designer.volume_march")
    from drone_guide_ir import reflected,pc_index
    d=np.array([1.,0.,0.])
    for axis in (d,-d):
        returned,weight=reflected(d,axis,850.)
        np.testing.assert_array_equal(returned,-d)
        n=pc_index(850.)
        assert weight==pytest.approx(((n-1)/(n+1))**2)


def test_stationary_arm_and_opposing_ring():
    from drone_camera_drum import poses,Y,I,ZERO
    t=SimpleNamespace(counts=["base-foot","base-arms","drum","balance","base-hull"])
    view={name:r for name,r,_ in poses(t,{},1.,2.,.25)}
    np.testing.assert_allclose(view["base-arms"],I,atol=1e-14)
    np.testing.assert_array_equal(view["base-foot"],I)
    a,b=(view["base-hull"].T@view[k] for k in ("drum","balance"))
    np.testing.assert_allclose(a@b@b,I,atol=1e-14)

