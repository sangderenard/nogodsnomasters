"""The laboratory's addressed tensor store and native compute worker boards."""
from dataclasses import asdict

import numpy as np

import board_layout
import cable_factory
import connector_bin as cbin
import crt_bench
import light_controls
import pcb
import print_labels
import segment_display
from video_buffer import FRAME_DESCRIPTOR
import synth_rack_parts as rack
import slime_machine
from light_table_parts import _machine
from light_table_scene import Placement
from room_parts import _box


CONNECTOR = "lc-simplex"
DEPTH = .31
TENSOR = pcb.TENSOR_HANDLE


def _socket(mesh, pin, at):
    parts = cbin.lc_adapter(f"{mesh.identity}.{pin}", at, (0, 0, -1), (0, 1, 0), duplex=False, caps=False)
    parts[1].attributes["compute_fiber_port"] = pin
    mesh.parts.extend(parts)


def _fit_timing_card(mesh, name, panel_y, *, boot=False):
    import timing_card
    from fab_process import fabricated_board_mesh

    gate = timing_card.machine(crystal_hz=16_000_000, boot=boot)
    parts = fabricated_board_mesh(timing_card.layout(gate), f"{mesh.identity}.{name}",
                                  (-.120, panel_y+.006, -.200), (1, 0, 0), (0, 0, 1))
    parts[0].attributes["pcb_machine"] = asdict(gate)
    mesh.parts.extend(parts)


def _fit_main_board(mesh, design, panel_y):
    import board_from_pcb
    from fab_process import fabricated_board_mesh

    routed = board_from_pcb.lay_out(design, design.boards[0].name)
    if routed.unrouted:
        raise ValueError(f"{design.name} has unrouted copper: {routed.unrouted}")
    parts = fabricated_board_mesh(routed, f"{design.name}.main", (-.150, panel_y-.022, -.240),
                                  (1, 0, 0), (0, 0, 1))
    parts[0].attributes["pcb_machine"] = asdict(design)
    mesh.parts.extend(parts)


def _fit_case_board(mesh, design, part, x, z, *, job=None, fabricator=True, **attributes):
    """Seat a fabricated board on printed feet fastened to its bottom pan."""
    import board_from_pcb
    from fab_process import fabricated_board_mesh
    from fasteners import fastener
    from light_table_parts import _contact
    from printed_parts import CASE_BRACKET_SCREW, PARTS, _circle

    if job is None:
        job = board_from_pcb.lay_out(design, design.boards[0].name)
    if job.unrouted:
        raise ValueError(f"{part} has unrouted copper: {job.unrouted}")
    pan = next(p for p in mesh.parts if p.attributes.get("hull") == "bottom-pan")
    px, py, pz = pan.position
    hx, hy, hz = pan.half_extent_m
    bracket = PARTS["board-bracket"]
    inside = py + hy
    underside = py - hy
    deck = inside + bracket.height + .0016
    board_mesh = fabricated_board_mesh if fabricator else board_layout.board_mesh
    parts = board_mesh(job, part, (x, deck, z), (1, 0, 0), (0, 0, -1))
    parts[0].attributes.update(pcb_machine=asdict(design), **attributes)
    mesh.parts.extend(parts)
    pan.attributes.update(shape="panel", keyed_axis=[0., 1., 0.], keyed_u=[1., 0., 0.],
                          panel_corners_m=[(-hx, 0., -hz), (hx, 0., -hz), (hx, 0., hz), (-hx, 0., hz)],
                          panel_thickness_m=2 * hy)
    drills = pan.attributes.setdefault("panel_holes_m", [])
    for hole in (c for c in job.design.components if c.kind == "mount-hole"):
        bx = x + .001 * hole.at[0]
        bz = z - .001 * hole.at[1]
        cx = bx + .012
        if not (px - hx < bx - .006 < cx + .006 < px + hx and abs(bz - pz) + .007 < hz):
            raise ValueError(f"{part}.{hole.ref} does not fit on {pan.identity}")
        foot = bracket.mesh(f"{part}.{hole.ref}.foot", (bx + .004, inside + bracket.height / 2, bz),
                            board_mount_hole=hole.ref, case_tab_m=(cx, bz))
        drills.append([(dx, 0., dz) for dx, dz in _circle(cx - px, bz - pz, .0011, 16)])
        board_screw = fastener(f"{foot.identity}.board_screw", (bx, deck, bz), (0, 1, 0),
                               thread="M3", shank_m=.005)
        case_screw = fastener(f"{foot.identity}.case_screw", (cx, underside, bz), (0, -1, 0),
                              **CASE_BRACKET_SCREW)
        mesh.parts.extend((foot, board_screw, case_screw))
        for suffix, a, b in (("board_seat", part, foot.identity), ("case_seat", pan.identity, foot.identity),
                             ("board_fastener", foot.identity, board_screw.identity),
                             ("case_fastener", pan.identity, case_screw.identity)):
            mesh.lines.append(_contact(f"{foot.identity}.{suffix}", a, b))


def _unit(name, label, tool, board_pins, connectors, *, watts, units=2, device=None, banks=(), fit_main=True):
    mesh, (_, y), face = rack.rack_chassis(name, label, label, units=units, depth=DEPTH, rated_w=watts)
    mesh.parts.append(print_labels.decal(f"{name}.legend", label, (-.15, y, face+.002),
                                        (1, 0, 0), (0, 0, 1), .004, ink="pad-white"))
    settings = {"prototype": True, "canvas": "compute"}
    if device is not None:
        settings["device"] = device
    firmware = pcb.Chip("native", "nodus", tuple(pcb.Pin(pin, flow, TENSOR) for pin, flow in board_pins),
                        source=tool, settings=settings)
    sockets = [pcb.Connector(pin, f"native.{pin}", f"{name}.{pin}.flange", CONNECTOR)
               for pin in connectors]
    design = pcb.Machine(name, [pcb.Board("main", [firmware])], sockets)
    if device is not None:
        _fit_case_board(mesh, design, f"{name}.main", -.145, .105)
    elif fit_main:
        _fit_main_board(mesh, design, y)
    if banks:
        for k, (title, pins) in enumerate(banks):
            row = y+.031*(1-k)
            for j, pin in enumerate(pins):
                _socket(mesh,pin,(-.108+.015*j,row,-DEPTH))
            for j, (x, ink_y, pitch) in enumerate(board_layout.silk_text(title, .163, row, .005)):
                half = pitch*.5
                mesh.parts.append(_box(f"{name}.bank_{k}_{j}", (-x-half,ink_y-half,-DEPTH-.00024),
                                       (-x+half,ink_y+half,-DEPTH-.0002), "print-pad-white", role="panel-ink"))
    else:
        for k, pin in enumerate(connectors):
            _socket(mesh,pin,(-.141+.086*k,y,-DEPTH))
    if device is not None:
        import timing_card

        gate = timing_card.machine(crystal_hz=16_000_000, boot=True)
        _fit_case_board(mesh, gate, f"{name}.timing", -.145, .015, job=timing_card.layout(gate))
    else:
        _fit_timing_card(mesh, "timing", y, boot=True)
    return mesh, design


PROFILE_FIELDS = (
    ("frame_ms", "GPU MS", 2), ("shadow_ms", "SHADOW MS", 2), ("triangles_k", "KTRI", None),
    ("hdr_seconds", "HDR SEC", 2), ("lights", "LIGHTS", None), ("fps", "FPS", 2),
)

PHONG_UNITS = 5
#: the SHADER switch's positions, in the order the panel chip counts them (nodus phong_board.h PhongShader)
PHONG_SHADERS = ("Studio","Base","Cartoon","Auto")
#: Auto followed by the renderer's fixed levels (nodus phong_board.h phong_level_steps).
PHONG_QUALITY_POSITIONS = ("Auto", "0", "1", "2", "3", "4", "5", "6", "7")
#: the LAYERS switch's positions, in the panel chip's order: (the position's name, the layer it turns off, by the
#: name the raster row's own switches have; "" turns none off). nodus phong_board.h phong_layer_names is the same list.
PHONG_LAYERS = (("All",""),("No lamps","direct"),("No shadows","shadows"),("No specular","specular"),
                ("No sky light","skylight"),("No backdrop","background"),("No sky","sky"),("No blur","blur"),
                ("No lens","optics"),("No glass","glass"),("No glow","emission"),("Colour only","lighting"))
