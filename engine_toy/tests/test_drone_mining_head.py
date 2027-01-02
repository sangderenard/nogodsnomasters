"""Installed mining-head optics, service interfaces and work contact checks."""
import numpy as np
import pytest

pytest.importorskip("camera_designer.volume_march")

from drone_contact_cap import contacts
from drone_mining_head import head, PUPILS, PUPIL_R, WORK_FOCUS_M
from drone_rgb_registration import placement, TARGET_M, LENGTH_M
from drone_work_view import inspection_limit
from drone_zoom import part, cartridge, SIDE
from light_table_delivery import KIND


@pytest.fixture(scope="module")
def assembled():
    return head().build_graph()


def test_fixed_fibers_and_shared_objective(assembled):
    d=assembled
    assert not d["phase_collection"] and not d["switched"]
    roles=[n["part_role"] for n in d["nodes"]]
    assert not {"phase-detector","phase-corrector","tilt-ring","delivery-switch"} & set(roles)
    assert roles.count("common-objective")==1 and roles.count("delivery-lens")==5
    assert roles.count("mining-guide")==5 and roles.count("pen-shim")==6
    for n in d["nodes"]:
        if n["part_role"]=="mining-guide":
            assert n["bend_radius_m"]>=n["cable_spec"]["min_bend_m"]
    ports={p["identity"]:p for n in d["nodes"] for p in n.get("ports",())}
    mates=[e for e in d["edges"] if e.get("transport_domain")==KIND]
    assert len(mates)==13
    assert len({e[key] for e in mates for key in ("a_port","b_port")})==26
    for edge in mates:
        a,b=(ports[edge[key]] for key in ("a_port","b_port"))
        assert a["kind"]==b["kind"]==KIND
        np.testing.assert_allclose(a["position"],b["position"],atol=1.e-12,rtol=0.)
        np.testing.assert_allclose(a["direction"],-np.array(b["direction"]),atol=1.e-12)
    assert all(np.linalg.norm(a-b)>2*PUPIL_R for i,a in enumerate(PUPILS) for b in PUPILS[:i])


@pytest.mark.parametrize("index",range(3))
def test_index_and_card(index,assembled):
    d=assembled if index==0 else head(rgb=index).build_graph()
    selected,=(n for n in d["nodes"] if n.get("emitter",{}).get("selected"))
    assert selected["placement"]=="pen"+str(index)
    p,R=placement()
    np.testing.assert_allclose(selected["emitter"]["face_center_m"],p,atol=1.e-12)
    np.testing.assert_allclose(selected["emitter"]["direction"],R[:,2],atol=1.e-12)
    mouth,=(n for n in d["nodes"] if n["part_role"]=="rgb-projector-sleeve")
    exit_,=(p for p in mouth["ports"] if p["port_role"]=="beam-front")
    np.testing.assert_allclose(exit_["position"],p+LENGTH_M*R[:,2],atol=1.e-12)
    np.testing.assert_allclose(np.asarray(exit_["position"])+.15*np.asarray(exit_["direction"]),
                               TARGET_M,atol=1.e-12)


def test_support_requires_all_three_feet(assembled):
    assert contacts(assembled)["supported"]
    for change in (dict(missing=(1,)),dict(normal=(.05,0.,1.)),dict(offset_m=.001),dict(offset_m=-.001)):
        assert not contacts(assembled,**change)["supported"]
    with pytest.raises(ValueError):
        contacts(head(cap=False).build_graph())


def test_operator_sensor_does_not_replace_survey_detector(assembled):
    chip=part(assembled,"optical-detector")
    assert chip["sensor"]["readout"]==[1280,800]
    assert chip["image_distance_m"]==WORK_FOCUS_M[0]
    stock,=(p for p in cartridge().parts if p.part_role=="optical-detector")
    assert stock.attributes["sensor"]["side"]==SIDE
    assert 31.e-6<inspection_limit(450.e-9,.15)<33.e-6
    assert 44.e-6<inspection_limit(632.8e-9,.15)<46.e-6


def test_round_stop_is_a_physical_swap():
    from drone_coincidence import DOT_RADIUS_MM
    from drone_rgb_registration import projector
    unit=projector(mask="dot")
    plate,=(p for p in unit.parts if p.part_role=="rgb-scrim")
    assert plate.attributes["dot_radius_m"]==DOT_RADIUS_MM*.001
    assert not any(p.part_role=="reticle-print" for p in unit.parts)
    with pytest.raises(ValueError):
        projector(mask="missing")


def test_work_return_and_black_card():
    pytest.importorskip("_spectral_kernels")
    from drone_work_view import image
    from drone_rgb_registration import capture
    d=head(zoom=1).build_graph()
    packets=list(capture(side=96))
    bright=list(image(d,packets,diffuse=.6))
    dark=list(image(d,packets,diffuse=0.))
    for light,black in zip(bright,dark,strict=True):
        assert light["film"].shape==(800,1280) and light["survey"].shape==(32,32)
        assert light["film"].dtype==np.float64 and 0<light["relative_signal"]<1
        assert np.count_nonzero(light["film"])>np.count_nonzero(light["survey"])
        assert not black["film"].any() and not black["survey"].any() and black["detected"]==0
