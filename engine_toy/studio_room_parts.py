"""Fixtures and room-scale machines for the photography and optics studios."""
import math

import connector_bin as cbin
import light_table_parts as optics
from flash_parts import monolight
from house_parts import HOUSE_BACK, add_room_wall, laundry_appliance, room_light, shop_light
from house_program import cold_storage, utility_workbench
from light_modifiers import hung_head, softbox
from light_table_scene import Placement, Wire, compose, port_landing, yaw


def studio_camera_head(*, sync_channel=None, shoe_flash=None, media_carrier=False):
    """Tripod camera head with a swappable barrel and back, and a pose output board."""
    from dataclasses import asdict, replace
    from blueprint_machine import FIBER, fiber_port
    import connector_bin as cbin
    import lab_instrument as lab
    import pcb
    import server_parts
    from flash_parts import SHOE_FOOT, radio_transmitter
    from room_parts import _box

    name = "studio-camera"
    camera = optics._machine(name,"Studio camera","Camera body, lens barrel, film back and view selector.")
    camera.parts += [
        _box(f"{name}.body",(-.084,-.047,-.040),(.084,.052,.040),"black_anodize"),
        _box(f"{name}.back",(-.078,-.043,.040),(.078,.047,.054),"black_matte_paint"),
        _box(f"{name}.handgrip",(.061,-.046,-.059),(.094,.042,.031),"black_matte_paint"),
        cbin._lathe(f"{name}.lens",(0.,0.,-.039),(0.,0.,-1.),
                   [(0.,.037),(.012,.037),(.013,.041),(.051,.041),(.053,.038),(.093,.038)],
                   "black_anodize",role="camera-lens",segments=96),
        cbin._lathe(f"{name}.focus_ring",(0.,0.,-.068),(0.,0.,-1.),
                   [(0.,.042),(.020,.042),(.020,.039)],"black_matte_paint",
                   role="lens-focus-ring",segments=96),
        cbin._lathe(f"{name}.front_glass",(0.,0.,-.127),(0.,0.,-1.),
                   [(0.,.033),(.003,.030),(.006,0.)],"clear-glass",role="camera-pupil",segments=96),
        lab.push_button(name,"finder",.053,.025,.054,
                        {"setting":"view","law_column":"view","control_role":"button",
                         "control_label":"Look through Studio Camera"}),
        server_parts._label(f"{name}.view_label","VIEW",.052,.008,.0545,.004),
    ]
    sampling_controls = (
        ("direct_mis", "MIS", -.046),
        ("manifold_nee", "MANIFOLD", -.016),
    )
    for setting, label, x in sampling_controls:
        camera.parts.append(lab.push_button(name, setting, x, .025, .054,
            {"setting": setting, "law_column": setting, "control_role": "button",
             "control_label": label}))
        camera.parts.append(server_parts._label(
            f"{name}.{setting}_label", label, x, .008, .0545, .003))
    foot_x, foot_y, foot_z = SHOE_FOOT
    shoe_height = .054
    shoe = _box(f"{name}.shoe", (-foot_x-.002, .052, -foot_z), (foot_x+.002, shoe_height, foot_z),
                "black_anodize", role="hot-shoe", connector="hot-shoe-ISO518",
                connector_gender="female", carries="x_sync", flow="out")
    camera.parts.append(shoe)
    for side in (-1, 1):
        lip = foot_x * side
        x0, x1 = sorted((lip + side*.002, lip - side*.0008))
        camera.parts.append(_box(f"{name}.shoe_rail_{side}", (x0, shoe_height + 2*foot_y, -foot_z),
                                 (x1, shoe_height + 2*foot_y + .001, foot_z), "nickel-plate", role="shoe-rail"))
    if sync_channel is not None or shoe_flash is not None:
        from light_table_parts import _contact

        if sync_channel is not None and shoe_flash is not None:
            raise ValueError("The shoe takes either a transmitter or a flash")
        accessory = radio_transmitter(channel=sync_channel) if shoe_flash is None else shoe_flash
        for part in accessory.parts:
            x, y, z = part.position
            camera.parts.append(replace(part, position=(x, y + shoe_height, z)))
        camera.lines.extend(accessory.lines)
        mount = "transmitter" if shoe_flash is None else "flash"
        camera.lines.append(_contact(f"{name}.{mount}_mount", shoe.identity, accessory.identity + ".foot"))
    design = camera_head_circuit(name, sampling_controls, f"{name}.pose", "lc-duplex")
    camera.parts.append(_box(f"{name}.head",(-.069,-.033,-.036),(.069,-.030,.052),"fr4-laminate",
                             role="circuit-board",pcb_machine=asdict(design),camera_head=f"{name}.front_glass"))
    if not media_carrier:
        from camera_dt import fit
        fit(camera,camera.parts[-1],(.022,-.0218,.054),(0.,0.,1.),(0.,1.,0.))
    fiber_port(camera,"pose",(-.053,-.022,.054),(0.,0.,1.),"studio_camera_pose")
    return camera


