"""Reference geometry, spectral calibration, keying, replay and heat accounting."""
from types import SimpleNamespace
import numpy as np
import pytest

pytest.importorskip("camera_designer.volume_march")
from diagram_tuner import checked
from drone_five_projector import Projector
from drone_accessory_ring import BEAM,CAMERA,SEATS,prescription,focus_lens
from drone_scan_head import scanner
from drone_rgb_finder import absorption,keyed_exposure
from diagram_emission import Emission,replay,measure,Terminal
from diagram_thermal import thermal_card,expose


P = Projector(card_mm=50,focus_mm=5.5,cased=True,exit_mm=4.8)


def test_seats_and_detents():
    assert SEATS[0][1]-SEATS[1][1]>sum(row[2]+.025 for row in SEATS)
    for beam in BEAM:
        for finder in CAMERA:
            parts = scanner(P,finder=True,wheels=[beam,finder],protected=True).parts
            nodes = {p.part_role:p for p in parts}
            a,b = nodes["beam-wheel"],nodes["finder-wheel"]
            assert np.linalg.norm(np.subtract(a.position,b.position))>sum(
                item.attributes["sweep_radius_m"] for item in (a,b))
            for name,role in (("grating","phase-insert"),("focus","focus-insert")):
                optic = nodes[role]
                assert optic.attributes["engaged"]==(beam==name)
                if beam==name:
                    np.testing.assert_allclose(optic.position[1:],[0.,.008],atol=1e-15)
            assert (b.attributes["aperture_m"]==0)==(finder=="dark")
            assert nodes["projector-window"].identity!=nodes["finder-window"].identity
    assert prescription()["form"]=="sinusoidal-phase-grating"
    assert focus_lens()[0]["center_thickness_m"]<.002
    with pytest.raises(ValueError):
        checked(dict(protected=True))
    with pytest.raises(ValueError):
        checked(dict(scanner=True,range_mm=50,finder=True,wheels=["open","grating"]))


def test_power_matrix_and_preservation_of_dark():
    a = Emission.__new__(Emission)
    a.terminal = SimpleNamespace(x=.042,exit=.0312,protected=False,half=.006,
        waves=np.array([450.,532.])*1e-9,notes=dict(wheels=["open","stop"],drawing={},scan_deg=[0.,0.]))
    a.launch = np.array([2.,4.])
    a.sources = ["blue","green"]
    a.job = {}
    a.roots = 6
    a.rows = [np.array([[0,0,1,0,0,.001,0,.8,0,0,1],
                        [0,0,1,0,0,0,.002,1.,1,1,1],
                        [0,0,1,0,0,.012,0,.2,0,0,0]])]
    record = a.bake()
    assert replay(record,[2,4]).sum()==pytest.approx(1.8)
    assert replay(record,[2,4],"exit_matrix").sum()==pytest.approx(2.)
    np.testing.assert_array_equal(replay(record,[0,0]),0.)
    assert measure(record)["diameter80_mm"]==pytest.approx(4.)
    with pytest.raises(ValueError):
        replay(record,[np.nan,0.])


def test_film_key_subtracts_ambient_and_preserves_sign():
    from camera_designer.spectral_sensor_basis import response_matrix
    nm = np.array([365,450,532,632.8,687.1,741.4,795.7,850.])
    q = absorption(nm*1.e-9)
    assert np.all((q>0)&(q<1))
    r = response_matrix([dict(center_hz=299792458.e9/w,width_oct=.04,gain=1.) for w in nm],nm)
    np.testing.assert_allclose(np.diag(r),1.)
    frame = SimpleNamespace(slices=[SimpleNamespace(flash_active=on,flash_weight=.5 if on else 0.,dt=.04)
                                    for on in (True,False)])
    signal = np.arange(8.)
    np.testing.assert_allclose(keyed_exposure(signal,1.,frame,r),r@signal,atol=1.e-13)
    assert np.all(keyed_exposure(np.zeros(8),np.array([[1.]*8,[2.]*8]),frame,r)<0.)
    with pytest.raises(ValueError):
        keyed_exposure(signal,1.,SimpleNamespace(slices=frame.slices[:1]),r)


def test_card_conserves_heat_and_spreads_it():
    card = dict(identity="witness",material="card-stock",body_half_extent_m=[.0001,.006,.006])
    a = thermal_card(card,(3,7,7))
    out = expose(a,[[0.,0.]],[1.],absorbed_j=.0001,exposure_s=.08,cool_s=.25)
    assert out["stored_j"]==pytest.approx(.0001,rel=1.e-8)
    assert 0<out["final_peak_k"]<out["peak_k"]
    assert np.count_nonzero(out["watts"])==1
    with pytest.raises(ValueError):
        a.step(.001,source_w={"witness":np.ones((3,7,1))})


def test_guard_survives_product_mesh_precision():
    from drone_thruster_pack import _pose
    from drone_survey_head import IN_SOCKET
    from mesh_primitives import panel_mesh
    outer,inner = _pose(12.,-15.)
    turn = outer@inner@IN_SOCKET
    parts = scanner(P,finder=True,wheels=["grating","open"],protected=True).parts
    plates = [p for p in parts if p.attributes.get("panel_holes_m")]
    assert len(plates)==7
    for p in plates:
        a = p.attributes
        cut = [np.asarray(h)@turn.T for h in a["panel_holes_m"]]
        rim = np.asarray(a["panel_corners_m"])@turn.T
        verts,_ = panel_mesh(turn@p.position,rim,a["panel_thickness_m"],cut)
        f = np.round(verts,9).reshape(-1,3,3)
        area = np.linalg.norm(np.cross(f[:,1]-f[:,0],f[:,2]-f[:,0]),axis=1)
        assert np.all(area>0), p.identity
