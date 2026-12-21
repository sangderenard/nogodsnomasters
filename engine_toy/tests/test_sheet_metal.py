import json

import numpy as np
import pytest

import fab_kpath
import lab_instrument as lab
import sheet_metal as sheet
from tone_generator_parts import tone_generator
from vehicle_mesh import _node_solid_geometry


VENT = sheet.Vent("top", (.065,.080), (.04,.012))


def test_panel_motion_boards_fit_their_own_clock():
    import board_from_pcb
    import fab_chips

    for machine in (fab_chips.sheet_motion_machine("sheet-cutter",4,panel=True),
                    fab_chips.sheet_motion_machine("sheet-brake",5,panel=True),
                    fab_chips.printer_machine(panel=True,networked=True)):
        board = board_from_pcb.design(machine, "motion")
        clocks = [(c.ref, c.value) for c in board.components if c.kind == "crystal"]
        assert clocks == [("Y1", "16 MHz")], machine.name


@pytest.mark.parametrize("style,returns", [("full",3),("slim",4),("lip",3),("bezel",0)])
def test_case_patterns_follow_selected_back_and_separate_rack_ears(style, returns):
    machine = tone_generator({})
    lab.set_back(machine,style)
    patterns = sheet.case_patterns(machine,k_factor=.4,return_radius_m=.0004,vents=[VENT])
    assert len(patterns.cover.bends) == 2+returns
    for tab in patterns.cover_returns:
        assert (tab.a-tab.relief,tab.tangent) in patterns.cover.outline_m
        assert (tab.b+tab.relief,tab.tangent) in patterns.cover.outline_m
    assert len(patterns.cover.cutouts_m) == 1
    assert (patterns.bottom.material,patterns.front.material,patterns.back.material) == ("aluminium",)*3
    assert len(patterns.rack_brackets) == 2
    assert all(len(bracket.drills) == 2 for bracket in patterns.rack_brackets)


def test_kpath_blank_forms_into_a_cover_with_a_real_vent():
    machine = tone_generator({})
    patterns = sheet.case_patterns(machine,k_factor=.4,return_radius_m=.0004,vents=[VENT])
    stock = dict(stock_size_m=(.6,.6),stock_material="steel-plate",stock_thickness_m=lab.SHEET,
                 speed=.03,acceleration=.12,power=.5)
    tape = sheet.laser_tape(patterns.cover,**stock)
    _, _, _, _, channels = fab_kpath.unpack(tape)
    assert channels["sync_id"][-1] == 1
    assert set(channels["tool_mode"]) == {fab_kpath.TOOL_OFF,3}
    blank = sheet.cut_sheet(patterns.cover,**stock)
    lab.set_back(machine,"bezel")
    (cover,*returns) = sheet.bent_cover(patterns,blank)
    assert len(returns) == 3
    vent,*reliefs = cover.attributes["sheet_windows_m"]
    assert vent == list(patterns.cover_windows_m[0])
    assert len(reliefs) == len(returns)
    rear = -cover.attributes["sheet_half_length_m"]
    radius = .0004+lab.SHEET
    for part in returns:
        assert part.attributes["shape"] == "folded-sheet"
        arc = np.array(part.attributes["sheet_path_m"][:7])
        np.testing.assert_allclose(np.linalg.norm(arc-[0.,radius],axis=1),radius)
    for segment,a,b,start,end in reliefs:
        assert 0. <= a < b
        assert start == rear
        assert end == pytest.approx(rear+radius)
    node = {**cover.attributes, "reference_position": cover.position}
    vertices,_ = _node_solid_geometry(node)
    triangles = vertices.reshape(-1,3,3)
    segment,a,b,z0,z1 = patterns.cover_windows_m[0]
    first,last = np.array(cover.attributes["sheet_path_m"][segment:segment+2])
    along = (last-first)/np.linalg.norm(last-first)
    hole = first + along*(a+b)*.5
    target = np.array((hole[0]+cover.position[0],(z0+z1)*.5+cover.position[2]))
    top = hole[1]+cover.position[1]
    triangles = triangles[np.all(np.isclose(triangles[:,:,1],top),axis=1)]

    def intersects(point):
        uv = triangles[:,:,[0,2]]
        delta = np.roll(uv,-1,axis=1)-uv
        side = delta[:,:,0]*(point[1]-uv[:,:,1])-delta[:,:,1]*(point[0]-uv[:,:,0])
        return np.any(np.all(side >= -1e-12,axis=1) | np.all(side <= 1e-12,axis=1))

    assert not intersects(target)
    assert intersects(target+[.0,.025])

    segment,a,b,_,_ = reliefs[0]
    first,last = np.array(cover.attributes["sheet_path_m"][segment:segment+2])
    along = (last-first)/np.linalg.norm(last-first)
    midpoint = first+along*(a+b)*.5
    rear_faces = vertices.reshape(-1,3,3)
    rear_faces = rear_faces[np.all(np.isclose(rear_faces[:,:,2],cover.position[2]+rear),axis=1)]
    face_positions = (rear_faces[:,:,:2]-np.array(cover.position[:2])-midpoint)@along
    assert not np.any((face_positions.min(axis=1) < 0) & (face_positions.max(axis=1) > 0))