def camera_head_circuit(name, sampling_controls, pose_part, pose_kind):
    """The head's board: the native camera chip, its pose and photo pins on the head's link connector, its
    view and sampling buttons. Every Studio camera head carries this one circuit."""
    from blueprint_machine import FIBER
    import pcb

    from camera_dt import DT
    photo_taken = pcb.Signal("i64", 2, 1, 60., "PhotoTaken: shutter ticket and image tensor handle")
    pins = (pcb.Pin("pose", "out", FIBER),
            pcb.Pin("view", "in", pcb.Signal("i64", 1, 1, 60., "view pushbutton")),
            pcb.Pin("photo_order", "in", pcb.TENSOR_HANDLE),
            pcb.Pin("shutter", "out", pcb.TENSOR_HANDLE),
            pcb.Pin("image", "in", photo_taken),
            pcb.Pin("photo_taken", "out", photo_taken),
            *(pcb.Pin(setting, "in", pcb.Signal("i32", 1, 1, 60., label))
              for setting, label, _ in sampling_controls),pcb.Pin("dt_sync","out",DT))
    chip = pcb.Chip("native","nodus",pins,source="nodus.studio.camera.head",settings={"prototype":True})
    return pcb.Machine(name,[pcb.Board("head",[chip],rules="fine")],
                       [pcb.Connector("pose","native.pose",pose_part,pose_kind),
                        pcb.Connector("dt_sync","native.dt_sync",f"{name}.dt_sync","bnc"),
                        pcb.Connector("view","native.view",f"{name}.button_finder","panel-control"),
                        *(pcb.Connector(setting, f"native.{setting}", f"{name}.button_{setting}", "panel-control")
                          for setting, _, _ in sampling_controls)])


#: the broadcast head's sampling buttons on its rear operator panel: (setting, label, x)
BROADCAST_SAMPLING = (("direct_mis", "MIS", -.036), ("manifold_nee", "MANIFOLD", -.006))


def broadcast_camera_head(name="broadcast-camera"):
    """A studio box camera on the house's fibre: a tall body, a 7-inch studio viewfinder on top, a box lens
    housing in front (its glass is the installed Studio lens; this is its housing), and the SMPTE 304M male
    receptacle low on the rear panel that its SMPTE 311M cable plugs into. One circuit with the tripod head."""
    from dataclasses import asdict
    import lab_instrument as lab
    import server_parts
    from room_parts import _box

    camera = optics._machine(name, "Broadcast camera",
                             "Studio box camera on SMPTE hybrid fibre: body, viewfinder, box lens housing.")
    camera.parts += [
        _box(f"{name}.body", (-.066,-.120,-.030), (.066,.100,.300), "black_anodize"),
        _box(f"{name}.rear_panel", (-.062,-.116,.300), (.062,.096,.308), "black_matte_paint"),
        _box(f"{name}.viewfinder", (-.105,.108,.020), (.105,.250,.150), "black_matte_paint", role="viewfinder"),
        _box(f"{name}.viewfinder_screen", (-.090,.122,.150), (.090,.236,.152), "display-screen"),
        _box(f"{name}.viewfinder_yoke", (-.020,.100,.060), (.020,.108,.110), "black_anodize"),
        _box(f"{name}.lens_housing", (-.110,-.125,-.400), (.110,.105,-.030), "black_matte_paint",
             role="camera-lens"),
        _box(f"{name}.lens_hood", (-.118,-.133,-.440), (.118,.113,-.400), "black_matte_paint"),
        _box(f"{name}.carry_handle", (-.015,.250,.060), (.015,.270,.140), "black_anodize"),
        cbin._lathe(f"{name}.front_glass", (0.,-.010,-.401), (0.,0.,-1.),
                    [(0.,.070),(.004,.066),(.008,0.)], "clear-glass", role="camera-pupil", segments=96),
        lab.push_button(name, "finder", .040, .060, .308,
                        {"setting":"view","law_column":"view","control_role":"button",
                         "control_label":"Look through Broadcast Camera"}),
        server_parts._label(f"{name}.view_label", "VIEW", .040, .043, .3085, .004),
    ]
    for setting, label, x in BROADCAST_SAMPLING:
        camera.parts.append(lab.push_button(name, setting, x, .060, .308,
            {"setting": setting, "law_column": setting, "control_role": "button", "control_label": label}))
        camera.parts.append(server_parts._label(f"{name}.{setting}_label", label, x, .043, .3085, .003))
    receptacle = cbin.smpte_304m_receptacle(f"{name}.smpte", (.030,-.085,.308), (0.,0.,1.), (0.,1.,0.),
                                            gender="male")
    receptacle[0].attributes.update(smpte_face="camera", face_normal=[0.,0.,1.])
    camera.parts += receptacle
    design = camera_head_circuit(name, BROADCAST_SAMPLING, f"{name}.smpte", "smpte-304m")
    camera.parts.append(_box(f"{name}.head", (-.065,-.110,.280), (.060,.090,.284), "fr4-laminate",
                             role="circuit-board", pcb_machine=asdict(design), camera_head=f"{name}.front_glass"))
    from camera_dt import fit
    fit(camera,camera.parts[-1],(-.066,.008,.2718),(-1.,0.,0.),(0.,0.,-1.))
    return camera
