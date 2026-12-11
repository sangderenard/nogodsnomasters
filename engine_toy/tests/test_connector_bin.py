"""The connector parts bin: every connector builds, meshes and declares
itself; the pin-header engine takes any pinout its family allows."""
import pytest

import connector_bin as cbn


def test_the_bin_builds_and_every_part_meshes():
    import vehicle_mesh
    g = cbn.parts_bin().build_graph()
    parts = vehicle_mesh.build_drivetrain_solid_parts(g)
    assert len(parts) == len(g["nodes"])
    kinds = {n.get("connector") for n in g["nodes"] if n.get("connector")}
    for want in ("phone-1/4", "phone-3.5mm", "RCA", "banana-4mm", "8P8C", "6P4C", "ring-#8", "spade-#8",
                 "spring-clip", "8981 1x4", "Mini-Fit-Jr 2x3", "KK-254 1x3", "Micro-Fit-3.0 2x2"):
        assert want in kinds, want
    genders = {n.get("connector_gender") for n in g["nodes"] if n.get("connector")}
    assert genders == {"male", "female"}


def test_a_housing_takes_any_pinout_its_family_allows():
    pinout = [{"wire": "red", "label": "+5V"}, None, {"wire": "black", "key": "d"}, {}]
    parts = cbn.molex("h", (0, 0, 0), (1, 0, 0), (0, 1, 0), family="Mini-Fit-Jr", rows=2, cols=2, pinout=pinout)
    names = {p.identity for p in parts}
    assert {"h.cavity_1", "h.cavity_2", "h.cavity_3", "h.cavity_4"} <= names
    assert "h.wire_2" not in names and "h.socket_2" not in names        # an empty cavity
    assert {"h.wire_1", "h.wire_3", "h.wire_4"} <= names
    assert {"h.key_3_l", "h.key_3_r"} <= names                          # the D-shaped cavity
    wire = next(p for p in parts if p.identity == "h.wire_1")
    assert wire.material == "cable-band-red" and wire.attributes["signal"] == "+5V"
    with pytest.raises(ValueError):
        cbn.molex("h", (0, 0, 0), (1, 0, 0), (0, 1, 0), family="KK-254", rows=2, cols=2)
    with pytest.raises(ValueError):
        cbn.molex("h", (0, 0, 0), (1, 0, 0), (0, 1, 0), family="Mini-Fit-Jr", rows=2, cols=2, pinout=[{}])


def test_stereo_has_a_ring_and_mono_does_not():
    mono = {p.identity for p in cbn.phone_plug("p", (0, 0, 0), (1, 0, 0), poles=2)}
    stereo = {p.identity for p in cbn.phone_plug("p", (0, 0, 0), (1, 0, 0), poles=3)}
    assert "p.ring" not in mono and "p.ring" in stereo
