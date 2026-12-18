from crt_bench import cabinet_bench, racked_bench
from rack_network import cabling, patch_panel
from server_parts import server, switch
from studio_property import _inventory_parts


def test_rack_service_uses_the_mounted_units_and_shared_cable_ends():
    rack = racked_bench(
        "inventory-rack", "Inventory rack", "", 10,
        [[("switch", switch())], [("patch", patch_panel())], [("server", server())]], [],
        rack_style="open", extras=lambda doc: cabling(doc, plan=[("server","eth0",10)]),
    )
    nodes = {node["identity"]:node for node in rack.build_graph()["nodes"]}
    parts = {part["part"]:part for part in _inventory_parts(nodes)}
    units = {name.split("/",1)[0]:part for name,part in parts.items() if part.get("chassis")}
    assert set(units) == {"patch","server","switch","mau"}     # the rows, and the 8228 every rack is topped by

    shared = set(units["server"]["release"]) & set(units["patch"]["release"])
    lead, = (parts[name] for name in shared if parts[name]["label"] == "Ethernet cable")
    assert len(lead["grips"]) == 1
    assert any(name.endswith(".jacket_0") for name in lead["members"])
    assert not set(lead["members"]) & set(units["server"]["members"])

    for unit in units.values():
        assert any(parts[name]["label"] == "Rack screw" for name in unit["release"])
    covers = {part["bench_parent"]:part for part in parts.values() if part.get("cover")}
    assert covers[units["server"]["part"]]["release"]
    assert covers[units["switch"]["part"]]["release"]
    assert units["patch"]["part"] not in covers


def test_tone_cabinet_exports_independent_panel_pcb_seats():
    from back_panel import panel_layout
    from board_layout import fabrication_files, fabrication_key
    from tone_generator_parts import tone_generator

    rack = cabinet_bench(cabled=False,speakers=False,binder=False,live_lcd=True)
    nodes = {node["identity"]:node for node in rack.build_graph()["nodes"]}
    boards = [part for part in _inventory_parts(nodes)
              if part.get("machine_owner") == "tone_ch1" and part.get("panel_cover")]
    front,rear = sorted(boards,key=lambda part:part["rear_board"])
    assert front["label"] == "Front PCB" and rear["label"] == "Rear PCB"
    assert front["bench_parent"] == rear["bench_parent"] and front["panel_cover"] == rear["panel_cover"]
    assert set(front["members"]).isdisjoint(rear["members"])
    assert front["fabrication_key"] != rear["fabrication_key"]
    _,(layout,*_) = panel_layout(tone_generator({},live_lcd=True))
    assert not layout.unrouted
    assert rear["fabrication_key"] == fabrication_key(fabrication_files(layout))


def test_cut_panels_and_routed_boards_share_the_cabinet_mount(tmp_path):
    import json

    import numpy as np
    from board_layout import fabrication_files, fabrication_key
    from light_table_scene import Placement, compose, yaw
    from sheet_metal_parts import cutting_station, panel_cuts
    from studio_property import _add_revised_panel_seats, _workpiece_inventory
    from vehicle_mesh import _node_solid_geometry
    from workbench import load_panel_draft, panel_editor

    source = tmp_path / "rear-panel.json"
    source.write_text(json.dumps({"machine":"tone-generator","moves_mm":{
        "tone-generator.ref_input":[3,1],"tone-generator.knob_fine":[1,2]}}),
                      encoding="utf-8")
    label,draft = load_panel_draft(source)
    editor = panel_editor(draft)
    for drawing,pattern in zip(editor["faces"],(draft.patterns.front,draft.patterns.back),strict=True):
        fittings = {item["id"]:item for item in drawing["fittings"]}
        assert fittings and drawing["outline"] == [[x*1000,y*1000] for x,y in pattern.outline_m]
        for hole in pattern.drills:
            if hole.source in fittings:
                edited = np.asarray(fittings[hole.source]["center"])+editor["offsets"].get(hole.source,(0,0))
                np.testing.assert_allclose(edited,np.asarray(hole.center_m)*1000)
    cuts = tuple(panel_cuts(draft.patterns,label))
    graph = compose([Placement("rack",cabinet_bench(cabled=False,speakers=False,binder=False,live_lcd=True),
                               (1.,0.,2.),yaw(np.pi/2)),
                     Placement("cutter",cutting_station(cuts),(0.,0.,0.))])
    nodes = {node["identity"]:node for node in graph["nodes"]}
    inventory = _inventory_parts(nodes)+_workpiece_inventory(nodes)
    mounted_boards = {}
    for cut in cuts:
        _add_revised_panel_seats(graph,nodes,inventory,draft,cut,mounted_boards)
    parts = {part["part"]:part for part in inventory}
    placed = {node["identity"]:node for node in graph["nodes"]}
    pcb = parts["rack/tone_ch1/tone-generator.back_board"]
    plate = parts[pcb["pcb_plate"]]
    blank = parts[plate["mount_variant"]["plate"]]
    assert blank["output_recipe"] == "rear" and plate["plate_mount"]
    assert plate["bench_parent"] == pcb["bench_parent"] and plate["panel_cover"] == pcb["panel_cover"]
    assert pcb["mount_variant"]["plate"] == blank["part"]
    revision = fabrication_key(fabrication_files(draft.rear_board))
    assert pcb["mount_variant"]["key"] == revision != pcb["fabrication_key"]
    assert any(placed[name].get("fabrication_key") == revision for name in pcb["mount_variant"]["members"])
    [mesh] = plate["mount_variant"]["members"]
    np.testing.assert_allclose(placed[mesh]["reference_position"],nodes[plate["part"]]["reference_position"])
    fitting = next(part for part in plate["fittings"] if part["name"].endswith(".ref_input"))
    assert fitting["members"] == ["rack/tone_ch1/tone-generator.ref_input"]
    np.testing.assert_allclose(fitting["offset"],[0.,.001,-.003],atol=1e-12)

    pcb = parts["rack/tone_ch1/tone-generator.front_board_1"]
    front = parts[pcb["pcb_plate"]]
    front_blank = parts[front["mount_variant"]["plate"]]
    assert front_blank["output_recipe"] == "front"
    assert pcb["mount_variant"]["plate"] == front_blank["part"]
    assert pcb["mount_variant"]["key"] == fabrication_key(fabrication_files(draft.front_boards[0]))
    ears = [placed[name] for name in front["mount_variant"]["members"] if placed[name].get("part_role") == "rack-bracket"]
    assert len(ears) == 2
    for ear in ears:
        assert len(ear["sheet_bores_m"]) == 2
        vertices,normals = _node_solid_geometry(ear)
        assert vertices.size and np.isfinite(vertices).all() and np.isfinite(normals).all()
    knob = next(part for part in front["fittings"] if part["name"].endswith(".knob_fine"))
    assert {"knob_fine","scale_fine","pointer_fine"} <= {name.rsplit(".",1)[-1] for name in knob["members"]}
    np.testing.assert_allclose(knob["offset"],[0.,.002,-.001],atol=1e-12)
    [surface] = [buffers for members,buffers,_,_ in mounted_boards.values()
                 if members == pcb["mount_variant"]["members"]]
    assert len(surface) > 1
    for low,high in surface.values():
        for vertices,normals in (low,high):
            assert vertices.shape == normals.shape and len(vertices)%3 == 0
            assert np.isfinite(vertices).all() and np.isfinite(normals).all()


