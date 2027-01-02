"""Run against the placed components and the existing PCB and server entries."""
from pathlib import Path
import sys

import numpy as np
from PIL import Image
import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import dark_photo_server as photo
import pcb
import scatter_fiber as fiber
from scatter_cluster import CircularFill, cluster, kit
from scatter_experiment import deliver
from scatter_mirror import dark_lab, faces, solve_drive
from scatter_return import Exposure


def exposure():
    w = np.zeros((3,32,32))
    w[0,1,3],w[1,1,4],w[2,2,3] = 2.e-8,1.e-8,4.e-8
    return Exposure(np.array([532.,632.8,488.])*1e-9,w,(w>0).astype(int),np.zeros((3,1,1)))


def test_full_bore_spacing_and_no_ghost_source():
    for rings in range(1,7):
        spec = CircularFill(rings,3*rings*(rings+1))
        xy = np.array(list(spec.centres()))
        d = np.linalg.norm(xy[:,None]-xy[None,:],axis=-1)
        assert len(xy)==spec.capacity
        assert np.min(d[np.triu_indices(len(xy),1)])>kit("cps_housing_d")
        assert np.linalg.norm(xy,axis=1).min()>.0061+kit("cps_housing_d")/2
    with pytest.raises(ValueError):
        CircularFill(2,19)
    hardware = cluster().build_graph()
    assert sum("emitter" in n for n in hardware["nodes"])==3
    assert all(n["emitter"]["gain"]==0. for n in hardware["nodes"] if "emitter" in n)


def test_lc_plugs_and_server_shutter(tmp_path,monkeypatch):
    monkeypatch.setenv("DARK_PHOTO_DISK",str(tmp_path))
    (tmp_path/"orders").mkdir()
    doc = dark_lab(photo_server=True).build_graph()
    triangles,facets = faces(doc)
    assert len(triangles)==2*len(facets)==384
    assert solve_drive(doc,{0:1.,1:1.,2:1.})["supply_w"]>0.
    plan = fiber.installed(doc)
    for device in plan.machines:
        pcb.check_python_chips(device)
    fifo, = pcb.plan(plan).fifos
    assert fifo.keep==0 and fifo.signal==fiber.FRAME
    shot = exposure()
    record = deliver(doc,shot,1)
    key = record["raster"]
    with np.load(tmp_path/record["raw"],allow_pickle=False) as data:
        for name in ("watts","samples","wavelengths_m"):
            np.testing.assert_array_equal(data[name],getattr(shot,name))
    a = photo.submit(tmp_path,{"raster":key})
    b = photo.submit(tmp_path,{"raster":key,"band":2})
    # An exposure later on the same lead must not replace a queued shot.
    shot.watts.fill(0)
    shot.samples.fill(0)
    cap = deliver(doc,shot,2)
    c = photo.submit(tmp_path,{"raster":cap["raster"]})
    def picture(number):
        result = photo.read_orders(tmp_path)[number]
        assert result["state"]=="done"
        return np.asarray(Image.open(tmp_path/result["picture"]))
    photo.work(tmp_path)
    rgb = picture(a)
    assert rgb.shape==(32,32,3) and tuple(rgb[2,3])==(0,0,255) and rgb[1,4,0]==64
    assert picture(b)[2,3]==65535 and not picture(c).any()
    with pytest.raises(ValueError):
        photo.submit(tmp_path,{"raster":key,"band":3})
    with pytest.raises(ValueError):
        photo.submit(tmp_path,{"raster":"../orders"})
    next(n for n in doc["nodes"] if n.get("service_connector")=="lc-plug").pop("connected_to")
    assert not fiber.installed(doc).cables
    assert deliver(doc,shot,3) is None


def test_idle_malformed_and_capped_are_distinct():
    frame = fiber.packet(exposure(),5)
    values = fiber.unpack(frame)
    assert values["sequence"]==5
    old = b"last good frame"
    assert fiber.archive(bytes(fiber.FRAME_BYTES),old)==(old,)
    with pytest.raises(ValueError):
        fiber.unpack(frame[:-8])
    bad = exposure()
    bad.watts[0,0,0] = np.nan
    with pytest.raises(ValueError):
        fiber.packet(bad,6)


def test_ball_pose_moves_glass_and_keeps_tail_fixed():
    from scatter_ball import aimable
    for pitch,yaw in [(0.,0.),(18.,18.),(-18.,-18.)]:
        doc = aimable(pitch=pitch,yaw_deg=yaw).build_graph()
        lens, = (n for n in doc["nodes"] if n.get("part_role")=="receiver-objective")
        port, = (n for n in doc["nodes"] if n.get("compute_fiber_port")=="raster_out")
        np.testing.assert_allclose(lens["reference_position"],.018*np.array(doc["aim_axis"]),atol=1.e-15)
        np.testing.assert_allclose(port["reference_position"],[0.,0.,-.0524],atol=1.e-15)
    with pytest.raises(ValueError):
        aimable(pitch=19.)