def test_a_laser_job_rejects_the_wrong_stock_and_a_vent_on_a_fold():
    machine = tone_generator({})
    with pytest.raises(ValueError,match="vent overlaps a bend"):
        sheet.case_patterns(machine,k_factor=.4,return_radius_m=.0004,
                            vents=[sheet.Vent("top",(.002,.080),(.04,.012))])
    pattern = sheet.case_patterns(machine,k_factor=.4,return_radius_m=.0004).cover
    with pytest.raises(ValueError,match="larger than the stock"):
        sheet.laser_tape(pattern,stock_size_m=(.01,.01),stock_material="steel-plate",
                         stock_thickness_m=lab.SHEET,speed=.03,acceleration=.12,power=.5)


def test_cnc_drills_bevels_and_rigid_taps_the_clamped_blank():
    from dataclasses import replace

    machine = tone_generator({})
    patterns = sheet.case_patterns(machine,k_factor=.4,return_radius_m=.0004)
    hole = sheet.Drill((.02,.02),.0025,"bench pilot")
    pattern = replace(patterns.cover,drills=(hole,))
    passes = (
        sheet.SpindlePass(0,1,"drill",.002,.004),
        sheet.SpindlePass(0,2,"bevel",.00025,.003),
        sheet.SpindlePass(0,3,"tap",.002,.002,thread="M3"),
    )
    clearance = .005
    tape = sheet.spindle_tape(pattern,passes,clearance_m=clearance,acceleration=.12,power=.5)
    _, _, _, deltas, channels = fab_kpath.unpack(tape)
    assert set(channels["tool_mode"]) == {fab_kpath.TOOL_OFF,fab_kpath.TOOL_SPINDLE}
    down = np.cumsum(deltas[2])-clearance
    turns = np.cumsum(deltas[3])
    synchronized = deltas[3] != 0
    np.testing.assert_allclose(deltas[2][synchronized],deltas[3][synchronized]*.0005)
    assert set(channels["tool_id"][synchronized]) == {3}
    assert down.max() == pytest.approx(.002)
    assert down[-1] == pytest.approx(-clearance)
    assert turns.max() == pytest.approx(4.)
    assert turns[-1] == pytest.approx(0.)
    assert np.all(down[(deltas[0] != 0) | (deltas[1] != 0)] < 0)
    stock = dict(stock_size_m=(.6,.6),stock_material="steel-plate",stock_thickness_m=lab.SHEET,
                 speed=.03,acceleration=.12,power=.5)
    blank = sheet.cut_sheet(pattern,spindle_passes=passes,**stock)
    assert blank.spindle_passes == passes
    assert blank.cycle_s == pytest.approx(fab_kpath.duration(tape)+
                                         fab_kpath.duration(sheet.laser_tape(pattern,**stock)))
    with pytest.raises(ValueError,match="Drill the pilot"):
        sheet.spindle_tape(pattern,passes[1:],clearance_m=clearance,acceleration=.12,power=.5)


