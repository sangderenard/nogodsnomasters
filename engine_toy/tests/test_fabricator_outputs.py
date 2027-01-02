import board_layout as pcb_layout
import fab_kpath as kp
import fab_chips as chips
import network
import pytest
import rest_chip
from stock import collect_delivery, deliver_order
from fab_process import BenchPrinter, FabBus, Workpiece
from fab_support import output_bin
from fabricator import fabricator_rack
from server_os import Server


def test_placed_assembler_waits_for_its_firmware_reply():
    from assembler_job_io import pack_registers, receive_assembler_frame, unpack_registers
    from fab_firmware import assembler_firmware

    assembler = FabBus().assembler
    assembler.placed_firmware = True
    assembler.step(chips.PERIOD_S)
    frame = assembler.firmware_request
    ticket, *inputs = unpack_registers(receive_assembler_frame(frame))
    assert ticket and assembler.waiting_for_firmware
    assert unpack_registers(receive_assembler_frame(bytes(len(frame))))[0] == 0
    outputs = assembler_firmware(*inputs)
    stale, *_ = pack_registers(ticket - 1, *outputs)
    assembler.firmware_reply(stale)
    assembler.step(chips.PERIOD_S)
    assert assembler.beat == 0 and assembler.firmware_request == frame
    response, *_ = pack_registers(ticket, *outputs)
    assembler.firmware_reply(response)
    assembler.firmware_reply(response)
    assert assembler.beat == 1 and not assembler.waiting_for_firmware


def test_circuit_sketchbook_rotation_teaches_the_router_new_pad_positions():
    import numpy as np
    from workbench import circuit_editor,parse_circuit_draft

    source = circuit_editor()["source"]
    original,rate,inputs,outputs = parse_circuit_draft(source)
    rotated,*_ = parse_circuit_draft(source.replace('"1000" 25 12 0','"1000" 25 12 90'))
    assert rate == 48000 and inputs == {"vin":"IN"} and outputs == {"vout":"OUT"}
    assert pcb_layout._design_key(original,5) != pcb_layout._design_key(rotated,5)
    by_ref = {(ref,pad):(x,y) for ref,pad,x,y,*_ in pcb_layout.route(rotated).pads}
    np.testing.assert_allclose(by_ref["R1","1"],[25.,6.92])
    np.testing.assert_allclose(by_ref["R1","2"],[25.,17.08])
    with pytest.raises(ValueError,match="not a placed pad"):
        parse_circuit_draft(source.replace('pin "R1" "2"','pin "R1" "3"'))


def test_finished_boards_keep_distinct_custody_until_pickup():
    bus = FabBus()
    first = Workpiece("panel","/boards/panel",where="assembler",soldered=["P1"])
    second = Workpiece("panel","/boards/panel",where="assembler",soldered=["P1"])
    for board in (first,second):
        bus.assembler.board = board
        bus.finish_board(board)
    assert list(bus.finished_outputs) == [1,2]
    assert not bus.collect_output(1,lambda board: False)
    assert first.where == "done"
    carried = []
    assert bus.collect_output(2,lambda board: not carried.append(board))
    assert carried[0] is second
    assert second.where == "collected"
    assert not bus.collect_output(2,lambda board: True)
    assert bus.finished_outputs[1] is first
    assert any(part.attributes.get("fabricator_output") for part in output_bin().parts)


def test_blueprint_catalogue_reports_an_incomplete_stack_card(tmp_path):
    import json

    from blueprint_reference import write_library

    board = {"name": "stack-card", "chips": [], "ring_header": {"address": True, "data": True}}
    definition = {"name": "legacy-stack-card", "boards": [board]}
    cards = write_library({"nodes": [{"identity": "rack/legacy/stack-card", "placement": "legacy",
                                    "reference_position": [0., 0., 0.], "pcb_machine": definition}]}, tmp_path)
    circuit, = cards[0]["circuits"]
    assert json.loads((tmp_path / circuit["schema"]).read_text(encoding="utf-8")) == definition
    assert circuit["boards"][0]["layout_error"] == "PCB declaration missing 'traces'"
    assert circuit["schematic"] == ""
    assert [part["document"] for part in json.loads((tmp_path / "paper-catalogue.json").read_text(encoding="utf-8"))] == [
        "stud-wall-construction.svg"
    ]


