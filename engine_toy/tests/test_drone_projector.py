"""The same hardware, stops and scan clock as the two-fold bench."""
from dataclasses import replace
import numpy as np
import pytest

pytest.importorskip("camera_designer.volume_march")
from drone_five_focus import bench,X,vm
from drone_five_projector import Projector
from drone_range_focus import radius
from drone_rgb_finder import check_field
from drone_scan_head import station,Raster,PIVOT,OFFSET,NORMAL,mirror_basis,bounce,MirrorSurface
from diagram_tuner import checked,field_view
from optical_bench_parts import pose_bench_joint
from scatter_return import _mesh


P = Projector(card_mm=50,focus_mm=5.5,cased=True,exit_mm=4.8)


@pytest.fixture(scope="module")
def stock():
    return bench()


def test_housing_and_reciprocal_paths(stock):
    bank,optics = stock
    doc = P.place(bank)
    assert len([n for n in doc["nodes"] if n["part_role"]=="bay-divider"])==5
    assert len([n for n in doc["nodes"] if n["material"]=="black_felt"])==12
    facets = [n for n in doc["nodes"] if n["part_role"]=="collector-facet"]
    assert len(facets)==5
    vm._check_closed(_mesh(doc,facets[0]))
    reverse = P.ray_check(dict(bank=bank,optics=optics))
    assert len(reverse)==5 and max(np.linalg.norm(a["sensor_offset_um"]) for a in reverse.values())<3


def test_mechanical_focus_moves_glass_not_stop(stock):
    doc = P.place(stock[0])
    nodes = {n["part_role"]:n for n in doc["nodes"]}
    glass = nodes["focus-negative"]
    stop = nodes["exit-stop"]
    fixed = stop["reference_position"]
    start = np.array(glass["reference_position"])
    vm._check_closed(_mesh(doc,glass))
    for at in (.0031,.0102):
        pose_bench_joint(doc,"forward/projector.cell",at)
        np.testing.assert_allclose(glass["reference_position"],start+X*(at-.0055),atol=1.e-14)
        np.testing.assert_array_equal(stop["reference_position"],fixed)
    with pytest.raises(ValueError):
        pose_bench_joint(doc,"forward/projector.cell",.0103)
    with pytest.raises(ValueError):
        replace(P,focus_mm=3.099)


def test_finite_fold_at_rest():
    first = MirrorSurface(r_max=.0033)
    hit = bounce(first,mirror_basis(NORMAL,0.,0.),PIVOT,.0166*X,X)
    q,v,_ = hit
    p,d,_ = bounce(MirrorSurface(r_max=.00365),mirror_basis(-NORMAL,0.,0.),PIVOT+OFFSET,q,v)
    np.testing.assert_allclose(p,PIVOT+OFFSET,atol=1.e-14)
    np.testing.assert_allclose(d,X,atol=1.e-14)
    assert bounce(first,mirror_basis(NORMAL,0.,0.),PIVOT,np.array([.0166,.004,0]),X) is None


def test_scan_clock_and_limits(stock):
    doc = station(P)
    s = Raster(doc)
    assert len(s.mirrors)==1 and s.clock=="camera"
    frame,angles,_ = s.schedule(s.mirrors[0])
    assert frame.t1-frame.t0==pytest.approx(.08)
    assert angles.shape==(1024,2) and np.all(np.ptp(angles,axis=0)>1.)
    s.coordinator.finish_frame()
    assert Raster(station(P,sync=False)).clock=="table"
    with pytest.raises(ValueError):
        P.place(stock[0],scan_deg=(1.,1.45))
    with pytest.raises(ValueError):
        checked(dict(field="projector",range_mm=25,scanner=True))
    view = field_view(checked(dict(field="projector",range_mm=50,scanner=True)))
    assert 0<view.pixel([.042,0.,.008])[0]<view.width


def test_colour_field(stock):
    doc = P.place(stock[0],scan_deg=(1.,1.4),finder=True)
    q = np.array([[.042,y,.008+z] for y in (-.001,.001) for z in (-.001,.001)])
    result = check_field(doc,np.tile(q,(3,1)),np.repeat([450e-9,532e-9,632.8e-9],4))
    assert np.min(result["on_chip"])>.95
    assert np.all((result["pixel"]>0)&(result["pixel"]<200))
    assert radius(np.array([4.,1.,2.]),np.array([1.,5.,3.]))==2.