def test_stock_becomes_a_drilled_cover_with_the_same_mesh_in_living_map_inventory():
    from stock import Item, Stock
    from src.compiler.abstract_ui_tools import EntityInventory, InventoryItem

    patterns = sheet.case_patterns(tone_generator({}),k_factor=.4,return_radius_m=.0024,vents=[VENT])
    stock = Stock()
    stock.add(Item("case-steel","Case sheet steel","cutter:sheet-rack",1))
    stock.add(Item("wrong-steel","Thick sheet steel","cutter:sheet-rack",1))
    shop = sheet.SheetMetalShop("lab/shop",stock,{
        "case-steel":sheet.SheetStock("steel-plate",lab.SHEET,(.6,.6)),
        "wrong-steel":sheet.SheetStock("steel-plate",lab.SHEET*2,(.6,.6)),
    })
    passes = tuple(sheet.SpindlePass(i,1,"drill",.002,.004) for i in range(len(patterns.cover.drills)))
    passes += (sheet.SpindlePass(0,2,"bevel",.00025,.003),)
    cutter = dict(speed=.03,acceleration=.12,power=.5)
    brake = dict(feed_m_s=.03,accel_m_s2=.12,angular_rad_s=.5,angular_accel_rad_s2=2.)
    carried = EntityInventory("repair-inventory","player")
    with pytest.raises(ValueError,match="needs a through drill"):
        shop.cut_cover(patterns,"case-steel",spindle_passes=(),**cutter)
    with pytest.raises(ValueError,match="Stock or laser parameters"):
        shop.cut_cover(patterns,"wrong-steel",spindle_passes=passes,**cutter)
    assert stock.items["case-steel"].count == stock.items["wrong-steel"].count == 1
    capacity = shop.cutter.memory.capacity
    shop.cutter.memory.capacity = 1
    with pytest.raises(MemoryError):
        shop.start_cut(patterns,"case-steel",spindle_passes=passes,**cutter)
    assert shop.cutter.memory.used() == 0 and stock.items["case-steel"].count == 1
    shop.cutter.memory.capacity = capacity

    identity = shop.start_cut(patterns,"case-steel",spindle_passes=passes,**cutter)
    assert stock.items["case-steel"].count == 0
    assert shop.cutter.phase == "spindle" and shop.cutter.memory.used() > 0
    with pytest.raises(RuntimeError,match="cutter already has a job"):
        shop.start_cut(patterns,"case-steel",spindle_passes=passes,**cutter)
    with pytest.raises(KeyError):
        shop.start_form(identity,**brake)
    shop.step(.25)
    position = shop.cutter.fields["motion.pos"]
    shop.cutter.hold = True
    shop.step(100.)
    assert shop.cutter.fields["motion.pos"] == position
    shop.cutter.hold = False
    spindle = sheet.spindle_tape(patterns.cover,passes,clearance_m=.005,acceleration=.12,power=.5)
    shop.step(fab_kpath.duration(spindle))
    assert shop.cutter.phase == "laser"
    assert shop.cutter.fields["motion.pos"][2:] == pytest.approx([-.005,0.])
    with pytest.raises(KeyError):
        shop.start_form(identity,**brake)
    laser = sheet.laser_tape(patterns.cover,stock_size_m=(.6,.6),stock_material="steel-plate",
                             stock_thickness_m=lab.SHEET,**cutter)
    shop.step(fab_kpath.duration(laser))
    assert not shop.cutter.phase and shop.cutter.memory.used() == 0
    with pytest.raises(KeyError):
        shop.pick_up(identity,carried)
    tape = sheet.brake_tape(patterns.cover,**brake)
    _,_,_,deltas,channels = fab_kpath.unpack(tape)
    states = np.cumsum(deltas,axis=1)
    assert states[4].max() == pytest.approx(np.pi/2)
    assert states[4,-1] == pytest.approx(0.) and states[3,-1] == pytest.approx(0.)
    assert channels["sync_id"][-1] == 1
    shop.start_form(identity,**brake)
    shop.step(fab_kpath.duration(tape)/2)
    assert shop.brake.phase == "fold" and shop.brake.memory.used() > 0
    with pytest.raises(KeyError):
        shop.pick_up(identity,carried)
    shop.step(fab_kpath.duration(tape)/2)
    assert not shop.brake.phase and shop.brake.memory.used() == 0
    cover = shop.workpiece(identity)
    assert cover.bending_s == pytest.approx(fab_kpath.duration(tape))
    assert sum(len(part.attributes.get("sheet_bores_m",())) for part in cover.parts) == len(patterns.cover.drills)
    flange = next(part for part in cover.parts if any(hole[-1] for hole in part.attributes.get("sheet_bores_m",())))
    props = flange.attributes
    segment,x,z,r,bevel = props["sheet_bores_m"][0]
    assert bevel == pytest.approx(.00025)
    vertices,_ = _node_solid_geometry({**props,"reference_position":flange.position})
    u,v,axis = (np.asarray(props[field]) for field in ("sheet_u","sheet_v","sheet_axis"))
    a,b = np.asarray(props["sheet_path_m"][segment:segment+2])
    along_uv = (b-a)/np.linalg.norm(b-a)
    along = along_uv[0]*u + along_uv[1]*v
    normal = np.cross(along,axis)
    centre = np.asarray(flange.position) + a[0]*u+a[1]*v+x*along+z*axis
    triangles = vertices.reshape(-1,3,3)-centre
    outer = triangles[np.all(np.abs(triangles@normal) < 1e-10,axis=1)]
    uv = np.stack((outer@along,outer@axis),axis=-1)
    edges = np.roll(uv,-1,axis=1)-uv

    def covers(point):
        delta = point-uv
        sides = edges[:,:,0]*delta[:,:,1]-edges[:,:,1]*delta[:,:,0]
        return np.any(np.all(sides >= -1e-14,axis=1) | np.all(sides <= 1e-14,axis=1))

    assert not covers([0.,0.])
    assert not covers([0.,r+bevel*.5])
    assert covers([0.,r+bevel+.0005])
    occupied = carried.add(InventoryItem("incompatible",identity,"Already inventoried"))
    with pytest.raises(ValueError,match="entity is already inventoried"):
        shop.pick_up(identity,occupied)
    carried = shop.pick_up(identity,carried)
    assert carried.item(f"held:{identity}").entity == identity
    assert shop.workpiece(identity) is cover
    assert all(part.identity.startswith(f"{identity}/") for part in cover.parts)
    with pytest.raises(KeyError):
        shop.pick_up(identity,carried)