from modular_assembly import AssembledMachine
from room_parts import _box, hung_door, stud_wall
from studio_service_parts import signal_patch

DARK_WIDTH, DARK_BACK, DARK_FRONT = 5.96, HOUSE_BACK, 2.86
DARK_DEPTH = DARK_FRONT-DARK_BACK
LANDING_WIDTH = 2.25
STAIR_Z = 3.67
STAIR_WIDTH, STAIR_GOING, STAIR_RISERS = 1.12, .292, 17
LOWER_LANDING = 1.18


def floor_opening(machine, name, bounds, aperture, material):
    """Four solid pieces around a rectangular service penetration."""
    x0, x1, y0, y1, z0, z1 = bounds
    a, b, c, d = aperture
    for sub, left, right, rear, front in (("left",x0,a,z0,z1), ("right",b,x1,z0,z1),
                                          ("rear",a,b,z0,c), ("front",a,b,d,z1)):
        machine.parts.append(_box(f"{machine.identity}.{name}_{sub}",
                                  (left,y0,rear), (right,y1,front), material))


LIT = {"diffusion-fabric": "diffusion-fabric-lit", "clear-glass": "fresnel-lens-lit"}


def fixture_source(machine, role, *, profile, power, cone, full=None, level=None):
    """Attach a photographic source to the existing lens or diffuser.

    With `full` the fixture shines in the game: its front gives `full` times a lit surface's own light at the top of its
    dial, and starts at `level`, a photographer's stop (1, 1/2, 1/4 ...)."""
    local = machine.document if isinstance(machine, AssembledMachine) else None
    exposure = {"role":role, "profile":profile, "power":power, "cone":list(cone)}
    if local is None:
        part = next(p for p in machine.parts if p.part_role == "emitter")
        exposure["direction"] = part.attributes.get("lathe_axis", [0,0,1])
        front, material = part.attributes, part.material
    else:
        front = next(n for n in local["nodes"] if n["identity"].endswith(".front_diffuser"))
        exposure["direction"], material = [0,-1,0], front["material"]
    front["studio_exposure"] = exposure
    if full is not None:
        front["studio_dial"] = {"full": float(full), "level": float(level)}
        if local is None:
            part.material = LIT[material]
        else:
            front["material"] = LIT[material]
    return machine


def studio_flash(role, channel, at, rotation, *, size, depth, power, stand=False, power_stops=-2, full=None, level=None):
    """A monolight and gridded speed-ring modifier aimed in one fixture frame; `stand`: on a light stand of its own."""
    modifier = softbox(size=size, depth=depth, grid_cell=.075, grid_depth=.060, studio_light=channel)
    fixture_source(modifier, role, profile="xenon_flash", power=power, cone=(.93,.48), full=full, level=level)
    head = monolight(studio_light=channel, power_stops=power_stops)
    placements = [Placement("head", head, (0,0,0)),
                  Placement("modifier", modifier, (0,0,0))]
    graph = compose(placements)
    graph.update(identity=role, label=role.replace("_"," "), automation=False)
    machine = AssembledMachine(role, graph["label"], "Gridded photographic flash on its speed ring.", graph)
    result = [Placement(role, machine, at, rotation)]
    if stand:
        from studio_mounts import on_stand

        result.extend(on_stand(role, head, at, rotation))
    return result