def test_lab_vcr_installs_soldered_boards_and_reports_the_unfinished_stack():
    from numpy import asarray

    from house_compute import lab_vcr
    from light_table_scene import Placement, compose
    from office_store import prebuilt_dropin
    from pcb import placed_panel_controls
    from studio_property import _face_controls, _panel_role, build_engine_mesh_instances, fabricated_boards, machine_health

    fitted = prebuilt_dropin(lab_vcr())
    graph = compose([Placement("lab-vcr", fitted, (0., 0., 0.))])
    nodes = graph["nodes"]
    by_mesh_name = {"node_" + n["identity"].replace("/", "_").replace(".", "_"): n for n in nodes}
    control_meshes = {}
    for mesh in build_engine_mesh_instances(graph):
        node = by_mesh_name.get(mesh.name)
        if node and _panel_role(node):
            control_meshes[node["identity"]] = asarray(mesh.geometry[0]).reshape(-1, 3) @ mesh.frame + mesh.translation

    orphaned = []
    bindings = placed_panel_controls(nodes, orphaned=orphaned)
    faces = _face_controls(nodes, control_meshes, board_controls=bindings)
    health, = machine_health(nodes, faces, bindings, orphaned)
    assert health["findings"] == [{"part": "stack card", "issue": "Ring: stack card has no circuit declaration"}]
    assert {binding["pin"] for binding in bindings.values()} == {"codec", "record", "stop"}
    installed = {n["identity"]: n["identity"] for n in nodes if n.get("render_primitive", True)}
    records = fabricated_boards(nodes, [health], installed)
    assert records.keys() == {"lab-vcr/lab-vcr.main", "lab-vcr/lab-vcr.timing"}
    assert all(len(record["key"]) == 64 and record["soldered"] for record in records.values())
    assert all(record["inspection_passed"] is False for record in records.values())


def test_programmer_target_replays_keep_blank_ic_custody():
    rack = FabBus()
    programmer = rack.programmer
    blank = rack.stock.items["programmable-blank"]
    blank.count = 1
    programmer.reserve_target(41)
    programmer.reserve_target(41)
    assert blank.count == 0
    with pytest.raises(RuntimeError,match="No programmable blanks"):
        programmer.reserve_target(42)

    programmer.settle_target(41,False)
    programmer.settle_target(41,False)
    assert blank.count == 1
    with pytest.raises(ValueError,match="different outcome"):
        programmer.settle_target(41,True)

    programmer.reserve_target(42)
    programmer.settle_target(42,True)
    programmer.settle_target(42,True)
    assert blank.count == 0
    with pytest.raises(ValueError,match="already settled"):
        programmer.reserve_target(42)


@pytest.mark.parametrize("key",["knob","bracket"])
def test_prepared_print_feeds_the_bench_tray_without_crediting_rack_stock(key):
    from src.compiler.abstract_ui_tools import EntityInventory, InventoryItem

    identity = "clinical_lab/bench_printer"
    printer = BenchPrinter(identity=identity)
    rack = FabBus()
    rack_counts = {key:item.count for key,item in rack.stock.items.items()}
    assert key not in rack_counts
    tape = kp.Tape(("x","z","lift"),(0.,0.,0.))
    tape.move({"lift":.0002},.04,.3)
    tape.set_tool(mode=chips.PRINT_EXTRUDE,power=.5)
    for x,z in ((.01,0.),(.01,.008),(0.,.008),(0.,0.)):
        tape.move({"x":x,"z":z},.03,.3)
    tape.set_tool(mode=kp.TOOL_OFF,power=0.)
    tape.event(chips.PRINT_FINISHED)
    prepared = tape.pack()

    assert printer.start(key,1,17,prepared)
    assert printer.stock.items[key].count == 0
    assert not printer.start(key,1,17,prepared)
    printer.step(kp.duration(prepared)+.2)
    assert printer.stock.items[key].count == 1
    assert printer.stock.items["filament"].count == 250000-17
    assert {key:item.count for key,item in rack.stock.items.items()} == rack_counts
    carried = EntityInventory("repair-inventory","player")
    with pytest.raises(ValueError,match="printed part"):
        printer.pick_up("filament",1,carried)
    first = f"{identity}/pickup/1"
    occupied = carried.add(InventoryItem("incompatible",first,"Already inventoried"))
    with pytest.raises(ValueError,match="entity is already inventoried"):
        printer.pick_up(key,1,occupied)
    assert printer.stock.items[key].count == 1
    carried = printer.pick_up(key,1,carried)
    part = carried.item(f"held:{first}")
    assert part.entity == first and part.quantity == 1
    assert dict(part.properties)["stock_key"] == key
    with pytest.raises(ValueError,match="Only 0"):
        printer.pick_up(key,1,carried)
    assert printer.start(key,1,17,prepared)
    printer.power(False)
    printer.step(kp.duration(prepared)+.2)
    assert printer.stock.items[key].count == 0