def test_brake_cracks_tight_bends_and_releases_the_cut_fragments():
    from material_physics import bend_crack_probability, bend_ductility
    from sheet_metal_parts import _tone_cover_recipe
    from stock import Item, Stock
    from src.compiler.abstract_ui_tools import EntityInventory

    patterns,passes,spec,cutting,folding = _tone_cover_recipe()
    elongation,_ = bend_ductility(spec.material)
    nominal_radius = spec.thickness_m * (1 / elongation - 1) / 2
    assert bend_crack_probability(spec.material,spec.thickness_m,nominal_radius) == pytest.approx(.5)
    assert bend_crack_probability(spec.material,spec.thickness_m,.003) == 0
    assert bend_crack_probability(spec.material,spec.thickness_m,.0004) == 1
    assert bend_crack_probability("aluminium",spec.thickness_m,.003) > 0

    stock = Stock()
    stock.add(Item("case-steel","Case sheet steel","cutter:sheet-rack",1))
    shop = sheet.SheetMetalShop("lab/shop",stock,{"case-steel":spec})
    identity = shop.cut_cover(patterns,"case-steel",spindle_passes=passes,**cutting)
    defect = shop.form_cover(identity,**folding)
    assert defect.cracked_bends == (2,3,4)
    assert len(defect.parts) == 4
    assert all(part.part_role == "cracked-sheet" for part in defect.parts)
    for part in defect.parts:
        vertices,_ = _node_solid_geometry({**part.attributes,"reference_position":part.position})
        assert len(vertices) > 0
    assert sum(len(part.attributes["panel_holes_m"]) for part in defect.parts) == len(patterns.cover.drills)+1
    drill_passes = tuple(cut for cut in passes if cut.operation == "drill")
    unbroken = sheet._panel_part("blank",sheet.CutSheet(patterns.cover,0.,drill_passes))
    assert sum(part.mass_kg for part in defect.parts) == pytest.approx(unbroken.mass_kg)
    item = shop.pick_up(identity,EntityInventory("repair-inventory","player")).item(f"held:{identity}")
    assert dict(item.properties)["defect"] == "cracked-bends:3,4,5"
    assert item.entity == identity
    assert stock.items["case-steel"].count == 0