def product_stage(*, optics_table=False):
    """The existing eight-by-four-foot Studio stage with its central light path open."""
    stage = optics._machine("product-stage", "Marble Studio product stage",
                            "Translucent photography top or the felt-covered optics surface.")
    stage.parts.append(_box("product-stage.top", (-1.219,1.186,-.610), (1.219,1.219,.610),
                            "black_felt" if optics_table else "frosted-glass"))
    for i, x in enumerate((-1.13,1.13)):
        for j, z in enumerate((-.54,.54)):
            stage.parts.append(_box(f"product-stage.leg_{i}_{j}", (x-.025,0,z-.025),
                                    (x+.025,1.186,z+.025), "black_anodize"))
    stage.parts.append(_box("product-stage.skirt", (-1.20,.045,.544), (1.20,1.185,.554), "black_felt"))
    if optics_table:
        stage.parts.extend((
            _box("product-stage.skirt_back",(-1.20,.045,-.554),(1.20,1.185,-.544),"darkroom-felt"),
            _box("product-stage.skirt_west",(-1.20,.045,-.544),(-1.19,1.185,.544),"darkroom-felt"),
            _box("product-stage.skirt_east",(1.19,.045,-.544),(1.20,1.185,.544),"darkroom-felt"),
        ))
    return stage


def technical_pendant(*, work_mode=False):
    """A suspended opal task bulb for checking panel work under cool white light."""
    m = optics._machine("technical-pendant", "Cool-white technical pendant", "Opal LED bulb, hanger and shallow shade.")
    down = (0,-1,0)
    m.parts.extend((
        cbin._lathe("technical-pendant.mount", (0,0,0), down, [(0,0),(0,.060),(.02,.060),(.02,0)], "aluminium"),
        cbin._tube("technical-pendant.drop", [(0,-.018,0),(0,-.24,0)], .004, "black-nylon"),
        cbin._lathe("technical-pendant.shroud", (0,-.24,0), down,
                    [(0,.023),(.025,.044),(.10,.177),(.104,.177),(.104,.172),(.027,.022),(0,.023)],
                    "white-stucco", role="lamp-shade"),
        cbin._lathe("technical-pendant.bulb", (0,-.293,0), down,
                    [(0,.017),(.027,.024),(.046,.037),(.071,.039),(.092,.025),(.10,0)], "technical-opal-emitter",
                    role="emitter", studio_exposure={"role":"technical_pendant", "profile":"led_cool_white",
                    "power":1.9 if work_mode else .58, "work_power":1.9,
                    "cone":[.94,.18], "direction":list(down), "offset_m":.108}),
    ))
    return m


def party_wall(name, depth, height, door_z, *, dark=False, dark_on_left=False,
               service_passage=False, open_deg=None, with_door=True, swing=None, finishes=None):
    """A framed wall and an articulated hung door at the shared room datum."""
    if finishes is None:
        finishes = ("black_felt","white-stucco") if dark else ("utility-plaster","white-stucco")
    if dark_on_left:
        finishes = finishes[::-1]
    opening = (.055,.115,2.650,2.720) if service_passage else None
    frame = stud_wall(depth,height,opening_at=door_z,finish=finishes,service_cut=opening)
    rotation = yaw(-math.pi/2)
    placements=[Placement("frame",frame,(0,0,0),rotation)]
    if with_door:
        pose=(19 if dark else 73) if open_deg is None else open_deg
        hand=(-1 if dark and not dark_on_left else 1) if swing is None else swing
        door=hung_door(open_deg=pose,swing=hand,finish_faces=finishes if dark else None)
        seat=port_landing(door,"door-frame-seat",(0,0,door_z),rotation)
        placements.append(Placement("door",door,seat,rotation))
    graph = compose(placements)
    graph.update(identity=name,label=name.replace("-"," "),automation=False)
    return AssembledMachine(name, graph["label"], "Framed through opening and hinged leaf.", graph)


