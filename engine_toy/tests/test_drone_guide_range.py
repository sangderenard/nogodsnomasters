"""Receiver data must remain distinct from optical visibility and surveyed distances."""
from itertools import product
from types import SimpleNamespace
import numpy as np
import pytest
from scipy.constants import c
from drone_guide_range import BASELINE_M,STEPS,TONES_HZ,decode,detector,expose,instrument
from drone_reader_card import (ARM,PAIR,FINDER,ANALYSE,DOCK,BASIC,RANGE,PILOT,
                               ANALYZERS,SurveyReceiver,selection,prescription,sequence)


def counts(d):
    angle=(d+np.hypot(d,BASELINE_M))*np.array(TONES_HZ)*2*np.pi/c
    return detector().black_level_adu+10000+4000*np.cos(STEPS-angle[:,None])


def test_two_independent_clocks_and_invalid_measurements():
    for d in (.25,.5,1.,3.,5.):
        assert decode(counts(d))[0]==pytest.approx(d,abs=2e-12)
    for values in (np.full(8,512.),np.full(8,np.nan),np.full(8,40000.),counts(8.2),
                   np.stack((counts(.5)[0],counts(3.)[1]))):
        assert decode(values) is None
    values=counts(.5)
    values[0,1]=detector().white_level_adu
    assert decode(values) is None


def core():
    from scatter_ball import aimable
    from light_table_scene import Placement,compose
    return compose([Placement("forward",aimable(guide_ir=True,core_only=True),(0.,0.,0.))])


def test_exclusive_shutter_and_reversible_insert():
    from drone_guide_lamp import lamp_exposure
    d=core()
    chip,beam,pole,axis,r=instrument(d,"forward")
    assert np.linalg.norm(beam-pole)==pytest.approx(BASELINE_M)
    assert np.dot(beam-pole,axis)==pytest.approx(0.)
    assert not lamp_exposure(d,"forward")[0].any()
    assert expose(chip,"forward",shutter=False)==0
    assert expose(chip,"forward",lamp=True)==0
    assert expose(chip,"forward")==pytest.approx(.008)
    s=SimpleNamespace(slice_id=0,sensor_integrating=True,flash_active=True,t0=0.,t1=.008)
    frame=SimpleNamespace(slices=[s],t0=s.t0,t1=s.t1)
    for bits in (0,PILOT,RANGE):
        reader=SurveyReceiver(ARM|BASIC|DOCK|bits)
        gates=reader.pulse(frame,s,0.,feedback=(-1,-1),guide=chip)
        assert gates["guide_read"] and bool(gates["guide_range"])==(bits==RANGE)
        assert bool(gates["guide_lamp"])==(bits==PILOT)
        assert not any(gates[k] for k in ("laser_a","laser_b","finder_a","finder_b","read"))
        assert gates["move_a"]==gates["move_b"]==-1
    with pytest.raises(ValueError):
        SurveyReceiver(ARM|BASIC|DOCK|RANGE|PILOT).pulse(frame,s,0.,feedback=(-1,-1),guide=chip)


def test_modes_and_encoder_feedback():
    from drone_accessory_ring import BEAM,CAMERA
    for settings in product(BEAM,CAMERA,ANALYZERS,(3100,5500,10200)):
        assert prescription(selection(*settings))==settings
    key=selection("open","open","clear",5500)
    def fire(bits,ack):
        return sequence(.00025,ARM|DOCK|bits|(key<<5),359.,0.,4.,2.,0,0,key,ack)
    assert fire(0,-1)[:4]==(1,0,0,0)
    assert fire(PAIR,-1)[:4]==(0,0,0,0)
    assert fire(PAIR,key)[:4]==(1,1,0,0)
    assert fire(PAIR|FINDER,key)[:4]==(0,0,1,1)
    assert fire(PAIR|ANALYSE,key)[:4]==(0,0,0,0)


def test_retroreflection_is_finite_and_has_an_energy_budget():
    from drone_guide_tracks import tape_brdf,RETRO_IR
    cos=np.linspace(0.,1.,100001)
    response=tape_brdf(cos,RETRO_IR)
    assert np.all(np.diff(response)>=0)
    assert response[-1]>response[0]
    assert 2*np.pi*np.trapezoid(response*cos,cos)<=RETRO_IR["diffuse"]+RETRO_IR["retro"]
    with pytest.raises(ValueError):
        tape_brdf(1.,dict(RETRO_IR,retro=1.))