@pytest.mark.parametrize("face",["front","back"])
def test_cut_panel_retains_its_openings_and_identity_in_inventory(face):
    from stock import Item, Stock
    from src.compiler.abstract_ui_tools import EntityInventory

    patterns = sheet.case_patterns(tone_generator({}),k_factor=.4,return_radius_m=.0004)
    pattern = getattr(patterns,face)
    stock = Stock()
    stock.add(Item("panel","Aluminium panel stock","cutter:sheet-rack",1))
    shop = sheet.SheetMetalShop("lab/shop",stock,{
        "panel":sheet.SheetStock(pattern.material,pattern.thickness_m,(.6,.6))})
    bits = {size:i+1 for i,size in enumerate(sorted({hole.diameter_m for hole in pattern.drills}))}
    passes = tuple(sheet.SpindlePass(i,bits[hole.diameter_m],"drill",pattern.thickness_m+.0005,.004)
                   for i,hole in enumerate(pattern.drills))
    carried = EntityInventory("repair-inventory","player")
    identity = shop.start_panel(pattern,"panel",spindle_passes=passes,speed=.03,acceleration=.12,power=.5)
    assert stock.items["panel"].count == 0
    with pytest.raises(KeyError):
        shop.pick_up(identity,carried)
    shop.step(3600.)
    assert not shop.brake.phase
    panel = shop.workpiece(identity)
    [part] = panel.parts
    solid,normals = _node_solid_geometry({**part.attributes,"reference_position":part.position})
    assert np.isfinite(solid).all() and np.isfinite(normals).all()
    assert np.ptp(solid[:,2]) == pytest.approx(pattern.thickness_m)
    triangles = solid.reshape(-1,3,3)
    cap = triangles[np.all(np.isclose(triangles[:,:,2],pattern.thickness_m*.5),axis=1)][:,:,:2]
    area = np.abs(np.cross(np.pad(cap[:,1]-cap[:,0],((0,0),(0,1))),
                           np.pad(cap[:,2]-cap[:,0],((0,0),(0,1))))[:,2]).sum()*.5

    def polygon_area(loop):
        x,y,_ = np.asarray(loop).T
        return abs(x @ np.roll(y,-1) - y @ np.roll(x,-1))*.5

    holes = part.attributes["panel_holes_m"]
    expected = polygon_area(part.attributes["panel_corners_m"])-sum(map(polygon_area,holes))
    assert area == pytest.approx(expected,abs=1e-12)
    edges = np.roll(cap,-1,axis=1)-cap
    for hole in holes:
        offsets = np.asarray(hole).mean(axis=0)[:2]-cap
        sides = edges[:,:,0]*offsets[:,:,1]-edges[:,:,1]*offsets[:,:,0]
        assert not np.any(np.all(sides > 1e-13,axis=1) | np.all(sides < -1e-13,axis=1))

    from light_table_parts import _machine
    from light_table_scene import Placement, compose, yaw

    display = _machine("panel-display","Cut panel","Finished stock from the cutter.")
    display.parts.append(part)
    rotation = yaw(np.pi/3)
    placed = next(node for node in compose([Placement("finished",display,(2.,1.,3.),rotation)])["nodes"]
                  if node.get("part_role") == "cut-panel")
    for original,moved in zip(holes,placed["panel_holes_m"],strict=True):
        np.testing.assert_allclose(moved,np.asarray(original) @ np.asarray(rotation).T,atol=1e-14)

    carried = shop.pick_up(identity,carried)
    assert carried.item(f"held:{identity}").entity == identity
    assert shop.workpiece(identity).parts[0] is part
    with pytest.raises(KeyError):
        shop.pick_up(identity,carried)