def dark_studio(height, riser_aperture, *, east_wall=True, west_shared=False, west_open=False,
                lighting="laser"):
    """The felt-lined optics room: the product bench with its laser, sensor and DC drive, and the laboratory bench,
    optics rack and readout beside it."""
    import dark_studio_bench
    shell = optics._machine("dark-studio-shell","Dark optics room","Felt-lined room behind the stairwell partition.")
    floor_opening(shell,"deck",(0,DARK_WIDTH,-.16,0,DARK_BACK-.115,DARK_FRONT),riser_aperture,"studio-oak")
    floor_opening(shell,"felt",(0,DARK_WIDTH,0,.014,DARK_BACK,DARK_FRONT),
                  riser_aperture,"darkroom-felt")
    # the cables come up through a felt-covered plate that fills the opening, under the patch stand's foot
    a,b,c,d=riser_aperture
    shell.parts.append(_box("dark-studio-shell.riser_plate",(a,.002,c),(b,.014,d),"darkroom-felt",
                            role="riser-plate",opening_floor="dark_studio"))
    shell.parts.extend((
        _box("dark-studio-shell.rear",(0,0,DARK_BACK-.115),(DARK_WIDTH,height,DARK_BACK),"darkroom-felt"),
        _box("dark-studio-shell.roof",(0,height,DARK_BACK-.115),
             (DARK_WIDTH,height+.13,DARK_FRONT-.50),"darkroom-felt"),
        _box("dark-studio-shell.roof_at_cut",(0,height,DARK_FRONT-.50),
             (DARK_WIDTH,height+.13,DARK_FRONT),"darkroom-felt",cutaway_hidden=True),
        _box("dark-studio-shell.stair_partition",(.046,.014,DARK_FRONT-.12),(DARK_WIDTH-.046,height-.042,DARK_FRONT),
             "darkroom-felt",role="room-wall",separates="stairwell",cutaway_material="cutaway-section-wall"),
        _box("dark-studio-shell.partition_header",(0,height-.042,DARK_FRONT-.12),(DARK_WIDTH,height,DARK_FRONT),
             "darkroom-felt",role="partition-frame"),
        _box("dark-studio-shell.partition_left",(0,0,DARK_FRONT-.12),(.046,height-.042,DARK_FRONT),
             "darkroom-felt",role="partition-frame"),
        _box("dark-studio-shell.partition_right",(DARK_WIDTH-.046,0,DARK_FRONT-.12),(DARK_WIDTH,height-.042,DARK_FRONT),
             "darkroom-felt",role="partition-frame"),
    ))
    if not west_open:     # an arch wall at the datum replaces this one
        shell.parts.append(_box("dark-studio-shell.west_rear",(-.11,0,DARK_BACK),
                                (0,height,0 if west_shared else DARK_FRONT),"darkroom-felt"))
    if east_wall:
        shell.parts.append(_box("dark-studio-shell.east",(DARK_WIDTH,0,DARK_BACK),
                                (DARK_WIDTH+.110,height,DARK_FRONT),"darkroom-felt"))
    import light_table_breadboard as sand_board
    import light_table_rails as rails
    # The sand-well breadboard (2.40 x 1.20 m, a 1.20 x 0.60 m well of light-table sand in
    # the middle) on the felt. Rails bolt only to the tapped border: two 1.4 m rails along x
    # at z = 2.20 and 1.30. A 1.0 m rail spans the well on carriers of both, one at the
    # laser and one at the sensor, and each carries the instrument over the sand on the
    # beam line z = 1.65.
    board = Placement("breadboard", sand_board.sand_well_breadboard(), (2.44,1.219,1.75))
    deck_y = 1.219 + next(p for p in board.machine.parts if "breadboard" in p.attributes).attributes["breadboard"]["deck_y_m"]
    front = rails.rail_on_table("front_rail", rails.table_rail(1.40), board, (0,18), along="x")
    back = rails.rail_on_table("back_rail", rails.table_rail(1.40), board, (0,-18), along="x")
    rail_set, mounts = [front, back], {}
    for tag, x in (("laser", 1.88), ("sensor", 3.015)):
        ends = [rails.carrier_on_rail(f"{tag}_{side}_carrier", rails.bound_carrier(1.40, x-2.44), rail)
                for side, rail in (("front", front), ("back", back))]
        span = rails.rail_on_carriers(f"{tag}_span", rails.table_rail(1.00), ends,
                                      carried_by=f"{tag}_front_carrier")
        # the span runs along -z, so the beam line 0.10 m north of its centre is station +0.10
        mounts[tag] = rails.carrier_on_rail(f"{tag}_carrier", rails.bound_carrier(1.00, 1.75-1.65), span)
        rail_set += [*ends, span, mounts[tag]]
    bench = [
        Placement("product_stage", product_stage(optics_table=True), (2.44,0,1.75)),
        # the table's overhead view: a Wi-Fi digital camera on a ceiling bracket over the stage
        Placement("overhead_camera", __import__("camera_link").overhead_camera(), (2.44,height,1.75)),
        Placement("supply", optics.bench_supply(), (1.56,deck_y,1.40)),
        board, *rail_set,
        rails.mount_on_carrier("post", optics.optical_block(.13,.091,.13), mounts["laser"]),
        rails.mount_on_carrier("laser", optics.laser_module(profile="laser_532nm_green"), mounts["laser"],
                    yaw(math.pi/2), lift_m=.091),
        rails.mount_on_carrier("sensor", optics.sensor_card(sensor_height_m=.097), mounts["sensor"], yaw(math.pi/2)),
    ]
    wires = [Wire(pole,f"supply/light_table.supply.case.jack_{pole}",f"laser/light_table.laser.back_plate.contact_{pole}",
                  f"laser_drive_{pole}",lay_y_m=deck_y+.01) for pole in ("positive","negative")]
    optics_bench = compose(bench,wires)
    optics_bench.update(identity="optics-bench",label="Optics bench",automation=False)
    stand = optics._machine("patch-stand","Optics patch stand","Floor mount for the signal riser patch panel.")
    stand.parts.extend((
        _box("patch-stand.foot",(-.135,0,-.12),(.135,.025,.12),"black_anodize"),
        _box("patch-stand.upright",(-.022,.025,-.04),(.022,.76,.008),"black_anodize"),
    ))
    utility=shop_light(model="4ft-2tube",drop_feet=.13,power=.70)
    narrow=room_light("darkroom-amber",power=.31)
    lens=next(p for p in narrow.parts if p.part_role=="emitter")
    lens.material="led-lens-amber" if lighting=="laser" else "white-stucco"
    lens.attributes["studio_exposure"].update(
        profile="laser_594nm_amber",wavelength_nm=594,coherent=False,power=.31 if lighting=="laser" else 0.)
    if lighting!="utility":
        for part in utility.parts:
            if part.part_role=="emitter":
                part.material="white-stucco"
                part.attributes["studio_exposure"]["power"]=0.
    place = [
        Placement("shell",shell,(0,0,0)),
        Placement("optics_bench",AssembledMachine("optics-bench","Optics bench","Rotatable product bench.",optics_bench),
                  (1.07,.014,1.24),yaw(math.pi/2)),
        Placement("signal_patch",signal_patch(),(1.58,.76,.055)),
        Placement("patch_stand",stand,(1.58,.014,.055)),
        Placement("utility_ceiling",utility,(2.93,height,.10)),
        Placement("amber_ceiling",narrow,(2.36,height,1.35)),
        *dark_studio_bench.laboratory_station(),
    ]
    doc = compose(place)
    doc.update(identity="laser-product-studio", label="Dark laser and light-table studio", automation=False,
               dark_studio_lighting={"mode":lighting,"bench_laser_nm":532,"visibility_nm":594,
                                     "modes":["laser","utility","off"]},
               room={"size_m":[DARK_WIDTH,height,DARK_DEPTH],"back_m":DARK_BACK, "level":"ground",
                     "contents":[item.name for item in place]}, sensor_signal="Studio optical sensor")
    return AssembledMachine(doc["identity"],doc["label"],"Felt-lined optics bench with the canonical Studio laser and sensor.",doc)