def test_rear_harness_preserves_custody_and_moves_either_end_of_one_coax():
    import numpy as np

    from light_table_scene import Placement, compose, yaw
    from crt_bench import route_rear_patch
    from studio_property import _inventory_parts, cable_grip
    from tone_generator_parts import tone_generator
    from workbench import panel_draft

    machine = tone_generator({})
    draft = panel_draft(machine,k_factor=.4,return_radius_m=.0004,moves_mm={
        "tone-generator.ref_output":[1.,-2.],"tone-generator.ref_input":[-2.,1.],
    })
    rack = racked_bench("reference","Reference rack","",12,
        [[("tone_ch1",machine)],[("tone_ch2",tone_generator({}))]],
        [("reference","tone_ch1/tone-generator.ref_output.centre","tone_ch2/tone-generator.ref_input.centre",.6)],
        rack_style="open",binder=False,rear_draft=draft)
    graph = compose([Placement("rack",rack,(1.,0.,2.),yaw(np.pi/2))])
    nodes = {node["identity"]:node for node in graph["nodes"]}
    lead, = (part for part in _inventory_parts(nodes) if part.get("harness_variants"))
    assert lead["part"] == "rack/reference/reference.plug_a"
    routes = {frozenset(route["revised"]):route for route in lead["harness_variants"]}
    source,load = (f"rack/{channel}/tone-generator.back_panel" for channel in ("tone_ch1","tone_ch2"))
    assert set(routes) == {frozenset({source}),frozenset({load}),frozenset({source,load})}
    grips = [lead["position"],lead["grips"][0]["position"]]
    shifts = {source:[0.,-.002,-.001],load:[0.,.001,.002]}
    next_moves = {"tone-generator.ref_output":[2.,-1.],"tone-generator.ref_input":[-3.,2.]}
    next_shifts = {source:[0.,-.001,-.002],load:[0.,.002,.003]}
    for active,route in routes.items():
        for index,plate in enumerate((source,load)):
            offset = np.asarray(route["grips"][index]["position"])-grips[index]
            np.testing.assert_allclose(offset,shifts[plate] if plate in active else [0.,0.,0.],atol=1e-12)
        assert any(nodes[name].get("part_role") == "cable-jacket" for name in route["members"])
        [recipe] = [nodes[name]["rear_harness"]["recipe"] for name in route["members"]
                    if "recipe" in nodes[name]["rear_harness"]]
        rebuilt = route_rear_patch(recipe,next_moves)
        np.testing.assert_allclose(rebuilt.lines[0].attributes["cable_length_m"],recipe["options"]["length"],
                                   rtol=0,atol=1e-12)
        rebuilt.lines.clear()
        mounted = compose([Placement("same_lead",rebuilt,tuple(recipe["origin"]),np.asarray(recipe["axes"]).T)])
        moved_grips = [cable_grip(node) for node in mounted["nodes"] if node.get("connected_to")]
        assert len(moved_grips) == 2
        for index,plate in enumerate((source,load)):
            offset = np.asarray(moved_grips[index]["position"])-grips[index]
            np.testing.assert_allclose(offset,next_shifts[plate] if plate in active else [0.,0.,0.],atol=1e-12)
    assert [edge["identity"] for edge in graph["edges"] if "reference.run" in edge["identity"]] == [
        "rack/reference/reference.run"]
