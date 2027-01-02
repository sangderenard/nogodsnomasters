"""Registration, shared complex reference and constrained two-surface fitting."""
from dataclasses import replace
import json
import numpy as np
import pytest

pytest.importorskip("camera_designer.wave_t4_calibrations")
from diagram_fit import uniform_metrics,uniform_target,solve,tensor_solve
from diagram_tuner import checked,field_view,optics,UM
from drone_reducer import Reducer,GREEN,pupil
from drone_interferometer import WHEEL_HEAD


def test_both_faces_share_the_hardware_prescription():
    from vehicle_mesh import _node_solid_geometry
    from camera_designer.volume_march import _check_closed
    s = checked(dict(bend=[.01,.012,75.,91.],bore=120,trim=5))
    spec,lens,spacing = optics(s)
    assert spacing==pytest.approx(Reducer().spacing(GREEN)+5*UM)
    glass = lens.glass()
    m = lens.hardware(spacing,spec=spec)
    nodes = [n for n in m.build_graph()["nodes"] if n["part_role"]=="reducer-lens"]
    for i,n in enumerate(nodes):
        _check_closed(_node_solid_geometry(n)[0].reshape(-1,3,3))
        assert n["optic"]["curvatures_per_m"]==glass[i]["curvatures_per_m"]
        assert glass[i]["center_thickness_m"]==Reducer().glass()[i]["center_thickness_m"]
    with pytest.raises((FloatingPointError,ValueError)):
        replace(lens,bend=(2000.,0.,0.,0.)).glass()
    with pytest.raises(ValueError):
        checked(dict(bend=[0.,0.,0.]))


def test_constant_phase_across_wrap_and_attenuation():
    f = np.exp(1j*np.array([np.pi-.02,-np.pi+.02]))
    target = uniform_target(f)
    np.testing.assert_allclose(target,[-1.,-1.])
    stats = uniform_metrics(f,f,target)
    assert stats["phase_rms_rad"]==pytest.approx(.02)
    assert uniform_metrics(.5*f,f,target)["loss"]>stats["loss"]
    assert uniform_metrics(-f,f,target)["phase_rms_rad"]==pytest.approx(np.pi-.02)
    with pytest.raises(ValueError):
        uniform_target(np.zeros(3,complex))


def test_both_face_fit_uses_a_shared_diameter_and_reference():
    lens = Reducer()
    args = (replace(WHEEL_HEAD,snoot_bore_m=120*UM),lens,lens.spacing(GREEN),1,
            [[0.,0.,-45*UM],[0.,0.,45*UM]],240*UM)
    steps,meta = solve(*args,iterations=1,goal="flat",web=True)
    assert meta["samples"]>10000
    assert meta["gap_m"]==pytest.approx(90*UM)
    assert meta["plane_x_m"]==-WHEEL_HEAD.input_at
    with pytest.raises(StopIteration) as result:
        matrix,rhs = next(steps)
        for _ in range(8):
            delta = tensor_solve(matrix,rhs)
            np.testing.assert_allclose(matrix@delta,rhs,rtol=1e-9)
            matrix,rhs = steps.send(delta)
    fit = result.value.value
    assert fit["after"]["loss"]<meta["before"]["loss"]
    assert fit["bend"][:2]==[0.,0.]
    assert all(fit["bend"][2:])
    json.dumps(fit,allow_nan=False)
    with pytest.raises(ValueError):
        solve(*args[:4],[[0.]*3]*2,args[5])


def test_foil_views_are_registered_and_conjugate_positions_agree():
    right,left = [field_view(checked(dict(field="rim",side=side))) for side in ("right","left")]
    a,b = right.pixel([0,0,55*UM]),left.pixel([0,0,55*UM])
    assert a[0]+b[0]==pytest.approx(right.width)
    assert a[1]==b[1]==right.height/2
    info,fields = pupil(GREEN,WHEEL_HEAD)
    from camera_software.complex_optical_operators import optical_phase
    from camera_designer.wave_t4_calibrations import C_LIGHT
    axis = len(fields["axis_m"])//2
    chief = fields["exit"][axis,axis]
    assert chief/abs(chief)==pytest.approx(optical_phase(C_LIGHT/GREEN,info["chief_exit_opl_m"]))
    assert fields["source_plane_x_m"]==info["source_plane_x_m"]


def test_joint_fit_reports_only_accepted_forms_and_moves_real_spacing():
    from diagram_tuner import system_columns
    spec,lens,spacing = optics(checked(dict(bore=120)))
    steps,meta = solve(spec,lens,spacing,"train",[[0.,0.,-45*UM],[0.,0.,45*UM]],240*UM,
                       iterations=1,goal="flat",web=True)
    matrix,rhs = next(steps)
    assert matrix.shape==(5,5)
    assert list(system_columns(matrix,rhs))=="aa ab ac ad ae bb bc bd be cc cd ce dd de ee ra rb rc rd re".split()
    assert meta["progress"]["iteration"]==0
    assert meta["progress"]["trace"]==meta["progress"]["original"]
    original = meta["progress"]
    matrix,rhs = steps.send(np.array([0.,0.,0.,0.,21.]))
    assert meta["progress"] is original
    with pytest.raises(StopIteration) as result:
        for _ in range(8):
            matrix,rhs = steps.send(tensor_solve(matrix,rhs))
    fit = result.value.value
    assert fit["after"]["loss"]<meta["before"]["loss"] and all(fit["bend"])
    assert meta["progress"]["iteration"]==1
    assert meta["progress"]["trace"]!=meta["progress"]["original"]
    assert meta["progress"]["after"]==fit["after"]
    assert 0<abs(fit["trim_um"])<=20
    assert not fit["trim_um"].is_integer()
    _,physical,gap = optics(checked(dict(bend=fit["bend"],trim=fit["trim_um"])))
    assert gap==fit["spacing_m"]
    assert physical.glass()==fit["prescription"]
    for stock,new in zip(lens.glass(),physical.glass()):
        assert stock["center_thickness_m"]==new["center_thickness_m"]
    json.dumps(meta,allow_nan=False)
    with pytest.raises(ValueError):
        checked(dict(trim=-20.001))
