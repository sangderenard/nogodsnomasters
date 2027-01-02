"""Exercise the authored meshes, contacts and fitted V scales together."""
import numpy as np
import pytest

import dyno_cell_chip as cell
import dyno_desk
import house_compute
import light_controls
import pcb
import rack_photo_regions
import studio_property
from engine_mesh import build_engine_mesh_instances
from light_table_scene import Placement, compose


def faces(graph):
    nodes = graph["nodes"]
    names = {"node_"+n["identity"].replace("/", "_").replace(".", "_"): n["identity"] for n in nodes}
    meshes = {names[m.name]: np.asarray(m.geometry[0]).reshape(-1, 3) @ m.frame + m.translation
              for m in build_engine_mesh_instances(graph) if m.name in names}
    return studio_property._face_controls(nodes, meshes)


def test_dyno_photographs_follow_the_card_and_the_fitted_cyclic_scales(tmp_path):
    graph = compose([Placement("dyno_console", dyno_desk.dyno_console(), (1., .74, .42))])
    card, = (n["identity"] for n in graph["nodes"] if n.get("dyno_cell"))
    data = {"faceplates": faces(graph), "dyno_cell": {"card": cell.export_cell_card(card, tmp_path)}}
    nodes = graph["nodes"]
    contacts = pcb.placed_panel_controls(nodes)
    inspection = studio_property.machine_health(nodes, data["faceplates"], contacts, [])
    machine, = inspection
    assert not machine["findings"]
    assert {("bios", "field_init"), ("sympy", "timing_card:equations")} <= set(machine["chips"])
    assert any(c.get("rear") and c.get("machine") == "power" for c in data["faceplates"]["dyno_console"])
    product, = (n for n in nodes if n.get("fabricated"))
    assert product["identity"] == card and product["pcb"]["soldered"] and product["fab_revision"]
    assert any(t["writer"] == "gate.elapsed" and "cell.period_s" in t["readers"]
               for t in product["pcb_machine"]["boards"][0]["traces"])
    assert len([n for n in nodes if n.get("board_mount_hole")]) >= 4
    layers = {p["field"]: p for p in rack_photo_regions.panel_layers(data, set())}
    assert set(layers) == {k[0] for k in cell.KNOBS}
    for name, _, setting, low, high, step, _ in cell.KNOBS:
        layer = layers[name]
        assert layer["board"] == card and layer["kind"] == "position" and setting in cell.READOUT
        assert layer["step"] == step and len(layer["poses"]) == round((high-low)/step)+1
        assert len(set(map(tuple, layer["poses"]))) == len(layer["poses"])
        assert any(n["identity"] == layer["pointer"] and n["part_role"] == "control-pointer"
                   for n in graph["nodes"])
        assert any({edge["a"], edge["b"]} == {layer["pointer"], layer["layer"]} for edge in graph["edges"])
    data["dyno_cell"]["card"]["board"] = "other/card"
    assert not list(rack_photo_regions.panel_layers(data, set()))
    data["dyno_cell"]["card"]["board"] = card
    dial = next(c for c in data["faceplates"]["dyno_console"] if c.get("action") == "load")
    dial["control_positions"].pop()
    with pytest.raises(ValueError, match="fitted scale"):
        list(rack_photo_regions.panel_layers(data, set()))


def test_chamber_reads_its_own_setting_through_the_declared_harness():
    chamber, _ = house_compute.light_machine()
    panel, _ = light_controls.panel(house_compute.DEPTH)
    graph = compose([Placement("light", chamber, (0., 0., 0.)),
                     Placement(light_controls.NAME, panel, (0., .3, 0.))])
    cable = pcb.Cable(f"{light_controls.NAME}.controls", "light.controls", slots=4)
    link, = (part.attributes["light_panel_link"] for part in light_controls.harness(graph, cable).parts
             if "light_panel_link" in part.attributes)
    rack = {"boards": {n["identity"]: n["pcb_machine"] for n in graph["nodes"] if n.get("pcb_machine")},
            "light_panel": link}
    data = {"faceplates": faces(graph), "compute_rack": rack}
    def rates():
        return {p["board"]: p for p in rack_photo_regions.panel_layers(data, set()) if p["field"] == "rate"}
    layers = rates()
    assert len(layers) == 2
    local = layers["light/light.main"]
    assert local["kind"] == "position" and len(local["poses"]) == 9
    assert any(n["identity"] == local["pointer"] and n["part_role"] == "control-pointer"
               for n in graph["nodes"])
    assert any({edge["a"], edge["b"]} == {local["pointer"], local["layer"]} for edge in graph["edges"])
    pins = link["pins"]
    link["pins"] = {}
    assert "light/light.main" not in rates()
    link["pins"] = {str(i): name for i, name in pins.items()}
    assert rates() == layers
    link["to"] = "other/controls"
    assert "light/light.main" not in rates()