def test_print_presets_share_the_placed_boards_filament_spool():
    import pcb

    from printed_parts import PARTS

    machine = chips.printer_machine(panel=True)
    pcb.check_python_chips(machine)
    knob,bracket = (PARTS[key].prepare() for key in chips.PRINT_JOBS)
    capacity = machine.chips()["jobmem"].settings["capacity_bytes"]
    assert knob[0].nbytes + bracket[0].nbytes <= capacity
    fields = {"motion.base":[0.,0.,0.],"motion.filament":knob[1]+bracket[1]-1}
    inputs = {"motion.tape":knob[0],"motion.next_tape":[0.],"motion.period_s":0.,
              "motion.consumption":[knob[1],bracket[1]]}
    fields["motion.start"] = 1
    pcb.tick(machine,fields,inputs,{})
    assert fields["motion.filament"] == bracket[1]-1
    assert fields["motion.phase"] == 1
    inputs["motion.period_s"] = kp.duration(knob[0])+.1
    pcb.tick(machine,fields,inputs,{})
    assert fields["motion.completed"] == [1.,0.]

    fields["motion.select"] = 1
    inputs["motion.period_s"] = 0.
    pcb.tick(machine,fields,inputs,{})
    assert fields["motion.recipe"] == 1
    inputs["motion.tape"] = bracket[0]
    fields["motion.start"] = 1
    pcb.tick(machine,fields,inputs,{})
    assert fields["motion.result"] == -1
    assert fields["motion.filament"] == bracket[1]-1


