"""Physical drawing and measurement checks for the interchangeable port."""
from dataclasses import replace
import json
import numpy as np
import pytest

pytest.importorskip("camera_designer.wave_t4_calibrations")
from drone_relief import Relief,CLEAR,COUNT,SITE,LEVELS,TRAVEL,UM,GLASS
from drone_reducer import GREEN,Reducer,pupil,vm
from drone_coatings import index,stack
from drone_interferometer import WHEEL_HEAD
from diagram_tuner import checked,optics
from drone_registration import fabricate,reseat


def test_monotone_intervals_and_interior_slope_limit():
    h = (80.,-60.,25.,-7.)+(0.,)*(COUNT-4)
    p = Relief(h)
    assert p.spline(0,1)==0 and p.spline(CLEAR,1)==0
    for i,(a,b) in enumerate(zip(h,(*h[1:],0.))):
        inside = p.height_nm((i+np.arange(10)/10)*SITE)
        assert inside.min()>=min(a,b) and inside.max()<=max(a,b)
    assert p.drawing()["max_slope"]==pytest.approx(.105)
    assert p.drawing()["span_nm"]==140.
    hard = replace(p,form="steps")
    assert hard.drawing()["levels"]<=LEVELS
    assert hard.height_nm(.999)==hard.height_nm(0.)
    assert hard.height_nm(0.)!=hard.height_nm(1.)
    assert hard.drawing()["narrowest_land_um"]>=1
    assert max(abs(hard.terraces))<=300.
    with pytest.raises(ValueError):
        Relief((301.,)*COUNT)


def test_coherent_stack_order_phase_and_passivity():
    ng = float(vm.glass(GLASS).index(np.array([GREEN]))[0])
    r,t = stack((),GREEN,1,ng)
    assert abs(r)**2+abs(t)**2==pytest.approx(1.)
    mg = index("MgF2",GREEN)
    d = 1.e9*GREEN/(4*mg.real)
    qa,qt = stack((("MgF2",d),),GREEN,1,ng)
    assert abs(qa)**2<abs(r)**2 and abs(qt.real)<1.e-12
    pair = (("SiO2",40.),("Ta2O5",70.))
    a,b = stack(pair*7,GREEN,1,ng)
    assert 0<abs(a)**2+abs(b)**2<1
    assert abs(a)!=abs(stack(pair[::-1]*7,GREEN,1,ng)[0])
    with pytest.raises(ValueError):
        index("SiO2",100.e-9)


def test_die_replay_and_reseating_do_not_recut():
    p = Relief((32.,-42.)+(0.,)*(COUNT-2))
    die = fabricate(p,432,2.)
    assert die==fabricate(p,432,2.) and die!=fabricate(p,433,2.)
    a,b = (reseat(die,i,TRAVEL/2) for i in (12,13))
    assert a.heights_nm==b.heights_nm==die.heights_nm
    assert a.shift_um!=b.shift_um
    assert a.serial==b.serial
    with pytest.raises(ValueError):
        replace(a,shift_um=(3.,3.))


def test_installed_carrier_matches_drawing_and_t4():
    record = dict(heights_nm=[20.,-25.]+[0.]*(COUNT-2),front=[["MgF2",96.]],shift_um=[.5,0.])
    s = checked(dict(insert=record))
    spec,lens,spacing = optics(json.loads(json.dumps(s)))
    info,f = pupil(GREEN,spec,lens,spacing=spacing)
    assert info["corrector"]==lens.relief.drawing()
    assert info["films"]["front"]["transmission"]>info["films"]["rear"]["transmission"]
    at = pupil(GREEN,spec,lens,spacing=spacing,prepare_relief=True)
    flat,base = at(replace(lens.relief,heights_nm=Relief().heights_nm))
    assert not np.array_equal(base["front"],f["front"])
    with pytest.raises(ValueError):
        at(Relief())
    with pytest.raises(ValueError):
        checked(dict(bore=140,insert=record))
    with pytest.raises(ValueError):
        pupil(GREEN,WHEEL_HEAD,Reducer(relief=Relief()))
    for form in ("smooth","steps"):
        from vehicle_mesh import _node_solid_geometry
        from camera_designer.volume_march import _check_closed
        d = replace(lens,relief=replace(lens.relief,form=form))
        parts = d.hardware(spacing,spec=spec).build_graph()["nodes"]
        optic, = [p for p in parts if p["part_role"]=="phase-corrector"]
        assert optic["optic"]==d.relief.drawing()
        _check_closed(_node_solid_geometry(optic)[0].reshape(-1,3,3))

def test_alignment_refuses_missing_clipped_or_ambiguous_signals():
    from drone_registration import calibrate,signature
    with pytest.raises(ValueError,match="unclipped"):
        signature(dict(estimate=np.ones(3),clipped=1))
    with pytest.raises(ValueError,match="unclipped"):
        signature(dict(estimate=np.zeros(2)))
    with pytest.raises(ValueError,match="distinguish"):
        calibrate(lambda v:dict(estimate=np.ones(5)))


def test_fabrication_receipt_survives_drawing_reload():
    from diagram_tuner import insert_part
    p = Relief((12.,62.,-21.)+(0.,)*(COUNT-3))
    cut = reseat(fabricate(p,991,2.),815,2.)
    record = dict(heights_nm=list(cut.heights_nm),serial=cut.serial,shift_um=list(cut.shift_um),
                  witness_nm=list(p.heights_nm),figure_nm=2.,clearance_um=2.,
                  alignment=dict(command=[0.,0.],history=[.01]))
    settings = checked(dict(insert=record))
    restored = checked(json.loads(json.dumps(settings)))
    assert restored==settings
    assert insert_part(restored["insert"])==cut
    with pytest.raises(ValueError):
        fabricate(cut,30,1)
    with pytest.raises(ValueError,match="seating land"):
        fabricate(Relief((3.,)*COUNT),30,1)
    with pytest.raises(ValueError):
        checked(dict(insert=dict(record,witness_nm=[0.])))


def test_each_detent_receives_its_own_cartridge():
    from drone_optical_loadout import cartridge,wavelength
    drawings = set()
    for index in range(5):
        spec,lens,spacing = cartridge(index)
        assert spacing>0 and spec.snoot_bore_m==120*UM
        assert not lens.relief.serial and lens.relief.heights_nm not in drawings
        assert wavelength(index)>0
        drawings.add(lens.relief.heights_nm)