def test_brake_output_connects_the_placed_tray_to_the_actual_cover_parts(tmp_path):
    from light_table_scene import Placement, compose, yaw
    from sheet_metal_parts import brake_station, cutting_station, export_motion_boards, tone_cover_for_pickup
    from studio_property import _cover_inventory, _workpiece_inventory
    from vehicle_mesh import _node_solid_geometry

    cover = tone_cover_for_pickup()
    graph = compose([Placement("brake",brake_station(cover),(2.,0.,3.),yaw(np.pi)),
                     Placement("cutter",cutting_station(),(1.,0.,3.),yaw(np.pi)),
                     Placement("rack",tone_generator({}),(4.,1.,2.),yaw(np.pi/2)),
                     Placement("other",tone_generator({}),(5.,1.,2.),yaw(np.pi/2))])
    nodes = {node["identity"]:node for node in graph["nodes"]}
    inventory = _workpiece_inventory(nodes)
    panels = [item for item in inventory if item.get("output_recipe") in ("front","rear")]
    assert len(panels)==2 and panels[0]["position"]!=panels[1]["position"]
    for panel in panels:
        [member] = panel["members"]
        points,_ = _node_solid_geometry(nodes[member])
        low,high = points.min(axis=0),points.max(axis=0)
        np.testing.assert_allclose(panel["position"],[(low[0]+high[0])*.5,high[1],(low[2]+high[2])*.5],atol=1e-12)
    pickup = next(item for item in inventory if item["label"] == "Sheet brake pickup")
    piece = next(item for item in inventory if item.get("output_recipe") == "fold")
    broken = [item for item in inventory if item.get("output_recipe","").startswith("fold/crack-3-4-5/")]
    assert len(broken) == 4
    assert len({part["fabrication_key"] for part in broken}) == 4
    assert len({tuple(part["position"]) for part in broken}) == 4
    for item in broken:
        assert item["pickup_bin"] == pickup["part"] and "formed_wrapper" not in item
        assert item["fabrication_key"] != piece["fabrication_key"]
        [name] = item["members"]
        vertices,_ = _node_solid_geometry(nodes[name])
        np.testing.assert_allclose(item["position"], (.5*(vertices.min(axis=0)+vertices.max(axis=0))+
                                   [0,cover.blank.pattern.thickness_m*.5,0]),atol=1e-12)
    assert pickup["label"] == "Sheet brake pickup"
    assert pickup["output_bin"] and piece["pickup_bin"] == pickup["part"]
    assert piece["workpiece"] and piece["part"] == f"brake/{cover.identity}"
    assert len(piece["members"]) == 4
    assert sum(len(nodes[name].get("sheet_bores_m",())) for name in piece["members"]) == 9
    assert pickup["normal"][2] == pytest.approx(-1.)
    seat = {"part":"rack/tone-generator.wrapper","cover":True}
    wrong_seat = {"part":"other/tone-generator.wrapper","cover":True}
    nodes[wrong_seat["part"]]["sheet_half_length_m"] *= 1.1
    _cover_inventory(graph,nodes,[*inventory,seat,wrong_seat])
    option = seat["mount_variant"]
    assert option["plate"] == piece["part"] and option["key"] == piece["fabrication_key"]
    assert "mount_variant" not in wrong_seat
    mounted = graph["nodes"][-len(piece["members"]):]
    assert [node["identity"] for node in mounted] == option["members"]
    stock = nodes[seat["part"]]
    frame = np.asarray(yaw(np.pi/2))
    source_origin = np.asarray(cover.parts[0].position)
    for node,part in zip(mounted,cover.parts,strict=True):
        vertices = _node_solid_geometry({**part.attributes,"reference_position":part.position})[0]
        fitted = (vertices-source_origin) @ frame.T+stock["reference_position"]
        np.testing.assert_allclose(_node_solid_geometry(node)[0],fitted,atol=1e-12)
    cutter_pickup = next(item for item in inventory if item["label"] == "Sheet cutter pickup")
    for face in ("front","rear"):
        item = next(item for item in inventory if item.get("output_recipe") == face)
        assert item["pickup_bin"] == cutter_pickup["part"]
        assert item["output_producer"].startswith("cutter/")
        [member] = item["members"]
        assert len(nodes[member]["panel_holes_m"]) > 9

    boards = {part["board"].split("/")[0]:part for part in export_motion_boards(graph["nodes"],tmp_path)}
    for name,axes,phases in (("cutter",4,["spindle","laser"]),("brake",5,["fold"])):
        board = boards[name]
        assert (tmp_path / board["descriptor"]).is_file()
        fields = (tmp_path / board["class"]).read_text().splitlines()
        assert f"field pos uint8 {8*axes}" in fields and "field cursor int32 1" in fields
        assert [phase["name"] for phase in board["phases"]] == phases
        assert [job["name"] for job in board["jobs"]] == (["cover","front","rear"] if name == "cutter" else ["fold"])
        for phase in board["phases"]:
            tape = np.fromfile(tmp_path / phase["file"],dtype="<f8")
            assert len(phase["origin"]) == axes and phase["duration"] == fab_kpath.duration(tape)