def test_routed_workbench_revisions_make_distinct_boards_on_the_same_rack():
    from src.compiler.abstract_ui_tools import EntityInventory, InventoryItem

    def design_board(second_position):
        return pcb_layout.Design("bench-divider",40.,36.,[
            pcb_layout.Component("R1",pcb_layout.axial(),"10k, 1%",(14.,10.),kind="resistor"),
            pcb_layout.Component("R2",pcb_layout.axial(),"22k",second_position,kind="resistor"),
            pcb_layout.Component("MH1",pcb_layout.mount_hole(),"M3",(32.,26.),kind="mount-hole"),
        ],{"tap":[("R1","2"),("R2","1")]})

    bus = FabBus()
    nodes = fabricator_rack(cabled=False).build_graph()["nodes"]
    from house_program import office_furnishings
    desk = next(p for p in office_furnishings(4.,0.,4.) if p.name == "desk").machine
    catalogue = next(p.attributes["office_parts_catalogue"] for p in desk.parts
                     if "office_parts_catalogue" in p.attributes)
    mail_tray = next(p for p in desk.parts if p.attributes.get("office_mail"))
    assert set(line["bin"] for line in catalogue.values()) <= {node.get("stock_location") for node in nodes}
    assert "knob" not in catalogue and "bracket" not in catalogue
    manifests = rest_chip.fabricator_manifests({
        machine: {"nodes":[node for node in nodes if node["identity"].startswith(machine+"/")]}
        for machine, _, _ in network.FABRICATOR
    })
    server = Server(manifests,bus)
    designs = [design_board((18.,20.)),design_board((19.,22.))]
    layouts = [pcb_layout.route(design) for design in designs]
    files = [pcb_layout.fabrication_files(layout) for layout in layouts]
    keys = [pcb_layout.fabrication_key(revision) for revision in files]
    assert keys[0] != keys[1]
    assert all("MH1" not in next(text for name,text in revision.items() if name.endswith("-pos.csv"))
               for revision in files)

    layouts[0].unrouted.append(("tap","R1.2"))
    initial_files = dict(server.store.files)
    with pytest.raises(ValueError, match="still unrouted"):
        server.fabricate(layouts[0])
    assert server.store.files == initial_files and not server.spooler.jobs
    layouts[0].unrouted.pop()
    resistor_reel = bus.stock.items["resistor-axial"]
    resistor_reel.count = 0
    developer = bus.stock.items["developer"]
    developer.count = 0
    assert any(node.get("stock_location") == developer.held for node in nodes)
    jobs = [server.fabricate(designs[0])[0],server.fabricate(layouts[1])[0]]
    for job, key, revision in zip(jobs,keys,files):
        assert job.steps[0].value == job.steps[1].value == f"/boards/{key}/bench-divider"
        assert all(server.store.get(f"{job.steps[0].value}/{name}") == content
                   for name,content in revision.items())
    layouts[0].design.components[1].at = (70.,70.)

    player = EntityInventory("inventory", "player")
    mail = EntityInventory(f"office/desk/{mail_tray.identity}", "office")
    mail = deliver_order(mail, "101", {"developer": 1, "resistor-axial": 4})
    developer_parcel, resistor_parcel = mail.items
    for _ in range(250):
        server.tick(15.)
        if bus.etcher.holding:
            break
    assert bus.etcher.holding == "load at etcher:developer"
    assert bus.etcher.board.stage == "exposed" and not bus.finished_outputs
    mail, player = collect_delivery(mail, player, developer_parcel.identity)
    with pytest.raises(ValueError, match="load at etcher:developer"):
        bus.load_delivery(player, developer_parcel.identity, "etcher:etchant")
    player = bus.load_delivery(player, developer_parcel.identity, developer.held)
    assert developer.count == 1 and not player.items

    for _ in range(250):
        server.tick(15.)
        if bus.assembler.holding:
            break
    assert bus.assembler.holding and not bus.finished_outputs
    parcel = resistor_parcel
    assert resistor_reel.count == 0
    with pytest.raises(KeyError):
        bus.load_delivery(player, parcel.identity, resistor_reel.held)
    mail, player = collect_delivery(mail, player, parcel.identity)
    assert not mail.items and resistor_reel.count == 0
    with pytest.raises(ValueError, match="load at reel:1"):
        bus.load_delivery(player, parcel.identity, "drawer:HEADER")
    knob = InventoryItem("knob", "bench_printer/pickup/1", "Printed knob",
                         properties=(("stock_key", "knob"),))
    with pytest.raises(ValueError, match="catalogue parcel"):
        bus.load_delivery(player.add(knob), knob.identity, "drawer:PRINTED")
    carried = bus.load_delivery(player, parcel.identity, resistor_reel.held)
    assert not carried.items and resistor_reel.count == 4
    with pytest.raises(ValueError, match="already loaded"):
        bus.load_delivery(player, parcel.identity, resistor_reel.held)

    for _ in range(450):
        server.tick(15.)
        if all(job.state in ("done","failed") for job in jobs):
            break

    assert [(job.state,job.log) for job in jobs] == [("done",[]),("done",[])]
    outputs = list(bus.finished_outputs.values())
    assert [part.fabrication_key for part in outputs] == keys
    assert all(set(part.soldered) == {"R1","R2"} for part in outputs)
    assert all((32.,26.) in part.holes for part in outputs)
    assert [bus.layout_for(part).design.components[1].at for part in outputs] == [(18.,20.),(19.,22.)]
    assert developer.count == 1
    assert resistor_reel.count == 0


