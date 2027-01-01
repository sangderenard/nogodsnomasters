"""Mechanical preflight. No graph host, no powered emitter."""
import json
import pytest

pytest.importorskip("camera_designer.volume_march")
from drone_optical_pod import probe,inspect,GREEN_DRAWING
from machine_object_export import json_graph


@pytest.mark.parametrize("channel",range(5))
def test_housed_detent(channel):
    doc = json_graph(probe(channel).document)
    report = inspect(doc)
    assert report["channel"]==channel and report["swept_clearance_mm"]>0
    assert report["drive_contacts"]==10
    assert not report["serial"]


def test_serialized_green_is_not_recut_or_substituted():
    expected = json.loads(GREEN_DRAWING.read_text())["settings"]["insert"]
    p = probe(1,drawing=GREEN_DRAWING)
    doc = json_graph(p.document)
    assert doc["phase_pod"]["fabrication"]==expected
    assert inspect(doc)["serial"]==expected["serial"]
    with pytest.raises(ValueError,match="green detent"):
        probe(0,drawing=GREEN_DRAWING)
    # A real break in the end bearing must leave the jacket unfit.
    doc["edges"] = [e for e in doc["edges"] if "pod.jacket" not in (e["a"]+e["b"])]
    with pytest.raises(ValueError,match="Loose parts"):
        inspect(doc)


def test_laser_contact_drilling_matters():
    doc = probe().document
    cap, = [p for p in doc["nodes"] if p["part_role"]=="drive-cover"]
    cap["panel_holes_m"] = cap["panel_holes_m"][:1]
    with pytest.raises(ValueError,match="drive contact"):
        inspect(doc)
