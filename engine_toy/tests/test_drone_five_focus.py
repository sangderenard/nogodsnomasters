"""Five live sources, one open-air crossing, five independent references."""
import json

import numpy as np
import pytest

pytest.importorskip("camera_designer.volume_march")
from drone_five_focus import bench, train, RADIUS, NAMES, X, co, GREEN_DRAWING
from scatter_mirror import solve_drive, illumination


def test_five_simultaneous_arms():
    bank,optics = bench()
    solve_drive(bank,dict.fromkeys(range(5),.1))
    _,waves,gains = illumination(bank,side=4)
    np.testing.assert_allclose(waves*1.e9,[632.8,532.,450.,850.,365.])
    assert np.all(gains>0)
    for role in ("reference-flat","optical-detector","phase-corrector","receiver-objective",
                 "pickoff-plate","sample-relay"):
        found = [n for n in optics["nodes"] if n["part_role"]==role]
        assert len(found)==5
    for node in found:
        assert node["placement"].removesuffix("-relay") in NAMES
        axis = np.asarray(node["lathe_axis"])
        np.testing.assert_allclose(np.asarray(node["reference_position"])+RADIUS*axis,
                                   bank["calibration_origin_m"],atol=1e-12,rtol=0)
    solve_drive(bank,{k:float(k!=1)*.1 for k in range(5)})
    assert (illumination(bank,side=4)[2]>0).tolist()==[True,False,True,True,True]


@pytest.mark.parametrize("k",range(5))
def test_nominal_collected_field(k):
    spec,design,spacing,relay = train(k)
    if k==1:
        assert design.relief.serial==json.loads(GREEN_DRAWING.read_text())["settings"]["insert"]["serial"]
    lens=relay.prescription(spec)
    for h in np.linspace(0.,spec.stop,17):
        q = lens.trace_detailed([0.,h,0.],X)
        assert q.reason==co.TerminationReason.PASSED and len(q.events)==4
        t = (RADIUS-q.origin[0])/q.direction[0]
        assert t>0
        # Ideal on-axis incoming bundle. Native broadening is measured in the bake.
        assert np.linalg.norm((q.origin+t*q.direction)[1:])<.1e-6