def test_saved_panel_draft_feeds_cutter_tapes_and_matching_pcb_files(tmp_path):
    from board_layout import fabrication_files, fabrication_key
    from light_table_scene import Placement, compose
    from sheet_metal_parts import cutting_station, export_motion_boards, panel_cuts
    from workbench import load_panel_draft, panel_draft

    source = tmp_path / "draft.json"
    moves = {"tone-generator.knob_fine":[1.,2.],"tone-generator.ref_input":[3.,1.]}
    source.write_text(json.dumps({"machine":"tone-generator","moves_mm":moves}),encoding="utf-8")
    label,draft = load_panel_draft(source)
    baseline = panel_draft(tone_generator({}),k_factor=.4,return_radius_m=.0004)
    cuts = tuple(panel_cuts(draft.patterns,label))
    nodes = compose([Placement("cutter",cutting_station(cuts),(0.,0.,0.))])["nodes"]
    [cutter] = export_motion_boards(nodes,tmp_path,flat_cuts=cuts)

    for cut,pattern,part in zip(cuts,(baseline.patterns.front,baseline.patterns.back),moves,strict=True):
        default_hole = next(hole for hole in pattern.drills if hole.source == part)
        authored_hole = next(hole for hole in cut.workpiece.blank.pattern.drills if hole.source == part)
        np.testing.assert_allclose(authored_hole.center_m,np.asarray(default_hole.center_m)+.001*np.asarray(moves[part]))
        hole_index = len(cut.workpiece.blank.pattern.cutouts_m)+cut.workpiece.blank.pattern.drills.index(authored_hole)
        np.testing.assert_allclose(np.mean(cut.workpiece.parts[0].attributes["panel_holes_m"][hole_index],axis=0),
                                   (*authored_hole.center_m,0.),atol=1e-16)
        job = next(job for job in cutter["jobs"] if job["name"] == cut.slot)
        for phase,planned in zip(job["phases"],cut.phases,strict=True):
            np.testing.assert_array_equal(np.fromfile(tmp_path/phase["file"],dtype="<f8"),planned.tape)
        _,_,_,steps,channels = fab_kpath.unpack(cut.phases[0].tape)
        motion = np.cumsum(steps,axis=1)
        stock_origin = np.min(cut.workpiece.blank.pattern.outline_m,axis=0)
        active = (channels["tool_mode"] == fab_kpath.TOOL_SPINDLE) & (motion[2] > 0.)
        assert np.any(np.all(np.isclose(motion[:2,active].T,authored_hole.center_m-stock_origin),axis=1))

    def relative_mount(board, target, reference):
        moved = next(part for part in board.design.components if part.value.endswith(target))
        fixed = next(part for part in board.design.components if part.value.endswith(reference))
        return np.asarray(moved.at)-fixed.at

    for before,after,target,reference,x_axis,offset in (
        (baseline.front_boards[0],draft.front_boards[0],"KNOB_FINE","KNOB_COARSE",1,moves["tone-generator.knob_fine"]),
        (baseline.rear_board,draft.rear_board,"REF_INPUT","REF_OUTPUT",-1,moves["tone-generator.ref_input"]),
    ):
        assert not after.unrouted
        assert fabrication_key(fabrication_files(after)) != fabrication_key(fabrication_files(before))
        delta = relative_mount(after,target,reference)-relative_mount(before,target,reference)
        np.testing.assert_allclose(delta*[x_axis,1],offset,atol=.001)