#: the MARKS switch's positions, in the panel chip's order: what the cartoon shader draws its shade with
#: (nodus phong_board.h phong_mark_mixes is the same list)
PHONG_MARKS = ("Dots","Fine dots","Big dots","Strokes","Leopard","Cheetah","Zebra","Tiger","Giraffe","Menagerie","Plain")
#: the Phong renderer's still spool board, its chips in stack order: (chip, the Nodus catalogue row the programmer burns)
STILL_SPOOL_CHIPS = (("spool","still_spool"),("bmp","frame_bmp"),("clone","tensor_clone"),("save","file_write"),
                     ("result","still_result"))
LIGHT_UNITS = 6


def phong_renderer():
    from blueprint_machine import FRAME_REQUEST, fiber_port
    import lab_instrument as lab
    import netplan
    import network
    import rest_chip
    import server_parts
    name = "phong-renderer"
    mesh, (_, cy), face = rack.rack_chassis(name, "Marble Studio Phong", "Native Phong drawing and HDR exposure.",
                                            units=PHONG_UNITS, depth=DEPTH, rated_w=55)

    def panel_print(tag, text, x, y, height):
        # The native shell draws the Fabricator's silkscreen pixels as ink
        # patches, so the panel legends need no text atlas at runtime.
        for index, (px, py, pitch) in enumerate(board_layout.silk_text(text,x,y,height)):
            half = pitch*.5
            mesh.parts.append(_box(f"{name}.{tag}_{index}", (px-half,py-half,face+.0002),
                                   (px+half,py+half,face+.00024), "print-pad-white", role="panel-ink"))

    panel_print("legend","MARBLE STUDIO / PHONG",0,cy+.085,.007)
    for i, (column, label, dot) in enumerate(PROFILE_FIELDS):
        x, y = -.157 + (i % 3)*.123, cy + (.056 if i < 3 else .014)
        digits = segment_display.field(name,column," "*5,x,y,face+.0003,height=.015,colour="blue",column=column)
        glyph_index = 0
        for part in digits:
            if digit := part.attributes.get("seven_segment"):
                glyph_index = digit["index"]
            if which := part.attributes.get("segment"):
                part.attributes["phong_segment"] = (5*i+glyph_index)*8 + ("abcdefg".index(which) if which != "dp" else 7)
        mesh.parts.extend(digits)
        mesh.parts.extend(segment_display.window(f"{name}.{column}", (x+.026,y), (.034,.010), face))
        panel_print(f"{column}_label",label,x+.026,y+.015,.005)
    controls = []
    # The FEED LANE switch: which video feed's settings the knobs show and set. Each feed (player, studio, map,
    # slime) keeps its own settings; on a switch the knobs' servos turn them to that feed's.
    # The SHADER switch above it: which scene shader draws that feed, and so which buffers its frame needs.
    # Studio is Marble Studio Phong; Base and Cartoon are the live shaders (spectral-analyzer live_*.glsl), there
    # only when the house's package carries them.
    for key, label, x, y, marks, detents in (
        ("shader","SHADER",.190,cy+.076,("STU","AUT"),PHONG_SHADERS),
        # The MARKS switch, across from it: what the cartoon shader draws its shade with (PHONG_MARKS).
        ("marks","MARKS",-.190,cy+.076,("DOT","OFF"),PHONG_MARKS),
        ("lane","FEED LANE",.190,cy+.030,("PLR","SLM"),("Player","Studio","Map","Slime")),
        ("manual_quality","FRAME LEVEL",-.190,cy+.030,("AUTO","7"),PHONG_QUALITY_POSITIONS),
    ):
        attrs = {"control_pointer":f"{name}.pointer_{key}","setting":key,"law_column":key,"control_label":label,
                 "control_role":"switch","control_positions":list(detents)}
        parts, lines = lab.knob(name,key,x,y,face+.0006,attrs)
        controls.append((key,parts[0].identity))
        mesh.parts.extend(parts)
        mesh.lines.extend(lines)
        panel_print(f"{key}_label",label,x,y-.022,.0045)
        panel_print(f"{key}_left",marks[0],x-.023,y,.0035)
        panel_print(f"{key}_right",marks[1],x+.023,y,.0035)
    for key, label, x, marks, detents in (
        ("ev","PREVIEW EV",-.180,("-","+"),()),
        ("coverage","SHADOWS",-.120,("FAST","FULL"),("Fast","Full")),
        ("softness","SHADOW FILTER",-.060,("HARD","SOFT"),()),
        ("aa","ANTIALIASING",.000,("OFF","8X"),("Off","2x","4x","8x")),
        # The frame's layers, flipped through one at a time: all of them, then each one off in turn, then the
        # surfaces' colour alone. Every shader takes the same switches (PHONG_LAYERS).
        ("layers","LAYERS",.060,("ALL","COLR"),tuple(label for label, _ in PHONG_LAYERS)),
        # How much of a room's lamp light the live shaders give every facing, as light off the room's own surfaces.
        ("bounce","LAMP BOUNCE",.120,("0","MAX"),()),
        # A camera feed is drawn only when its change key moved: FULL keys on everything the draw
        # reads, NARROW on the camera, the scene-change flag and the in-scene screens only.
        ("redraw","REDRAW KEY",.180,("FULL","NARR"),("Full","Narrow")),
    ):
        positions = {"control_positions":list(detents)} if detents else {}
        attrs = {"control_pointer":f"{name}.pointer_{key}","setting":key,"law_column":key,
                 "control_label":label,"control_role":"switch" if positions else "knob",**positions}
        center = cy-.054
        parts, lines = lab.knob(name,key,x,center,face+.0006,attrs)
        controls.append((key,parts[0].identity))
        mesh.parts.extend(parts)
        mesh.lines.extend(lines)
        panel_print(f"{key}_label",label,x,center-.022,.0045)
        panel_print(f"{key}_left",marks[0],x-.023,center,.0035)
        panel_print(f"{key}_right",marks[1],x+.023,center,.0035)
    fiber_port(mesh,"view",(-.068,cy,-DEPTH),(0,0,-1),"phong_view")
    fiber_port(mesh,"studio_view",(.050,cy,-DEPTH),(0,0,-1),"phong_studio_view")   # the studio head's feed
    fiber_port(mesh,"importance",(-.036,cy,-DEPTH),(0,0,-1),"phong_importance")
    fiber_port(mesh,"camera",(-.123,cy-.034,-DEPTH),(0,0,-1),"phong_status")
    fiber_port(mesh,"render_request",(-.087,cy-.034,-DEPTH),(0,0,-1),"render_timing_request")
    _socket(mesh,"gpu_work",(.076,cy,-DEPTH))
    _socket(mesh,"image_2",(-.123,cy,-DEPTH))
    _socket(mesh,"mixer_still",(-.095,cy,-DEPTH))
    slime_in = slime_machine._fiber(mesh,"slime_scene",.024,cy-.037,DEPTH)
    slime_out = cbin.dvi_d_panel(f"{name}.slime_video",(-.016,cy+.052,-DEPTH),(0,0,-1),(0,1,0))
    slime_out[2].attributes.update(face_normal=[0,0,-1])
    mesh.parts.extend(slime_out)
    recorder_out = cbin.dvi_d_panel(f"{name}.vcr_video",(.051,cy+.052,-DEPTH),(0,0,-1),(0,1,0))
    recorder_out[2].attributes.update(lab_vcr_dvi="out",face_normal=[0,0,-1])
    mesh.parts.extend(recorder_out)
    address = netplan.PortAddress(name, "net", network.mac(f"{name}.net"), 10,
                                 mode="static", ip=netplan.FAB.host(43), prefix=24, gateway=netplan.FAB.gateway)
    server_parts.fit_rj45(mesh, at=(.134,cy), address=address, services=({
        "method":"PUT", "path":"/images/spool", "type":"i64", "to":"resolve.image_3",
        "contract":"Inventory image identity. Queued background work. Input 3 has lowest priority.",
    },{
        "method":"PUT", "path":"/stills/spool", "type":"record", "to":"spool.order",
        "contract":"A still order: serial and Video Mixer feed (0 the Resident's camera). Spooled one at a time.",
    },{
        "method":"GET", "path":"/stills/result", "type":"record", "from":"spool.result",
        "contract":"The still: serial, feed, ok, then the still's BMP bytes. Each still is also saved to the house's stills.",
    }))
    nic = rest_chip.network_board(mesh.attributes["rest_manifest"])
    # The still spool board (STILL_SPOOL_CHIPS): programmed row chips on their own board, with the board's power and its
    # timing card; it asks the Video Mixer for the ordered feed's frame on its data cable, makes it a BMP, saves it with
    # Nodus's file write row and answers over the RJ45.
    record = rest_chip.SIGNALS["record"]
    spool_board = pcb.Board("still_spool",[
        pcb.Chip("spool","nodus",(pcb.Pin("order","in",record),pcb.Pin("result","state",record),
                 pcb.Pin("mixer_order","out",rest_chip.SIGNALS["i64"]),pcb.Pin("mixer_still","in",TENSOR)),
                 source="still_spool"),
        *(pcb.Chip(chip,"nodus",(),source=source) for chip, source in STILL_SPOOL_CHIPS[1:]),
    ],[])
    image_order = rest_chip.SIGNALS["i64"]
    scene = pcb.Chip("scene","nodus",(pcb.Pin("view","in",TENSOR),pcb.Pin("importance","in",TENSOR),
                     pcb.Pin("context","out",TENSOR),
                     pcb.Pin("slime_scene","in",slime_machine.GEOMETRY)),
                     source="nodus.studio.phong.scene")
    panel_signal = pcb.Signal("f64",1,1,120.,"render control")
    settings = ("ev","coverage","softness","aa","bounce","redraw","lane","shader","layers","marks")
    shade = pcb.Chip("shade","nodus",(pcb.Pin("context","in",TENSOR),pcb.Pin("linear","out",TENSOR),
                     pcb.Pin("sample","out",TENSOR),*(pcb.Pin(key,"in",panel_signal) for key in settings)),
                     source="nodus.studio.phong.raster",settings={"canvas":"phong"})
    resolve = pcb.Chip("resolve","nodus",(pcb.Pin("linear","in",TENSOR),pcb.Pin("gpu_work","out",TENSOR),
                       pcb.Pin("camera","in",TENSOR), pcb.Pin("frame","in",FRAME_REQUEST),
                       pcb.Pin("manual_quality","in",panel_signal),
                       pcb.Pin("image_2","in",image_order),pcb.Pin("image_3","in",image_order),
                       pcb.Pin("slime_video","out",FRAME_DESCRIPTOR), pcb.Pin("vcr_video","out",FRAME_DESCRIPTOR)),
                       source="nodus.studio.phong.exposure", settings={"image_inputs":{
                           "image_2":{"contract":"background inventory images","priority":2},
                           "image_3":{"contract":"background Ethernet image spool","priority":3},
                       }})
    panel = pcb.Chip("panel","nodus",(pcb.Pin("sample","in",TENSOR),
                     pcb.Pin("manual_quality","state",panel_signal),
                     *(pcb.Pin(key,"state",panel_signal) for key in settings)),source="nodus.studio.phong.panel")
    design = pcb.Machine(name,[pcb.Board("main",[scene,shade,resolve,panel],[
        pcb.Trace("scene.context",("shade.context",)), pcb.Trace("shade.linear",("resolve.linear",)),
        pcb.Trace("shade.sample",("panel.sample",)),
        pcb.Trace("panel.manual_quality",("resolve.manual_quality",)),
        pcb.Trace("rest.images.spool",("resolve.image_3",)),
        pcb.Trace("rest.stills.spool",("spool.order",)),
        *(pcb.Trace(f"panel.{key}",(f"shade.{key}",)) for key in settings),
    ]), nic, spool_board], [pcb.Connector("view","scene.view",f"{name}.view","lc-duplex"),
          pcb.Connector("importance","scene.importance",f"{name}.importance","lc-duplex"),
          pcb.Connector("camera","resolve.camera",f"{name}.camera","lc-duplex"),
          pcb.Connector("frame","resolve.frame",f"{name}.frame_header","idc"),
          pcb.Connector("image_2","resolve.image_2",f"{name}.image_2.flange",CONNECTOR),
          pcb.Connector("slime_scene","scene.slime_scene",slime_in,CONNECTOR),
          pcb.Connector("slime_video","resolve.slime_video",slime_out[2].identity,"dvi-d"),
          pcb.Connector("vcr_video","resolve.vcr_video",recorder_out[2].identity,"dvi-d"),
          pcb.Connector("net","phy.line",f"{name}.net","rj45"),
          pcb.Connector("mixer_still","spool.mixer_still",f"{name}.mixer_still.flange",CONNECTOR),
          pcb.Connector("gpu_work","resolve.gpu_work",f"{name}.gpu_work.flange",CONNECTOR),
          *[pcb.Connector(key,f"panel.{key}",part,"panel-control") for key, part in controls]],
          ribbons=[pcb.Ribbon("nic_link","network","main",4,carries={"rest.images.spool":2},ground=(1,4),
                              part=f"{name}.nic_link"),
                   pcb.Ribbon("spool_link","network","still_spool",4,carries={"rest.stills.spool":2},ground=(1,4),
                              part=f"{name}.spool_link")])
    mesh.parts.append(_box(f"{name}.still_spool",(.020,cy-.030,-.271),(.098,cy-.027,-.180),
                           "fr4-laminate",role="circuit-board"))
    mesh.parts.append(_box(f"{name}.spool_link",(.098,cy-.030,-.262),(.104,cy-.010,-.240),
                           "pvc-grey-light",role="internal-ribbon"))
    mesh.parts.append(_box(f"{name}.nic_link",(.102,cy-.032,-.285),(.122,cy-.008,-.263),
                           "pvc-grey-light",role="internal-ribbon"))
    mesh.parts.append(_box(f"{name}.main",(-.160,cy-.030,-.271),(.160,cy-.027,.095),
                           "fr4-laminate",role="circuit-board",pcb_machine=asdict(design)))
    # The standard timing card on the exposure chip's order outlet: frame
    # requests pass to the worker only on a turn its gate runs.
    import timing_card
    gate = timing_card.machine(crystal_hz=16_000_000)
    gate.boards[0].chips.append(pcb.Chip("packet", "nodus", (
        pcb.Pin("request", "in", FRAME_REQUEST), pcb.Pin("frame", "out", FRAME_REQUEST)),
        source="render_timing_card"))
    gate.connectors += [pcb.Connector("request", "packet.request", f"{name}.render_request", "lc-duplex"),
                        pcb.Connector("frame", "packet.frame", f"{name}.render_timing.J_IO", "idc")]
    job = timing_card.layout(gate)
    card = board_layout.board_mesh(job, f"{name}.render_timing",
                                   (-.120,cy+.006,-.200), (1,0,0), (0,0,1))
    card[0].attributes.update(pcb_machine=asdict(gate), render_timing_card=True)
    mesh.parts.extend(card)
    from machines import MachineLine

    timing_header = next(part for part in card if part.identity == f"{name}.render_timing.J_IO")
    pins = len(next(component.footprint.pads for component in job.design.components if component.ref == "J_IO"))
    frame_header = cbin.idc_header(f"{name}.frame_header", (-.050, cy-.027, -.160), (1, 0, 0), pins=pins)
    mesh.parts.extend(frame_header)
    ends = (timing_header, frame_header[0])
    axes = [part.attributes["box_axes"] for part in ends]
    mouths = [np.add(part.position, part.half_extent_m[2] * np.asarray(axis[2]))
              for part, axis in zip(ends, axes, strict=True)]
    ribbon = cbin.ribbon_cable(f"{name}.frame_ribbon", *mouths, (1, 0, 0), pins=pins, lift=.005, end_axes=axes)
    for part in ribbon:
        part.attributes["service_cable"] = "frame_ribbon"
    for part, end in zip(ribbon[:2], ends, strict=True):
        part.attributes["connected_to"] = end.identity
    ribbon[2].attributes["render_timing_link"] = {
        "from": timing_header.identity, "to": frame_header[0].identity,
        "fifo": {"slots": 4, "keep": 0}, "transport": "ribbon"}
    mesh.lines.append(MachineLine(f"{name}.frame_ribbon.link", timing_header.identity, frame_header[0].identity,
        constraint="flexible-cable", radius=.00045, circuit_identity="frame-request", material="ribbon-grey",
        attributes={"in_view": False, "jacket": ribbon[2].identity, "transport_domain": "digital-video"}))
    mesh.parts.extend(ribbon)
    # Servos behind the knobs: on a lane switch the board turns them to the feed's settings.
    import automation
    automation.fit(mesh)
    return mesh,design


