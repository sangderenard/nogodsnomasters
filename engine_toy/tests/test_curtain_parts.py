import numpy as np
import pytest

import board_from_pcb
import pcb
from curtain_parts import FABRIC_OVERRIDE, bake_curtain, curtain, export_curtain_poses
from light_table_scene import Placement, compose, yaw


def test_curtain_exports_both_directions_in_its_placed_frame(tmp_path):
    width, drop = 6.18, 2.40
    graph = compose([Placement("curtain",curtain(width,drop),(4.,3.,6.),yaw(np.pi/2))])
    product = export_curtain_poses(graph["nodes"],tmp_path)
    track, = product["tracks"]
    assert track["center_m"] == pytest.approx([4.,3.,6.])
    np.testing.assert_allclose(track["axes"], np.asarray(yaw(np.pi/2)).T, atol=1e-12)
    with np.load(tmp_path / product["file"]) as baked:
        frames = baked[track["vertices"]]
        triangles = baked["triangles"]
    assert triangles.max() < frames.shape[1]
    np.testing.assert_array_equal(frames,bake_curtain(width,drop).reshape(frames.shape))

    frame_x = frames[:,:,0].reshape(len(frames),2,-1)
    gaps = frame_x[:,1].min(axis=1)-frame_x[:,0].max(axis=1)
    assert abs(gaps[0]) < .03
    assert gaps[track["open_frame"]] > width*.70
    assert abs(gaps[track["close_frame"]]) < .05
    assert np.max(np.abs(frames[track["close_frame"]]-frames[0])) < .03
    assert np.min(frames[:,:,1]) > -2.91


@pytest.mark.parametrize("provider,execution",[(None,"local"),("test.fabric.resident","tensor_state_library")])
def test_fabric_card_routes_the_same_connector_for_both_providers(provider, execution):
    host = pcb.Board("host",[pcb.Chip("host","nodus",(
        pcb.Pin("command","state",pcb.TENSOR_HANDLE),pcb.Pin("positions","in",pcb.TENSOR_HANDLE),
    ))])
    fixture = pcb.Machine("test-draw-curtain",[host])
    fitted = FABRIC_OVERRIDE.connect(fixture,"host","fabric",{
        "command":"host.command","positions":"host.positions",
    },library_row=provider)
    chip = fitted.chips()["fabric"]
    assert chip.source == (provider or "spring.network.batched")
    assert chip.settings["execution"] == execution
    edge, = fitted.ribbons
    assert (edge.kind,edge.pins,edge.ground,edge.fixed) == ("card-edge",4,(2,),{1:"+5V"})
    assert edge.carries == {"host.command":3,"fabric.positions":4}
    for board in fitted.boards:
        assert not board_from_pcb.lay_out(fitted,board.name).unrouted