def _laser_tool_calls(pattern, **stock):
    """The tool settings a laser job sets on its tape, in order: (mode, power)."""
    calls = []
    original = fab_kpath.Tape.set_tool

    def record(self, mode=None, tool_id=None, power=None):
        calls.append((mode, power))
        return original(self, mode=mode, tool_id=tool_id, power=power)

    fab_kpath.Tape.set_tool = record
    try:
        sheet.laser_tape(pattern, **stock)
    finally:
        fab_kpath.Tape.set_tool = original
    return calls


def test_the_cutter_etches_the_logo_in_a_second_pass_at_low_power_before_the_blank_is_released():
    square = ((0., 0.), (.06, 0.), (.06, .06), (0., .06))
    hole = ((.02, .02), (.03, .02), (.03, .03), (.02, .03))
    pattern = sheet.Pattern("blank", "steel-plate", .001, square, (hole,))
    stock = dict(stock_size_m=(.1, .1), stock_material="steel-plate", stock_thickness_m=.001,
                 speed=.1, acceleration=1., power=.5)
    site = sheet.etch_site(pattern)
    assert site is not None
    box = [(site[0] + dx * sheet.ETCH_LOGO_M, site[1] + dy * sheet.ETCH_LOGO_M) for dx in (0, 1) for dy in (0, 1)]
    assert all(sheet._inside(corner, square) and not sheet._inside(corner, hole) for corner in box)
    laser_powers = [power for mode, power in _laser_tool_calls(pattern, **stock) if mode == 3]
    etch = .5 * sheet.ETCH_POWER_FRACTION
    # the inner cut, then the logo's strokes at low power, then the outline's cut that releases the blank
    assert laser_powers == [.5] + [etch] * len(sheet.ETCH_LOGO) + [.5]
    assert etch < .5 * .25                                  # low enough not to cut


def test_a_blank_with_no_clear_place_is_cut_without_an_etch_pass():
    tiny = ((0., 0.), (.01, 0.), (.01, .01), (0., .01))
    pattern = sheet.Pattern("tiny", "steel-plate", .001, tiny)
    assert sheet.etch_site(pattern) is None
    stock = dict(stock_size_m=(.1, .1), stock_material="steel-plate", stock_thickness_m=.001,
                 speed=.1, acceleration=1., power=.5)
    assert [p for mode, p in _laser_tool_calls(pattern, **stock) if mode == 3] == [.5]