def straight_flight(rise,*,x0=LOWER_LANDING,z_center=STAIR_Z,going=STAIR_GOING,width=STAIR_WIDTH,
                    tread_material="studio-oak",frame_material="door-panel",risers=None,open_rear=0):
    """Uniform straight stair flight of `risers` risers (the house stair's by default). The upper floor supplies the
    last tread. The rear side's first `open_rear` treads stand in the open: balusters, two to a tread, under a rail."""
    room=optics._machine("straight-flight","Straight stair flight","Uniform treads, stringers and a guarded edge.")
    tread,steps=going,STAIR_RISERS if risers is None else risers
    z0,z1=z_center-width/2,z_center+width/2
    end=x0+(steps-1)*tread
    for i in range(steps-1):
        y = (i+1)*rise/steps
        x = x0+i*tread
        room.parts.append(_box(f"straight-flight.tread_{i}",(x-.022,y-.045,z0),(x+tread,y,z1),tread_material))
    for i in range(steps):
        y=(i+1)*rise/steps
        x=x0+i*tread
        room.parts.append(_box(f"straight-flight.riser_{i}",(x,y-rise/steps,z0),
                               (x+.028,y-(.045 if i<steps-1 else 0),z1),frame_material))
    for z in (z0+.035,z1-.035):
        room.parts.append(cbin._tube(f"straight-flight.stringer_{z:.2f}",
                                     [(x0,0,z),(end,rise-.12,z)],.043,frame_material))
    rail_z=z1-.052
    handrail=[(x0-.022,rise/steps+.92,rail_z),(end-.022,rise+.92,rail_z)]
    room.parts.append(cbin._tube("straight-flight.handrail",handrail,.026,frame_material))
    for i in range((steps-1)*3+1):
        x=x0+i*tread/3
        t=(x-x0)/(end-x0)
        y=(min(i//3+1,steps))*rise/steps
        top=rise/steps+.92+t*(rise-rise/steps)
        room.parts.append(_box(f"straight-flight.guard_{i}",(x-.009,y,rail_z-.009),
                               (x+.009,top,rail_z+.009),"black_anodize"))
    if open_rear:
        rear_z=z0+.052
        head=lambda x:rise/steps+.93+(x-x0)/(end-x0)*(rise-rise/steps)
        last=x0+(open_rear-.25)*tread
        room.parts.append(cbin._tube("straight-flight.rear_rail",[(x0,head(x0),rear_z),(last,head(last),rear_z)],
                                     .020,frame_material))
        for i in range(open_rear*2):
            x=x0+(i+.5)*tread/2
            room.parts.append(_box(f"straight-flight.rear_guard_{i}",(x-.009,(i//2+1)*rise/steps,rear_z-.009),
                                   (x+.009,head(x),rear_z+.009),"black_anodize"))
    room.document={"rise_m":rise,"riser_m":rise/steps,"going_m":tread,"width_m":width,
                   "first_riser_x_m":x0,"upper_riser_x_m":end,"tread_nosing_m":.022}
    return room


def stairs_and_landing(rise, height, basement_depth, *, entry_open_deg=0., west_lower_shared=False,
                       west_upper_shared=False, east_upper_shared=False,east_lower_shared=False):
    """Open stair well, deep rear entry gallery, and laundry below the landing."""
    room=optics._machine("stair-and-landing","Entry and stairwell","Turned basement approach and a clear landing.")
    flight=straight_flight(rise,open_rear=14)     # the laundry is beside it, up to the gallery's deck
    end=flight.document["upper_riser_x_m"]
    z0=STAIR_Z-STAIR_WIDTH/2
    x1=DARK_WIDTH+LANDING_WIDTH
    room.parts.extend((
        _box("stair-and-landing.basement_floor",(0,-.14,0),(x1,0,basement_depth),"reference-gray"),
        _box("stair-and-landing.basement_rear",(0,0,-.115),(x1,rise,-.01),"utility-plaster"),
        _box("stair-and-landing.bottom_landing",(0,.001,2.04),(LOWER_LANDING,.009,basement_depth),"studio-oak"),
        _box("stair-and-landing.upper_deck_rear",(DARK_WIDTH,rise-.16,DARK_BACK-.115),(x1,rise,z0),"studio-oak"),
        _box("stair-and-landing.upper_deck_entry",(end,rise-.16,z0),(x1,rise,basement_depth),"studio-oak"),
        _box("stair-and-landing.entry_ceiling",(DARK_WIDTH,rise+height,DARK_BACK-.115),
             (x1,rise+height+.13,basement_depth),"white-stucco"),
        _box("stair-and-landing.flight_ceiling",(0,rise+height,DARK_FRONT),
             (DARK_WIDTH,rise+height+.13,basement_depth),"white-stucco"),
    ))
    add_room_wall(room,"front",x1,0,basement_depth,0,rise,"utility-plaster",cutaway_hidden=True)
    front_x=DARK_WIDTH+.58
    for name,a,b,y0 in (("left",0,front_x,0),("right",front_x+1.04,x1,0),
                         ("header",front_x,front_x+1.04,2.18)):
        room.parts.append(_box(f"stair-and-landing.front_entry_{name}",(a,rise+y0,basement_depth),
                               (b,rise+height,basement_depth+.13),"house-plaster",cutaway_hidden=True))
    front_door=hung_door(open_deg=0,finish_faces=("entry-door-blue","white-stucco"))
    for part in front_door.parts:
        part.attributes["cutaway_hidden"]=True
    if not west_lower_shared:
        add_room_wall(room,"west",x1,0,basement_depth,0,rise,"utility-plaster",name="west_basement")
    if not west_upper_shared:
        add_room_wall(room,"west",x1,DARK_FRONT,basement_depth,rise,rise+height,
                      "house-plaster",name="west_flight")
    if not east_lower_shared:
        add_room_wall(room,"east",x1,0,basement_depth,0,rise,"utility-plaster",name="east_basement")
    if not east_upper_shared:
        add_room_wall(room,"east",x1,DARK_BACK,basement_depth,rise,rise+height,"house-plaster")
    # A real back entrance opening into the entry gallery.
    door_x=DARK_WIDTH+.58
    for name,x0,x2,y0 in (("left",DARK_WIDTH,door_x,0),("right",door_x+1.04,x1,0),
                          ("header",door_x,door_x+1.04,2.18)):
        room.parts.append(_box(f"stair-and-landing.entry_{name}",(x0,rise+y0,DARK_BACK-.115),
                               (x2,rise+height,DARK_BACK),"house-plaster"))
    entry=Placement("outside_entry",hung_door(open_deg=entry_open_deg,
                                             finish_faces=("entry-door-blue","white-stucco")),
                    (door_x,rise,DARK_BACK))
    # The upper platform has a short guard on its open edge between the shaft and gallery.
    guard_x=end+.035
    z_guard=STAIR_Z+STAIR_WIDTH/2
    for i,z in enumerate((z_guard,z_guard+.08,z_guard+.16,basement_depth-.022)):
        room.parts.append(_box(f"stair-and-landing.entry_guard_{i}",(guard_x,rise,z-.008),
                               (guard_x+.018,rise+.93,z+.008),"black_anodize"))
    room.parts.append(cbin._tube("stair-and-landing.entry_toprail",
                                 [(guard_x+.009,rise+.93,z_guard),(guard_x+.009,rise+.93,basement_depth-.022)],
                                 .020,"door-panel"))
    light=technical_pendant()
    next(p for p in light.parts if p.part_role=="emitter").attributes["studio_exposure"].update(
        role="entry_pendant",power=.46)
    parts=[Placement("structure",room,(0,0,0)),Placement("flight",flight,(0,0,0)),entry,
           Placement("front_entry",front_door,(front_x+1.04,rise,basement_depth),yaw(math.pi)),
           Placement("landing_fixture",light,(DARK_WIDTH+1.14,rise+height,-.85)),
           Placement("flight_light",room_light("basement_stair",power=.88),
                     (end-1.05,rise+height,STAIR_Z)),
           Placement("lower_light",room_light("basement_stair_bottom",power=1.04),
                     (LOWER_LANDING+.28,rise+height,STAIR_Z)),
           Placement("laundry_shop",shop_light(model="4ft-2tube",drop_feet=.28,power=.74),(4.22,rise-.15,1.35)),
           Placement("workbench",utility_workbench(),(2.72,0,1.55)),
           Placement("fridge_freezer",cold_storage("fridge-freezer"),(7.42,0,.65)),
           Placement("chest_freezer",cold_storage("chest-freezer"),(1.29,0,1.18))]
    for kind,x in (("washer",4.33),("dryer",5.17)):
        machine,y=laundry_appliance(kind)
        parts.append(Placement(kind,machine,(x,y,.83)))
    graph=compose(parts)
    step=flight.document
    graph.update(identity="stairwell-and-upper-landing",label="Entry gallery and laundry stairwell",automation=False,
                 room={"size_m":[x1,rise+height,basement_depth-DARK_BACK],"level":"split",
                       "contents":[p.name for p in parts],
                       "stairs":{**step,"bottom_landing_depth_m":LOWER_LANDING-.022,
                                 "top_landing_depth_m":x1-end,"clear_headroom_m":height},
                       "landing_at_m":[end,rise,z0]})
    return AssembledMachine(graph["identity"],graph["label"],"Entry, two landings and the laundry below.",graph)

# ---- manufactured products declared beside their definition (manufacture.py: make / model / version / lot / batch)
import manufacture  # noqa: E402

manufacture.declare("machine/studio-camera", make=manufacture.SUPPLIER, model="studio-camera", version="1",
                    lot="vendor-stock-1", batch="vendor-run-1", classes=("studio-camera",), source="purchased")