def test_geometry_filter_order_queues_the_authored_front_and_main_boards(tmp_path):
    import json

    from server_os import PanelJobController
    from server_parts import export_panel_order_board
    from workbench import panel_orders_directory

    rack = fabricator_rack(cabled=False).build_graph()
    card = export_panel_order_board(rack["nodes"], tmp_path)
    manifests = json.loads((tmp_path / card["manifest"]).read_bytes())
    controller = PanelJobController(tmp_path, manifests)

    assert controller.submit("geometry-filter-los").startswith("2 PCB jobs queued")
    order, = panel_orders_directory(tmp_path).iterdir()
    saved = json.loads((order / "order.json").read_bytes())
    assert saved["machine"] == "geometry-filter-los"
    assert len(saved["boards"]) == 2
    assert any("geometry-filter-front" in board["name"] for board in saved["boards"])
    assert any("geometry-filter-main" in board["name"] for board in saved["boards"])
    assert (order / "sheet" / "jobs.json").is_file()
    assert controller.submit("geometry-filter-los").startswith("2 PCB jobs queued")
    assert len(controller.server.spooler.jobs) == 2
    jobs = controller.server.spooler.jobs
    for _ in range(10000):
        controller.server.tick()
        if all(job.state in {"done", "failed"} for job in jobs):
            break
    assert [job.state for job in jobs] == ["done", "done"], controller.status()
    assert controller.advance(0) == 2
    outputs = json.loads((order.parent.parent / "fabricator-outputs.json").read_bytes())
    assert {item["name"] for item in outputs["items"]} == {board["name"] for board in saved["boards"]}