MATERIAL_LIBRARY_UNITS = 2
#: the material library board's chips, in stack order: (chip, the Nodus catalogue row the programmer burns)
MATERIAL_LIBRARY_CHIPS = (("file","matlib_file"),("load","matlib_load"),("define","matlib_define"),
                          ("assign","matlib_assign"),("wear","matlib_wear"),("query","matlib_query"),
                          ("publish","matlib_publish"))


def material_library():
    """The material library server: every material's look (the Phong shader's records) and physics, and what every
    object is made of; it hands the rasters their tables and instance materials, and takes orders to define, assign,
    wear and query (Nodus house/material_library.h). Its rows are chips on its board, behind the board's power."""
    name = "material-library"
    mesh, (_, y), face = rack.rack_chassis(name, "MATERIAL LIBRARY", "MATERIAL LIBRARY", units=MATERIAL_LIBRARY_UNITS,
                                           depth=DEPTH, rated_w=45.)
    mesh.parts.append(print_labels.decal(f"{name}.legend", "MATERIAL LIBRARY", (-.15, y, face+.002),
                                        (1, 0, 0), (0, 0, 1), .004, ink="pad-white"))
    import rest_chip
    record = rest_chip.SIGNALS["record"]
    pins = {"define": (("order","in"),("receipt","out")), "assign": (("order","in"),("receipt","out")),
            "wear": (("order","in"),("receipt","out")), "query": (("order","in"),("answer","out")),
            "publish": (("tables","out"),("instance_materials","out"))}
    chips = [pcb.Chip(chip, "nodus", tuple(pcb.Pin(pin, flow, TENSOR if chip == "publish" else record)
                                           for pin, flow in pins.get(chip, ())),
                      source=source, settings={"canvas": "compute"})
             for chip, source in MATERIAL_LIBRARY_CHIPS]
    connectors = [pcb.Connector(f"{chip}_{pin}", f"{chip}.{pin}", f"{name}.{chip}_{pin}.flange", CONNECTOR)
                  for chip in ("define", "assign", "wear", "query") for pin, _ in pins[chip]]
    design = pcb.Machine(name, [pcb.Board("material_library", chips)], connectors)
    _fit_main_board(mesh, design, y)
    for k, connector in enumerate(connectors):
        _socket(mesh, connector.name, (-.141+.040*k, y, -DEPTH))
    _fit_timing_card(mesh, "timing", y, boot=True)
    return mesh, design


