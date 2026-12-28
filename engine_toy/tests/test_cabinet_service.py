"""The installed cabinet and Precision kit meet at a physical, versioned drive."""

from math import dist, sqrt

import pytest

import fasteners
import manufacture
import pcb
from engine_mesh import build_engine_mesh_instances
from house_edit_tools import SMALL_SPANNER, precision_tool_bag
from house_resident import map_server
from light_table_scene import Placement, compose
from map_service_cabinet import (MAP_POSITION, _install_object_interface, _object_links,
                                 cabinet_service_parts, cabinet_shell, object_library)


def test_precision_wrench_has_a_real_jaw_and_service_action():
    graph = precision_tool_bag().build_graph()
    assert len(graph["nodes"]) == 9
    action, = graph["actions"]
    wrench, = (node for node in graph["nodes"] if node["identity"] == action["destination"])
    assert action["gesture"] == "held-primary" and action["operation"] == "inventory_use"
    assert action["fabrication_key"] == SMALL_SPANNER.revision == wrench["fabrication_key"]
    assert len(SMALL_SPANNER.revision) == 64
    assert manufacture.PRODUCTS[SMALL_SPANNER.key] == SMALL_SPANNER
    assert manufacture.RECIPES["office"][SMALL_SPANNER.key]["cost_lane"] == "safe_usd"
    assert wrench["tool_drive"] == action["tool_drive"] == "hex-washer"
    corners = wrench["panel_corners_m"]
    assert corners[4][2] - corners[3][2] == pytest.approx(wrench["across_flats_m"])
    mesh, = (part for part in build_engine_mesh_instances(graph) if part.name.endswith("_spanner-small"))
    assert len(mesh.vertices) > 0


def test_service_targets_are_fitted_to_the_actual_cover_and_rails():
    holder = "Service cabinet"
    graph = compose([Placement(holder, cabinet_shell(), MAP_POSITION)])
    nodes = {node["identity"]: node for node in graph["nodes"]}
    assert not any(node.get("fabrication_key") == SMALL_SPANNER.revision for node in nodes.values())
    base, *bolts, cover = cabinet_service_parts(graph, holder)
    assert len(bolts) == 4 and cover["release"] == [bolt["part"] for bolt in bolts]
    assert cover["tool_revision"] == SMALL_SPANNER.revision
    assert "take off" in nodes[cover["part"]]["service_remove_words"]
    assert "put back" in nodes[cover["part"]]["service_install_words"]
    assert all(bolt["bench_parent"] == cover["bench_parent"] == base["part"] for bolt in bolts)
    detail = {node["identity"]: node for node in fasteners.detailed_fasteners(graph)["nodes"]}
    for bolt in bolts:
        head = nodes[bolt["part"]]
        assert "loosen" in head["service_remove_words"]
        assert "tighten" in head["service_install_words"]
        assert head["service_tool_label"] == "Small wrench"
        rail = nodes[f'{holder}/{head["into"]}']
        assert rail["tapped"] == head["fastener"]["thread"]
        assert head["engaged_m"] < head["tapped_depth_m"] <= 2 * rail["body_half_extent_m"][2]
        assert head["fastener"]["drive"] is None
        hexagon = detail[bolt["part"] + ".hex"]
        assert hexagon["lathe_segments"] == 6
        across = sqrt(3) * max(radius for _, radius in hexagon["lathe_profile_m"])
        assert across == pytest.approx(bolt["across_flats_m"])
        # WalkActor standing eye on the nearest straight PATHER approach.
        eye = [cover["position"][0], 1.65, cover["position"][2] + .65]
        assert dist(eye, bolt["position"]) < 1.65


@pytest.mark.parametrize("key,value", [("tool_drive", "phillips"), ("across_flats_m", .007)])
def test_mismatched_fastener_cannot_be_serviced_by_the_small_wrench(key, value):
    graph = compose([Placement("Cabinet", cabinet_shell(), MAP_POSITION)])
    bolt = next(n for n in graph["nodes"] if n.get("service_fastener"))
    bolt[key] = value
    with pytest.raises(ValueError, match="matching wrench"):
        cabinet_service_parts(graph, "Cabinet")


def test_unplaced_precision_revision_is_verified_against_the_fitted_cover():
    graph = compose([Placement("Cabinet", cabinet_shell(), MAP_POSITION)])
    kit = precision_tool_bag().build_graph()
    action, = kit["actions"]
    wrench, = (n for n in kit["nodes"] if n["identity"] == action["destination"])
    assert cabinet_service_parts(graph, "Cabinet", wrench=wrench)[-1]["tool_revision"] == wrench["fabrication_key"]
    with pytest.raises(ValueError, match="matching wrench"):
        cabinet_service_parts(graph, "Cabinet", wrench={**wrench, "fabrication_key": ""})


def test_object_library_and_narrator_use_the_fitted_lc_pair():
    server = map_server(video=False)
    _install_object_interface(server, library=False)
    graph = compose([Placement("Map server", server, (0, .2, 0)),
                     Placement("object-library", object_library(), (0, .5, 0))])
    interfaces = {node["pcb_machine"]["name"]: node for node in graph["nodes"]
                  if node.get("pcb_machine", {}).get("name") in {"object-library", "narrator"}}
    assert len(interfaces) == 2
    for node in interfaces.values():
        assert len(node["fabrication_key"]) == 64
        assert node["part_role"] == "circuit-board"
    library = pcb.machine_from_record(interfaces["object-library"]["pcb_machine"])
    store = library.chips()["interior_design"]
    assert store.source == "nodus.studio.interior_design"
    assert [p.name for p in store.pins] == ["class_changes", "changes", "instance_query", "instance_reply"]
    assert store.pin("instance_reply").signal == pcb.TENSOR_HANDLE
    harness = _object_links(graph).machine.build_graph()
    query, reply = (n["object_fifo"] for n in harness["nodes"] if n.get("object_fifo"))
    assert query["wire"] == "i64" and reply["wire"] == "abstract-tensor"
    assert query["from"].startswith("Map server/") and reply["from"].startswith("object-library/")
    plugs = [n["connected_to"] for n in harness["nodes"] if n.get("service_connector") == "lc-plug"]
    assert sorted(plugs) == sorted(link[end] for link in (query, reply) for end in ("from", "to"))