def test_sketchbook_order_validates_both_boards_before_enqueuing(tmp_path):
    import json
    import numpy as np
    import pcb
    from server_parts import export_panel_order_board
    from vehicle_mesh import _node_solid_geometry
    from workbench import load_panel_draft, put_panel_order

    draft = tmp_path / "workbench/panel-drafts/tone-generator.json"
    draft.parent.mkdir(parents=True)
    draft.write_text(json.dumps({"machine":"tone-generator","moves_mm":{
        "tone-generator.knob_fine":[2,1],"tone-generator.ref_input":[2,1],
    }}),encoding="utf-8")
    rack = fabricator_rack(cabled=False).build_graph()
    compile_card = export_panel_order_board(rack["nodes"], tmp_path)
    manifests = json.loads((tmp_path / compile_card["manifest"]).read_bytes())
    order, count = put_panel_order(tmp_path,"tone-generator",manifests)
    assert count == 2
    assert put_panel_order(tmp_path,"tone-generator",manifests) == (order,count)

    sheet = order / "sheet"
    _,saved = load_panel_draft(order / "draft.json")
    jobs = json.loads((sheet / "jobs.json").read_bytes())
    assert [job["name"] for job in jobs] == ["front","rear"]
    cutter = chips.sheet_motion_machine("sheet-cutter",4,panel=True)
    for slot,(job,pattern) in enumerate(zip(jobs,(saved.patterns.front,saved.patterns.back),strict=True),1):
        assert (sheet / job["drawing"]).read_text(encoding="utf-8") == pattern.svg()
        assert job["material"] == pattern.material and job["thickness_m"] == pattern.thickness_m
        node, = json.loads((sheet / job["workpiece"]).read_bytes())["nodes"]
        assert node["material"] == pattern.material
        contours = np.asarray(node["panel_holes_m"][-len(pattern.drills):])
        np.testing.assert_allclose(contours.mean(axis=1)[:,:2],[hole.center_m for hole in pattern.drills],atol=1e-14)
        vertices,normals = _node_solid_geometry(node)
        assert len(vertices) == len(normals) and len(vertices) > 36
        spindle,laser = job["phases"]
        assert (spindle["name"],laser["name"]) == ("spindle","laser")
        inputs = {"motion.tape":np.fromfile(sheet / spindle["file"],dtype="<f8"),
                  "motion.next_tape":np.fromfile(sheet / laser["file"],dtype="<f8"),
                  "motion.available":[1.,1.,1.],"motion.period_s":0.}
        fields = {"motion.recipe":slot,"motion.base":spindle["origin"],"motion.start":1}
        pcb.tick(cutter,fields,inputs,{})
        assert fields["motion.phase"] == 1 and fields["motion.started"][slot] == 1.
        for phase,expected in ((spindle,2),(laser,0)):
            inputs["motion.period_s"] = phase["duration"]+.01
            pcb.tick(cutter,fields,inputs,{})
            assert fields["motion.phase"] == expected
        assert fields["motion.completed"][slot] == 1.

    original_sheet = sheet.rename(tmp_path / "old-sheet")
    assert put_panel_order(tmp_path,"tone-generator",manifests) == (order,count)
    assert (original_sheet / "jobs.json").read_bytes() == (sheet / "jobs.json").read_bytes()

    server = Server(manifests,FabBus(),workbench_disk=tmp_path)
    address = server.address("server")
    back_job = sorted((order/"jobs").glob("*.job"))[1]
    original = back_job.read_bytes()
    back_job.write_bytes(original+b"# edited\n")
    before = dict(server.store.files)
    with pytest.raises(ValueError,match="fabrication steps differ"):
        server.request(address,"PUT","/jobs/submit",{"board_order":order.name})
    assert server.store.files == before and not server.spooler.jobs
    back_job.write_bytes(original)
    assert server.request(address,"PUT","/jobs/submit",{"board_order":order.name}) == [1,2]
    assert server.request(address,"PUT","/jobs/submit",{"board_order":order.name}) == [1,2]
    assert [item["state"] for item in server.request(address,"GET","/jobs")] == ["queued","queued"]

    from sheet_metal import SheetMetalShop, SheetStock
    from src.compiler.abstract_ui_tools import EntityInventory
    from stock import Item, Stock

    stock = Stock()
    stock.add(Item("panel-aluminium","Aluminium panel sheet","cutter:sheet-rack",2))
    stock_spec = SheetStock(saved.patterns.front.material,saved.patterns.front.thickness_m,(.6,.6))
    shop = SheetMetalShop("lab/cutter",stock,{"panel-aluminium":stock_spec})
    carried = EntityInventory("inventory","player")

    saved_tape = sheet / "front-spindle.f64"
    original = saved_tape.read_bytes()
    saved_tape.write_bytes(original[:-8])
    with pytest.raises(ValueError,match="saved spindle tape differs"):
        shop.start_order_panel(order,"front","panel-aluminium")
    assert stock.items["panel-aluminium"].count == 2 and not shop.cutter.phase
    saved_tape.write_bytes(original)

    first = shop.start_order_panel(order,"front","panel-aluminium")
    with pytest.raises(RuntimeError,match="already has a job"):
        shop.start_order_panel(order,"rear","panel-aluminium")
    with pytest.raises(KeyError):
        shop.pick_up(first,carried)
    assert stock.items["panel-aluminium"].count == 1
    shop.step(1000.)
    carried = shop.pick_up(first,carried)
    first_panel = shop.workpiece(first)
    assert dict(carried.item(f"held:{first}").properties)["fabrication_key"] == first_panel.fabrication_key

    source = json.loads(draft.read_bytes())
    source["moves_mm"]["tone-generator.knob_fine"] = [3,2]
    draft.write_text(json.dumps(source),encoding="utf-8")
    next_order,_ = put_panel_order(tmp_path,"tone-generator",manifests)
    second = shop.start_order_panel(next_order,"front","panel-aluminium")
    assert stock.items["panel-aluminium"].count == 0
    shop.step(1000.)
    carried = shop.pick_up(second,carried)
    second_panel = shop.workpiece(second)
    assert second_panel.fabrication_key != first_panel.fabrication_key
    for piece,identity,order_dir in ((first_panel,first,order),(second_panel,second,next_order)):
        assert carried.item(f"held:{identity}").entity == identity
        cut_geometry, = json.loads((order_dir/"sheet/front.machine.json").read_bytes())["nodes"]
        for actual,expected in zip(piece.parts[0].attributes["panel_holes_m"],cut_geometry["panel_holes_m"],strict=True):
            np.testing.assert_array_equal(actual,expected)