VIDEO_MIXER_UNITS = 2
LAB_TV_UNITS = 6
LAB_VCR_UNITS = 2
LAB_TV_PIXELS = (640, 360)


def video_mixer(*, relay=False, wired_head=False):
    import lab_instrument as lab
    import server_parts
    from video_buffer import FRAME_DESCRIPTOR, buffer_board, matrix_board

    name = "dt-video-mixer" if relay else "video-mixer"
    title = "DT Video Mixer" if relay else "Video Mixer"
    mesh, (_, cy), face = rack.rack_chassis(name, title, "Selects the routed video feed.",
                                           units=VIDEO_MIXER_UNITS, depth=DEPTH, rated_w=18)
    mesh.parts.append(server_parts._label(f"{name}.legend",title.upper(),-.065,cy+.029,face+.001,.005))
    routes = (
        ("shell_source", "SCREEN", -.157, ("Player","Studio","Map","Slime")),
        ("projector_source", "PROJECTOR", -.030, ("Player","Studio","Map","Slime","Blueprint")),
        ("tv_source", "TV", .103, ("Player","Studio","Map","Slime","Off")),
    )
    if relay:
        routes = (("dt_output_source", "OUTPUT", -.135, ("Slime","Aux","Off")),)
    elif wired_head:
        routes = (("shell_source", "SCREEN", -.157, ("Player","Studio")),
                  ("projector_source", "PROJECTOR", -.030, ("Player","Studio","Off")))
    for key, label, x, positions in routes:
        attrs = {"control_pointer":f"{name}.pointer_{key}","setting":key,"control_label":label,
                 "control_role":"switch","control_positions":list(positions)}
        parts, lines = lab.knob(name,key,x,cy,face+.0006,attrs)
        mesh.parts.extend(parts)
        mesh.lines.extend(lines)
        mesh.parts.append(server_parts._label(f"{name}.{key}_label",label,x-.019,cy+.018,face+.001,.003))
        for i, position in enumerate(positions):
            at = x+.032+(i%2)*.032
            mesh.parts.append(server_parts._label(f"{name}.{key}_{i}",position.upper(),at,cy-.009*(i//2),
                                                 face+.001,.0019))
    matrix = matrix_board(name, relay=relay, wired_head=wired_head)
    if relay:
        for contact, x, tags in (
            ("player_video", -.115, {"timing_slime_dvi":"in"}),
            ("studio_video", -.005, {}),
            ("shell_video", .115, {"slime_dvi":"out"}),
        ):
            plugs = cbin.dvi_d_panel(f"{name}.{contact}",(x,cy,-DEPTH),(0,0,-1),(0,1,0))
            plugs[2].attributes.update(face_normal=[0,0,-1], **tags)
            mesh.parts.extend(plugs)
    else:
        dvi_parts = cbin.dvi_d_panel(f"{name}.projector_video",(.13,cy,-DEPTH),(0,0,-1),(0,1,0))
        dvi_parts[2].attributes.update(live_video_direction="out",face_normal=[0,0,-1])
        mesh.parts.extend(dvi_parts)
    if not relay and not wired_head:
        tv_dvi = cbin.dvi_d_panel(f"{name}.tv_video",(.069,cy,-DEPTH),(0,0,-1),(0,1,0))
        tv_dvi[2].attributes.update(lab_tv_dvi="out",face_normal=[0,0,-1])
        mesh.parts.extend(tv_dvi)
        dvi_input = cbin.dvi_d_panel(f"{name}.map_video",(.006,cy,-DEPTH),(0,0,-1),(0,1,0))
        dvi_input[2].attributes.update(map_console_dvi="in",face_normal=[0,0,-1])
        mesh.parts.extend(dvi_input)
        slime_dvi = cbin.dvi_d_panel(f"{name}.slime_video",(-.115,cy,-DEPTH),(0,0,-1),(0,1,0))
        slime_dvi[2].attributes.update(slime_dvi="in",face_normal=[0,0,-1])
        mesh.parts.extend(slime_dvi)
    if wired_head:
        server_parts.fit_rj45(mesh, name="head", label="WIRED DISPLAY", serves=False, at=(.182,cy))
    house_mixer = not (wired_head or relay)
    _fit_case_board(mesh, matrix, f"{name}.main", -.145, .105,
                    fabricator=house_mixer, timing_video_matrix=relay)
    feeds = ("player","studio") if relay or wired_head else ("player","studio","map","slime")
    for index, feed in enumerate(feeds):
        buffer = buffer_board(signal=FRAME_DESCRIPTOR)
        x = -.145 + .095 * (index % 2)
        z = .035 - .070 * (index // 2)
        _fit_case_board(mesh, buffer, f"{name}.buffer_{feed}", x, z, fabricator=house_mixer,
                         **({"timing_video_feed":feed} if relay else {"video_feed":feed}))
    if house_mixer:
        _fit_timing_card(mesh, "timing", cy, boot=True)
    return mesh


def lab_tv():
    import lcd_display
    import server_parts

    name = "lab-tv"
    mesh, (_, y), face = rack.rack_chassis(name, "Lab TV", "DVI-D display for the Video Mixer.",
                                          units=LAB_TV_UNITS, depth=DEPTH, rated_w=28)
    parts, lines = lcd_display.lcd_module(name, 0., y+.006, face, pixels=LAB_TV_PIXELS,
        half=(.176,.099), source="lab-tv", column="video", layout="tft")
    mesh.parts.extend(parts)
    mesh.lines.extend(lines)
    mesh.parts.append(server_parts._label(f"{name}.legend","LAB TV  /  DVI",-.039,y-.116,face+.001,.005))
    dvi = cbin.dvi_d_panel(f"{name}.video",(.069,y,-DEPTH),(0,0,-1),(0,1,0))
    dvi[2].attributes.update(lab_tv_dvi="in",face_normal=[0,0,-1])
    mesh.parts.extend(dvi)
    receiver = pcb.Chip("receiver", "nodus", (pcb.Pin("video","in",FRAME_DESCRIPTOR),),
                        source="nodus.canvas_row")
    design = pcb.Machine(name,[pcb.Board("main",[receiver])],
                         [pcb.Connector("video","receiver.video",f"{name}.video","dvi-d")])
    _fit_main_board(mesh, design, y)
    _fit_timing_card(mesh, "timing", y, boot=True)
    return mesh


def lab_vcr():
    import lab_instrument as lab
    import server_parts

    name = "lab-vcr"
    mesh, (_, y), face = rack.rack_chassis(name, "Lab VCR", "DVI-D video recorder.",
                                          units=LAB_VCR_UNITS, depth=DEPTH, rated_w=18)
    label = server_parts._label
    mesh.parts.append(label(f"{name}.legend","LAB VCR",-.157,y+.025,face+.001,.005))
    dvi = cbin.dvi_d_panel(f"{name}.video",(.051,y,-DEPTH),(0,0,-1),(0,1,0))
    dvi[2].attributes.update(lab_vcr_dvi="in",face_normal=[0,0,-1])
    mesh.parts.extend(dvi)
    parts, lines = lab.knob(name,"codec",-.127,y,face+.0006,
        {"control_pointer":f"{name}.pointer_codec","setting":"codec","control_label":"FORMAT",
         "control_role":"switch","control_positions":["APNG","MJPEG"]})
    mesh.parts.extend(parts)
    mesh.lines.extend(lines)
    mesh.parts.append(label(f"{name}.codec_label","APNG / MJPEG",-.127,y-.022,face+.001,.0038))
    controls = [pcb.Connector("codec","recorder.codec",parts[0].identity,"panel-control")]
    for key, legend, x in (("record","REC",.072),("stop","STOP",.133)):
        button = _box(f"{name}.{key}",(x-.012,y-.007,face),(x+.012,y+.007,face+.005),
                      "black-nylon",role="control-button",setting=key,control_label=legend)
        mesh.parts.append(button)
        mesh.parts.append(label(f"{name}.{key}_label",legend,x-.011,y-.019,face+.001,.004))
        controls.append(pcb.Connector(key,f"recorder.{key}",button.identity,"panel-control"))
    setting = pcb.Signal("i64",1,1,60,"Recorder control")
    recorder = pcb.Chip("recorder","nodus",
                        (pcb.Pin("video","in",FRAME_DESCRIPTOR),pcb.Pin("codec","state",setting),
                         pcb.Pin("record","in",setting),pcb.Pin("stop","in",setting)),
                        source="nodus.studio.vcr")
    design = pcb.Machine(name,[pcb.Board("main",[recorder])],
                         [pcb.Connector("video","recorder.video",dvi[2].identity,"dvi-d"),*controls])
    _fit_main_board(mesh, design, y)
    _fit_timing_card(mesh, "timing", y, boot=True)
    return mesh


HDR_UNITS = 3
HDR_MONITOR_UNITS = 3
HDR_MONITOR_PIXELS = (640, 360)


def hdr_processor():
    import lab_instrument as lab

    name = "hdr"
    pins = (("linear", "in"), ("accumulator", "out"), ("hdr", "out"))
    mesh, design = _unit(name, "HDR", "nodus.studio.hdr", pins, tuple(key for key, _ in pins),
                         watts=30., units=HDR_UNITS, fit_main=False)
    firmware = design.boards[0].chips[0]
    front = next(part for part in mesh.parts if part.attributes.get("hull") == "front-panel")
    y, face = front.position[1], DEPTH
    for key, field, dtype, x, legend, stops in (
        ("normalization", "manual", "i64", -.06, "NORMALIZE", ("Peak", "Manual")),
        ("hdr_ev", "trim_ev", "f64", .09, "OUTPUT EV", ()),
    ):
        attrs = {"setting": key, "control_label": legend,
                 "control_role": "switch" if stops else "knob", "control_pointer": f"{name}.pointer_{key}"}
        if stops:
            attrs["control_positions"] = list(stops)
        parts, lines = lab.knob(name, key, x, y+.010, face+.006, attrs)
        firmware.pins += (pcb.Pin(field, "state", pcb.Signal(dtype, 1, 1, 120., legend)),)
        design.connectors.append(pcb.Connector(key, f"native.{field}", parts[0].identity, "panel-control"))
        mesh.parts.extend(parts)
        mesh.lines.extend(lines)
        for tag, text, px, py in (("label", legend, x, y-.021),
                                   ("left", stops[0].upper() if stops else "-", x-.035, y+.009),
                                   ("right", stops[1].upper() if stops else "+", x+.035, y+.009)):
            mesh.parts.append(print_labels.decal(f"{name}.{key}_{tag}", text, (px,py,face+.0062),
                                                (1,0,0), (0,0,1), .0045, ink="pad-white"))
    capture = lab.push_button(name, "capture", .165, y+.010, face+.006,
                              {"setting":"capture", "control_label":"Capture still", "control_role":"button"})
    firmware.pins += (pcb.Pin("capture", "state", pcb.Signal("i64", 1, 1, 120., "Capture one still")),)
    design.connectors.append(pcb.Connector("capture", "native.capture", capture.identity, "panel-control"))
    mesh.parts.extend((capture, print_labels.decal(f"{name}.capture_label", "CAPTURE", (.144,y-.021,face+.0062),
                                                  (1,0,0), (0,0,1), .0045, ink="pad-white")))
    _fit_main_board(mesh, design, y)
    return mesh, design


def hdr_monitors():
    import lcd_display

    mesh, (_, cy), face = rack.rack_chassis("hdr-monitors", "Exposure monitors", "Two LC display terminals.",
                                           units=2*HDR_MONITOR_UNITS, depth=DEPTH, rated_w=30.)
    boards = []
    for index, (layer, label) in enumerate((("hdr", "HDR OUTPUT"), ("linear", "LINEAR INPUT"))):
        name = f"{layer}-monitor"
        y = cy + (index-.5)*HDR_MONITOR_UNITS*.04445
        chip = pcb.Chip("native", "nodus", (pcb.Pin("image", "in", TENSOR),),
                        source=f"nodus.studio.hdr.{layer}_monitor", settings={"prototype": True, "canvas": "compute"})
        port = f"{mesh.identity}.{layer}_image"
        board = pcb.Machine(name, [pcb.Board("main", [chip])],
                            [pcb.Connector("image", "native.image", f"{port}.flange", CONNECTOR)])
        boards.append(board)
        _socket(mesh, f"{layer}_image", (-.14,y,-DEPTH))
        next(part for part in mesh.parts if part.identity == f"{port}.flange").attributes.update(
            compute_fiber_port="image", compute_fiber_owner=name)
        _fit_main_board(mesh, board, y)
        mesh.parts.append(print_labels.decal(f"{name}.legend", label, (-.15,y,face+.002),
                                            (1,0,0), (0,0,1), .0045, ink="pad-white"))
        parts, lines = lcd_display.lcd_module(name, .058, y, face,
            pixels=HDR_MONITOR_PIXELS, half=(.096,.054), source=f"rack-{layer}", column="image", layout="tft")
        mesh.parts.extend(parts)
        mesh.lines.extend(lines)
    _fit_timing_card(mesh, "timing", cy, boot=True)
    return mesh, boards


def light_machine():
    import lab_instrument as lab
    import netplan
    import network
    import rest_chip
    import server_parts

    name = "light"
    mesh, (_, y), face = rack.rack_chassis(name, "Light", "Optical FIFO and mesh light chamber.",
                                          units=LIGHT_UNITS, depth=DEPTH, rated_w=35)
    front, = (part for part in mesh.parts if part.attributes.get("hull") == "front-panel")
    front.attributes["in_view"] = False

    def panel(part, x, yy, half, material, **attrs):
        mesh.parts.append(cbin._box(f"{name}.{part}", (x, y+yy, face), half, np.eye(3), material, **attrs))

    panel("hinge", -.182, 0, (.019, .097, .009), "blackened_steel", front_control_face=True)
    panel("controls", .139, 0, (.062, .097, .009), "black_anodize")
    panel("top_trim", -.040, .087, (.124, .010, .009), "black_anodize")
    panel("bottom_trim", -.040, -.087, (.124, .010, .009), "black_anodize")
    panel("window", -.040, 0, (.124, .077, .003), "clear-glass", role="optical-window", light_surface=2)
    panel("pull", .062, 0, (.007, .056, .015), "nickel-plate")
    panel("exposure_controls", .0, -.112, (.200, .016, .009), "black_anodize")
    budget_controls = []
    for key, title, x, options in (
        ("light_limit","LIGHT LIMIT",-.096,["16","32","64","100","500"]),
        ("exposure_limit","EXPOSURE LIMIT",.058,["1","4","8","16","32","64","100"]),
    ):
        attrs = {"control_label":title,"control_role":"switch","setting":key,"law_column":key,
                 "control_positions":options,"control_pointer":f"{name}.pointer_{key}"}
        parts, lines = lab.knob(name,key,x,y-.112,face+.009,attrs)
        budget_controls.append((key,parts[0].identity))
        mesh.parts.extend(parts)
        mesh.lines.extend(lines)
        mesh.parts.append(print_labels.decal(f"{name}.{key}_legend",title,(x+.033,y-.125,face+.0092),
                                            (1,0,0),(0,0,1),.0038,ink="pad-white"))
    mesh.parts.append(_box(f"{name}.chamber", (-.162,y-.076,.045), (.082,y+.076,.051),
                           "black_matte_paint", role="optical-chamber"))
    mesh.parts.append(_box(f"{name}.drive", (-.141,y-.075,.201), (.010,y-.050,.275),
                           "aluminium", role="drive-sled", drive={"bay":0, "holds":"chamber-mesh"}))
    rate_step, = (step for key, *_, step in light_controls.CONTROLS if key == "rate")
    parts, lines = lab.knob(name, "rate", .147, y+.014, face+.009,
                            {"setting":"rate", "control_label":"Sweep rate",
                             "control_role":"knob", "control_step":rate_step,
                             "control_pointer":f"{name}.pointer_rate"})
    rate = parts[0]
    mesh.parts.extend(parts)
    mesh.lines.extend(lines)
    hold = lab.push_button(name, "hold", .147, y-.041, face+.009,
                           {"setting":"hold", "control_label":"Hold", "control_role":"button"})
    link = lab.push_button(name, "link", .147, y-.070, face+.009,
                           {"setting":"link", "control_label":"Route lookup"},
                           half=(.006,.004,.002))
    mesh.parts.extend((hold, link))
    for key, label, x, yy, size in (("title", "Light", .145, .062, .014),
                                     ("rate", "RATE", .120, -.013, .004),
                                     ("hold", "HOLD", .119, -.055, .004),
                                     ("link", "LINK", .102, -.070, .004),
                                     ("disk", "MESH DRIVE", -.110, -.087, .004)):
        for i, (px, py, pitch) in enumerate(board_layout.silk_text(label,x,y+yy,size)):
            mesh.parts.append(cbin._box(f"{name}.{key}_legend_{i}", (px,py,face+.0092),
                                       (pitch*.5,pitch*.5,.00002), np.eye(3), "print-pad-white",
                                       role="panel-ink"))
    # The installed mesh is a turned calibration optic with a deep central bore.
    mesh.parts.append(cbin._lathe(f"{name}.calibration_optic", (-.060,y+.012,.218), (.24,.17,1),
        [(z, radius) for z, radius in ((-.041,.018),(-.040,.030),(-.031,.045),(-.018,.055),
             (-.008,.052),(.001,.060),(.012,.053),(.025,.036),(.032,.021),(.030,.016),
             (.003,.012),(-.033,.012),(-.041,.018))],
        "nickel-plate", role="installed-mesh", light_surface=1, mesh_drive="chamber-mesh", segments=112))
    _socket(mesh, "ray_in", (-.145,y,-DEPTH))
    _socket(mesh, "ray_work", (-.100,y,-DEPTH))
    control_jack = light_controls.control_jack(mesh, (.043,y+.046,-DEPTH))
    address = netplan.PortAddress(name, "net", network.mac(f"{name}.net"), 10,
                                 mode="static", ip=netplan.FAB.host(41), prefix=24, gateway=netplan.FAB.gateway)
    server_parts.fit_rj45(mesh, at=(-.022,y), address=address,
        services=({"method":"GET", "path":"/phase", "type":"f64", "from":"optical.phase"},))

    optical = pcb.Chip("native", "nodus", (pcb.Pin("ray_in","in",TENSOR), pcb.Pin("ray_work","out",TENSOR),
        pcb.Pin("route_order","out",rest_chip.ROUTE_ORDER), pcb.Pin("route_reply","in",rest_chip.ROUTE_ORDER),
        pcb.Pin("hold","in",rest_chip.SIGNALS["bool"]), pcb.Pin("rate","in",rest_chip.SIGNALS["f64"]),
        pcb.Pin("link","in",rest_chip.SIGNALS["bool"]),
        pcb.Pin("controls","in",light_controls.SIGNAL),
        pcb.Pin("source_commands","in",light_controls.PROFILE_COMMAND),
        *(pcb.Pin(key,"state",rest_chip.SIGNALS["i64"]) for key, _ in budget_controls)),
        source="nodus.studio.light", bus=("mesh_disk",), settings={"canvas":"compute"})
    disk = pcb.memory_chip("mesh_disk", "disk", 1 << 30, image="chamber-mesh")
    network_board = rest_chip.network_board(mesh.attributes["rest_manifest"])
    phy = network_board.chips[0]
    phy.pins += (pcb.Pin("optical_order","in",rest_chip.ROUTE_ORDER),
                 pcb.Pin("optical_reply","state",rest_chip.ROUTE_ORDER))
    route_traces = [pcb.Trace("native.route_order", ("phy.optical_order",)),
                    pcb.Trace("phy.optical_reply", ("native.route_reply",))]
    bus = pcb.Ribbon("nic_link","main",network_board.name,10,
                     carries={"native.route_order":2,"phy.optical_reply":6}, ground=(1,5,9,10),
                     part=f"{name}.nic_link")
    sockets = [
        pcb.Connector(pin, f"native.{pin}", f"{name}.{pin}.flange", CONNECTOR)
        for pin in ("ray_in", "ray_work")]
    sockets.append(pcb.Connector("net","phy.line",f"{name}.net","rj45"))
    sockets.append(pcb.Connector("controls","native.controls",control_jack.identity,"db25"))
    sockets.extend(pcb.Connector(key,f"native.{key}",part,"panel-control")
                   for key, part in (*budget_controls, ("rate",rate.identity), ("hold",hold.identity),
                                     ("link",link.identity)))
    design = pcb.Machine(name, [pcb.Board("main", [optical, disk], route_traces),network_board], sockets, ribbons=[bus])
    mesh.parts.append(_box(bus.part, (-.057,y-.033,-.285), (-.038,y-.008,-.263),
                           "pvc-grey-light", role="internal-ribbon"))
    mesh.parts.append(_box(f"{name}.main", (-.173,y-.038,-.265), (.128,y-.035,.035),
                           "fr4-laminate", role="circuit-board", pcb_machine=asdict(design),
                           light_ethernet={"card":f"{name}.net", "ip":address.ip, "loopback":address.loopback[1]}))
    return mesh, design


def _rack_fiber_cords(doc, fifos, *, identity, title, contract, skip=None):
    ends = {(node.get("compute_fiber_owner", node["placement"]), node["compute_fiber_port"]): node
            for node in doc["nodes"] if node.get("compute_fiber_port")}
    harness = _machine(identity, title, "Point-to-point optical links inside the rack.")
    for lane, fifo in enumerate(fifos):
        if fifo.writer == skip:
            continue
        writer = ends[tuple(fifo.writer.split("."))]
        reader = ends[tuple(fifo.reader.split("."))]
        a, b = (np.asarray(end["reference_position"], dtype=float) for end in (writer, reader))
        name = f"link_{lane+1}"
        for side, at, end in (("a",a,writer),("b",b,reader)):
            plug = cbin.lc_plug(f"{name}.{side}", at, (0,0,-1), (0,1,0))
            plug[0].attributes.update(connected_to=end["identity"], direction=[0,0,-1],
                                      service_connector="lc-plug")
            for part in plug:
                part.attributes["service_cable"] = name
            harness.parts.extend(plug)
        reach = .064 + .011*lane
        route = cable_factory._fillet([
            a-(0.,0.,.027), a-(0.,0.,reach), b-(0.,0.,reach), b-(0.,0.,.027)], .023)
        wire = {"from":writer["identity"], "to":reader["identity"], "slots":fifo.slots,
                "keep":fifo.keep, "medium":CONNECTOR, "wire":"abstract-tensor"}
        if reader.get("delay_frames"):
            wire["delay_frames"] = reader["delay_frames"]
        harness.parts.append(cbin._tube(name, route, .0023, "fibre-aqua", role="compute-optical-fiber",
            home_module=CONNECTOR, service_cable=name, **{contract:wire}))
    return Placement(identity, harness, (0.,0.,0.))


def cable_kernel_unit(products):
    """Fit retained cable projection products to a powered 1U worker."""
    from pathlib import Path
    import led_parts
    jobs = [str(Path(product).resolve()) for product in products]
    if not jobs or len(jobs) != len(set(jobs)):
        raise ValueError("The cable worker needs distinct retained row products")
    pins = (("work", "in"), ("completed", "out"))
    unit, design = _unit("cable-kernel", "LINE DROOP", "nodus.law.worker",
                         pins, ("work", "completed"), watts=12., units=1, fit_main=False)
    chip = design.boards[0].chips[0]
    chip.settings["cable_products"] = jobs
    front = next(part for part in unit.parts if part.attributes.get("hull") == "front-panel")
    _fit_main_board(unit, design, front.position[1])
    for i, color in enumerate(("green",)*8 + ("amber",)*3 + ("red",)):
        lamp = led_parts.led(unit.identity, f"load_{i:02}", -.10 + .018*i,
                             .019, DEPTH, color, {"column": "batch_load", "threshold": (i+1)/12})
        lamp.attributes["cable_meter_segment"] = i
        unit.parts.append(lamp)
    return unit, design


def compute_rack(gpu_count=3, *, power_drop=None, cable_products=()):
    if not 0 <= gpu_count <= 6:
        raise ValueError("The library panel has six GPU fiber pairs")
    worker_pins = (("work", "in"), ("completed", "out"))
    cpu_pins = tuple((f"cpu_{i}_{pin}", flow)
                     for i in range(5 if cable_products else 6)
                     for pin, flow in (("work", "out"), ("completed", "in")))
    gpu_pins = tuple((f"gpu_{i}_{pin}", flow)
                     for i in range(6) for pin, flow in (("work", "out"), ("completed", "in")))
    order_pins = tuple((f"order_{i}", "in") for i in range(12))
    law_pins = (("law_0_work", "out"), ("law_0_completed", "in")) if cable_products else ()
    banks = tuple((title, tuple(pin for pin, _ in pins)) for title, pins in
                  (("CPU / LAW" if law_pins else "CPU", cpu_pins + law_pins),
                   ("GPU", gpu_pins), ("ORDERS", order_pins))
                  if pins)
    connectors = tuple(pin for _, pins in banks for pin in pins)
    library, library_board = _unit("tensor_library", "STATE TENSOR LIBRARY", "nodus.volunteer.library",
        (("control", "in"), ("payload", "in"), ("result", "out"), *cpu_pins, *gpu_pins, *order_pins, *law_pins),
        connectors, watts=65., units=3, banks=banks)
    cpu, cpu_board = _unit("cpu_worker", "CPU WORKER", "nodus.volunteer.work.cpu",
        worker_pins, ("work", "completed"), watts=240.)
    gpus = [_unit(f"gpu_worker_{i}", f"GPU WORKER {i}", "nodus.volunteer.work",
                 worker_pins, ("work", "completed"), watts=240., units=4, device=i)
            for i in range(gpu_count)]
    phong, phong_board = phong_renderer()
    materials, materials_board = material_library()
    mixer = video_mixer()
    tv = lab_tv()
    vcr = lab_vcr()
    light, light_board = light_machine()
    panel, panel_board = light_controls.panel(DEPTH)
    panel_front = next(part for part in panel.parts if part.attributes.get("hull") == "front-panel")
    _fit_timing_card(panel, "timing", panel_front.position[1], boot=True)
    hdr, hdr_board = hdr_processor()
    monitors, monitor_boards = hdr_monitors()
    workers = [("cpu_0",cpu_board), *((f"gpu_{i}", board) for i, (_, board) in enumerate(gpus))]
    cable = cable_kernel_unit(cable_products) if cable_products else None
    if cable:
        workers.append(("law_0", cable[1]))
    fibers = [pcb.Cable("phong-renderer.gpu_work", "tensor_library.order_0", slots=4),
              pcb.Cable("light.ray_work", "tensor_library.order_2", slots=4),
              pcb.Cable("hdr.accumulator", "linear-monitor.image", slots=2),
              pcb.Cable("hdr.hdr", "hdr-monitor.image", slots=2)]
    for tag, board in workers:
        fibers.extend((pcb.Cable(f"tensor_library.{tag}_work", f"{board.name}.work", slots=4),
                       pcb.Cable(f"{board.name}.completed", f"tensor_library.{tag}_completed", slots=4)))
    control_cable = pcb.Cable(f"{light_controls.NAME}.controls", "light.controls", slots=4)
    bench = pcb.Bench([library_board, *(board for _, board in workers), phong_board, light_board, panel_board,
                       hdr_board, *monitor_boards], [*fibers,control_cable])
    plan = pcb.plan(bench)

    def cords(doc):
        optical = _rack_fiber_cords(doc, plan.fifos, identity="compute_links", title="Compute optical links",
                                    contract="compute_fifo", skip=control_cable.writer)
        panel = next(fifo for fifo in plan.fifos if fifo.writer == control_cable.writer)
        return [optical, Placement("light_controls_link", light_controls.harness(doc, panel), (0.,0.,0.))]

    return crt_bench.racked_bench(
        "house-compute-rack", "Laboratory compute rack", "Addressed tensor state and native job workers.",
        5+LAB_TV_UNITS+LAB_VCR_UNITS+LIGHT_UNITS+PHONG_UNITS+MATERIAL_LIBRARY_UNITS+VIDEO_MIXER_UNITS+light_controls.UNITS+HDR_UNITS+2*HDR_MONITOR_UNITS+4*gpu_count+bool(cable),
        [[(board.name, gpu)] for gpu, board in gpus] +
        ([[("cable-kernel", cable[0])]] if cable else []) +
        [[("cpu_worker", cpu)], [("tensor_library", library)], [("phong-renderer",phong)],
         [("material-library",materials)], [("video-mixer",mixer)],
         [("lab-tv",tv)], [("lab-vcr",vcr)],
         [("light",light)], [(light_controls.NAME,panel)], [("hdr",hdr)],
         [("hdr_monitors",monitors)]], [],
        rack_style="open", keep_order=True, extras=cords, power_drop=power_drop, aux_strips=("wall",),
        aux_loads={"video-mixer":0,"lab-tv":0,"lab-vcr":0,"material-library":0},
        ring_fitted=("cpu_worker", "tensor_library", "material-library", "video-mixer", "lab-tv", "lab-vcr",
                     light_controls.NAME,
                     "hdr", "hdr_monitors", *(board.name for _, board in gpus),
                     *(("cable-kernel",) if cable else ())))


def timing_rack(*, power_drop=None):
    dt, dt_board = slime_machine.dt_system(DEPTH)
    slime, slime_board = slime_machine.core(DEPTH)
    geometry, geometry_board = slime_machine.geometry(DEPTH)
    mixer = video_mixer(relay=True)
    plan = pcb.plan(pcb.Bench([dt_board, slime_board, geometry_board], [
        pcb.Cable("slime-core.state", "slime-geometry.state", slots=2),
        pcb.Cable("dt-system.step_out", "slime-core.step_in", slots=4),
        pcb.Cable("slime-core.metrics_out", "dt-system.metrics_in", slots=4),
    ]))

    def cords(doc):
        return [_rack_fiber_cords(doc, plan.fifos, identity="timing_links",
                                  title="Timing rack optical links",contract="slime_fifo")]

    return crt_bench.racked_bench(
        "house-timing-rack", "Laboratory DT rack", "Managed time, attached laws and a local video mixer.",
        4 + slime_machine.DT_UNITS + slime_machine.CORE_UNITS + slime_machine.GEOMETRY_UNITS + VIDEO_MIXER_UNITS,
        [[("dt-system",dt)], [("slime-core",slime)], [("slime-geometry",geometry)], [("dt-video-mixer",mixer)]],
        [], rack_style="open", keep_order=True, extras=cords, power_drop=power_drop, aux_strips=("wall",),
        aux_loads={"dt-system":0,"slime-core":0,"slime-geometry":0,"dt-video-mixer":0})


def installed_compute(graph):
    """Read the placed boards and cable ends from the assembled house."""
    boards = {}
    manufactured = []
    links = []
    matrix = None
    video_buffers = {}
    for node in graph["nodes"]:
        identity = node["identity"]
        board = node.get("pcb_machine")
        if board and board["name"] == "video-matrix" and not node.get("timing_video_matrix"):
            matrix = identity
        if feed := node.get("video_feed"):
            video_buffers[feed] = {"board": identity, "circuit": board}
        if board and any(chip["settings"].get("canvas") in ("compute","phong")
                         for card in board["boards"] for chip in card["chips"]):
            boards[identity] = board
            if node.get("fabricated"):
                manufactured.append(identity)
        if fifo := node.get("compute_fifo"):
            rack = identity.rsplit("/", 2)[0]
            links.append({**fifo, "cable": identity,
                          "from": f"{rack}/{fifo['from']}", "to": f"{rack}/{fifo['to']}"})
    if not boards:
        return None
    rack, = {identity.rsplit("/", 2)[0] for identity in boards}
    light = next((node for node in graph["nodes"] if node.get("light_ethernet")), None)
    panel = next((node["light_panel_link"] for node in graph["nodes"] if node.get("light_panel_link")), None)
    if panel:
        panel = {**panel, **{end:f"{rack}/{panel[end]}" for end in ("from","to")}}
    map_video = next(({"jacket":node["identity"],**node["map_console_video"]}
                      for node in graph["nodes"] if node.get("map_console_video")), None)
    slime_video = next(({"jacket":node["identity"],**node["slime_video"]}
                        for node in graph["nodes"] if node.get("slime_video")), None)
    slime = {node["slime_board"]: node["identity"] for node in graph["nodes"] if node.get("slime_board")}
    if slime:
        if core := slime.get("slime-core"):
            slime["circuit"] = next(node["pcb_machine"] for node in graph["nodes"] if node["identity"] == core)
        slime["rack"] = slime["dt-system"].rsplit("/",2)[0]
        slime["mixer"], = (node["identity"] for node in graph["nodes"] if node.get("timing_video_matrix"))
        slime["buffers"] = {node["timing_video_feed"]:node["identity"]
                             for node in graph["nodes"] if node.get("timing_video_feed")}
        slime["video"] = next(({"jacket":node["identity"],**node["timing_slime_video"]}
                                for node in graph["nodes"] if node.get("timing_slime_video")), None)
        slime["links"] = [{"jacket":node["identity"], **node["slime_fifo"]}
                          for node in graph["nodes"] if node.get("slime_fifo")]
    tv_video = next(({"jacket":node["identity"],**node["lab_tv_video"]}
                     for node in graph["nodes"] if node.get("lab_tv_video")), None)
    if tv_video:
        tv_video["board"], = (node["identity"] for node in graph["nodes"]
                              if node.get("pcb_machine", {}).get("name") == "lab-tv")
    vcr_video = next(({"jacket":node["identity"],**node["lab_vcr_video"]}
                      for node in graph["nodes"] if node.get("lab_vcr_video")), None)
    if vcr_video:
        vcr_video["board"], = (node["identity"] for node in graph["nodes"]
                               if node.get("pcb_machine", {}).get("name") == "lab-vcr")
    meter = sorted((node["cable_meter_segment"], node["identity"]) for node in graph["nodes"]
                   if "cable_meter_segment" in node)
    return {"identity": rack, "boards": boards, "fabricated": manufactured, "links": links, "slime":slime,
            "cable_meter": [identity for _, identity in meter],
            "video_matrix": {"board":matrix,"buffers":video_buffers,"map_video":map_video,"slime_video":slime_video,"tv_video":tv_video,"vcr_video":vcr_video} if matrix else None,
            "light_panel": panel,
            "light": {**light["light_ethernet"],
                      "card": light["identity"].rsplit("/", 1)[0] + "/" + light["light_ethernet"]["card"]} if light else None}

# ---- manufactured products declared beside their definition (manufacture.py: make / model / version / lot / batch)
import manufacture  # noqa: E402

# the compute and timing racks' machines
manufacture.declare_catalogue("compute-rack", ('cpu_worker', 'gpu_worker_0', 'gpu_worker_1', 'gpu_worker_2', 'hdr', 'hdr-monitor', 'hdr-monitors', 'linear-monitor', 'lab-tv', 'lab-vcr', 'light', 'phong-renderer', 'video-mixer', 'dt-system', 'dt-video-mixer', 'slime-core', 'slime-geometry', 'tensor_library'), make="Studio", version="2", lot="chassis-sheet-1",
                              batch="0", made_by=manufacture.FABRICATOR["assembler"])
