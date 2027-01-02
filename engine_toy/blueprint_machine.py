"""The house's rear-projection Blueprint machine and its LC fiber plant."""
from collections import defaultdict
from dataclasses import asdict
from math import cos, radians, sin

import numpy as np

import cable_factory
import connector_bin as cbin
import ic_parts
import pcb
import print_labels
import structural_rows
from house_trenches import FLOOR_LANES, floor_service_route, rack_route, fit_data_drops
from geometry_feed import REGION_BYTES, REGION_PAYLOAD, SERVICES, placed_ports
from light_table_parts import _contact, _machine
from light_table_scene import Placement, compose
from room_parts import _box
from video_buffer import FRAME_DESCRIPTOR, VIDEO, buffer_board


PIXELS = (3840, 2160)
FIBER = pcb.Signal("i64", 1, 1, 60, "AbstractTensor")
FRAME_REQUEST = pcb.Signal("f64", 5, 1, 60, "Frame width, height, redraw, sequence and feed")


def fiber_port(machine, name, at, normal, purpose, *, identity=None):
    parts = cbin.lc_adapter(identity or f"{machine.identity}.{name}", at, normal, (0, 1, 0), caps=False)
    # Use the actual port face, independent of the adapter body's inset.
    parts[0].attributes.update(blueprint_fiber=purpose)
    parts[1].attributes.update(fiber_face=purpose, face_normal=list(normal))
    machine.parts.extend(parts)


def video_port(machine, at, normal, direction):
    parts = cbin.dvi_d_panel(f"{machine.identity}.dvi", at, normal, (0, 1, 0))
    parts[2].attributes.update(dvi_direction=direction, face_normal=list(normal))
    machine.parts.extend(parts)


def interior_design_chip():
    """The passive object store, shared by the desk and rack-mounted library."""
    return pcb.Chip("interior_design", "nodus",
        (pcb.Pin("class_changes", "in", pcb.Signal("bool", 65536, 1, 60., "changed cells of a class's object")),
         pcb.Pin("changes", "out", pcb.Signal("bool", 65536, 1, 60., "changed cells of the reference copy"))),
        source="nodus.studio.interior_design")


def blueprint_machine():
    name = "blueprint-projector"
    machine = _machine(name, "Blueprint drafting desk", "Upward rear projection and reference library.")

    def box(part, low, high, material, **attrs):
        p = _box(f"{name}.{part}", low, high, material, **attrs)
        machine.parts.append(p)
        return p

    # Local screen coordinates run across the desk, up the slope, and out of the diffuser.
    angle = radians(25)
    right = (1, 0, 0)
    up = np.array((0, sin(angle), -cos(angle)))
    normal = np.array((0, cos(angle), sin(angle)))
    origin = np.array((0, 1.19, 0))
    axes = (right, up, normal)

    def desk_point(x, y, depth):
        return origin + x*np.asarray(right) + y*up + depth*normal

    def desk_part(part, x, y, depth, half, material, **attrs):
        p = cbin._box(f"{name}.{part}", desk_point(x,y,depth), half, axes, material, **attrs)
        machine.parts.append(p)
        return p

    box("foot", (-.60,.020,-.38), (.60,.070,.32), "black_anodize", home_module=name)
    for side in (-1, 1):
        x = side*.51
        box(f"pedestal_{side}", (x-.078,.070,-.34), (x+.078,1.09,.01), "black_matte_paint")
    box("optics_floor", (-.425,.265,-.38), (.425,.285,.075), "black_anodize")
    box("optics_rear", (-.425,.285,-.38), (.425,1.09,-.36), "black_anodize")
    box("optics_front", (-.425,.285,.055), (.425,.84,.075), "black_anodize")
    for side in (-1, 1):
        x = side*.417
        box(f"optics_side_{side}", (x-.010,.285,-.36), (x+.010,.97,.055), "black_anodize")
        desk_part(f"deck_rail_{side}", side*.611, 0, -.064, (.029,.417,.027), "black_matte_paint")
    for side in (-1, 1):
        desk_part(f"oak_edge_{side}", side*.614, 0, -.013, (.037,.423,.033), "studio-oak")
    desk_part("rear_edge", 0, .363, -.013, (.578,.060,.033), "studio-oak")
    desk_part("control_rail", 0, -.367, -.014, (.578,.056,.026), "black_anodize")
    desk_part("diffuser", 0, 0, 0, (.578,.325,.005), "display-screen", role="display-screen",
              display={"source": "blueprint-projection", "pixels": list(PIXELS),
                       "medium": "upward rear-projection diffuser"})

    # Fold the horizontal light path beneath the rear diffuser.
    mirror = origin - .44*normal
    y = mirror[1]
    box("lamp_house", (-.17,y-.068,-.372), (.17,y+.068,-.303), "blackened_steel", role="lamp-housing")
    box("slide_carrier", (-.146,y-.071,-.303), (.146,y+.071,-.287), "black_anodize", role="slide-carrier")
    box("slide", (-.035,y-.023,-.287), (.035,y+.023,-.286), "clear-glass", role="projection-transparency")
    for part, z, radius, mat in (("lens_tube",-.284,.060,"black_anodize"),
                                 ("projection_lens",-.250,.053,"clear-glass")):
        machine.parts.append(cbin._lathe(f"{name}.{part}", (0,y,z), (0,0,1),
            [(0,0),(0,radius),(.014,radius),(.014,0)], mat, role=part))
    mirror_normal = np.array((0.,0.,1.)) - normal
    mirror_normal /= np.linalg.norm(mirror_normal)
    machine.parts.append(cbin._box(f"{name}.fold_mirror", mirror, (.27,.111,.003),
        (right,np.cross(mirror_normal, right),mirror_normal), "aluminum_mirror", role="first-surface-mirror"))
    for action, label, x in (("map","MAP",-.45), ("reference","REFERENCE",-.27), ("previous","PREV",-.09),
                             ("next","NEXT",.09), ("publish","SYNC",.27), ("wall","WALL",.45)):
        desk_part(action, x, -.369, .017, (.044,.017,.006), "black_anodize",
                  role="control-button", blueprint_control=action, control_half_m=[.044,.017])
        machine.parts.append(print_labels.decal(f"{name}.{action}_label", label,
            desk_point(x,-.369,.023), right, normal, .008, ink="pad-white"))
    machine.parts.append(print_labels.decal(f"{name}.legend", "BLUEPRINT  /  REAR PROJECTION",
        desk_point(0,.374,.020), right, normal, .014, ink="pad-white"))
    firmware = pcb.Chip("blueprint_state", "nodus",
        (pcb.Pin("map", "out", FIBER), pcb.Pin("channel", "state", FIBER),
         pcb.Pin("reference", "state", FIBER)), source="nodus.studio.blueprint.publish")
    transmitter = pcb.Chip("video_tx", "nodus", (pcb.Pin("frame", "out", VIDEO),),
                           source="nodus.studio.blueprint.video_tx")
    geometry = pcb.Chip("geometry_index", "nodus", (pcb.Pin("bounds", "out", FIBER), pcb.Pin("backup", "out", FIBER)),
                        source="nodus.studio.geometry.bounds")
    # The interior design layer: the house's objects, a table per class with every instance as columns (bulletin
    # object-register-2026-12-17), each class announcing its changes on its own cable. It holds the reference copy of
    # every object, beside the geometry the Blueprint already sources, and sends each new reference copy on as a delta.
    interior = interior_design_chip()
    design = pcb.Machine(name, [pcb.Board("main", [firmware, transmitter, geometry, interior])],
                         [pcb.Connector("fiber", "blueprint_state.map", f"{name}.fiber", "lc-duplex"),
                          pcb.Connector("dvi", "video_tx.frame", f"{name}.dvi", "dvi-d"),
                          pcb.Connector("bounds", "geometry_index.bounds", f"{name}.bounds", "lc-duplex"),
                          pcb.Connector("backup", "geometry_index.backup", f"{name}.backup", "lc-duplex")])
    from blueprint_structure import SLOTS, expansion_design
    from board_layout import SLOT_SEAT, edge_slot

    design = expansion_design(design)
    board = box("main", (.179,.576,-.310), (.414,.579,-.082), "fr4-laminate",
                role="circuit-board", pcb_machine=asdict(design))
    cover = box("card_cage", (.151,.548,-.331), (.422,.575,-.059), "aluminium")
    machine.lines.append(_contact(f"{name}.card_mount", cover.identity, board.identity))
    for (slot, label, contract), x in zip(SLOTS,(.24,.355),strict=True):
        footprint = edge_slot(contract.contacts)
        half_x,half_z = (value*.001 for value in footprint.body)
        y,z = .579,-.18
        gap = .0009
        for side,low,high in (("front",gap,half_z),("rear",-half_z,-gap)):
            body = box(f"{slot}_{side}", (x-half_x,y,z+low),
                       (x+half_x,y+.001*footprint.height,z+high),"black-nylon",role="pcb-slot")
            machine.lines.append(_contact(f"{body.identity}.fixed",board.identity,body.identity))
        box(slot,(x-half_x,y,z-gap),(x+half_x,y+.001*SLOT_SEAT,z+gap),"black-nylon",role="pcb-slot",
            expansion_slot={"board":board.identity,"accepts":contract.identity,"installed":False,
                            "footprint":footprint.name,"contacts":len(footprint.pads),
                            "contract":contract.contract()})
        for pad in footprint.pads:
            px,pz = x+.001*pad.x,z+(-gap if pad.y<0 else gap)
            box(f"{slot}.contact_{pad.number}",(px-.00034,y+.003,pz-.00016),
                (px+.00034,y+.008,pz+.00016),"gold-plate")
        machine.parts.append(print_labels.decal(f"{name}.{slot}_label",label,
            (x-.025,y+.0002,z+.017),(1,0,0),(0,1,0),.003,ink="pad-white"))
    fiber_port(machine, "fiber", (.32,.53,-.38), (0,0,-1), "blueprint")
    fiber_port(machine, "bounds", (.37,.53,-.38), (0,0,-1), "desk_bounds")
    fiber_port(machine, "backup", (.41,.53,-.38), (0,0,-1), "desk_backup")
    video_port(machine, (.22,.54,-.38), (0,0,-1), "out")
    # Front-access sockets fit below the control rail and clear the projection beam.
    desk_part("room_plans",.425,.368,.018,(.123,.033,.008),"black_anodize",
              role="control-button",room_planning_key=True)
    machine.parts.append(print_labels.decal(f"{name}.plans_label","ROOM PLANS",
        desk_point(.425,.369,.027),right,normal,.014,ink="pad-white"))
    panel = box("structural_panel", (-.32,.842,.294), (.32,1.008,.317), "black_anodize",
                role="expansion-panel")
    machine.lines.append(_contact(f"{name}.structural_panel_mount", panel.identity, f"{name}.control_rail"))
    for stage, x in zip(structural_rows.STAGES, (-.21,0.,.21), strict=True):
        prefix = f"{name}.structure_{stage}"
        carrier = box(f"structure_{stage}.board", (x-.084,.869,.317), (x+.084,.968,.320),
                      "fr4-laminate", role="circuit-board", pcb_machine=asdict(structural_rows.board(stage)),
                      blueprint_structural_socket=stage)
        socket, seat = ic_parts.zif(f"{prefix}.socket", (x,.912,.320), pins=24, locked=False)
        card = ic_parts.dip(f"{prefix}.insert", ic_parts.seat_at(seat, ic_parts.ROW_DIP_PINS),
                            pins=ic_parts.ROW_DIP_PINS, marking=stage.upper())
        socket[0].attributes["exposed_chip_socket"] = {
            "board": carrier.identity, "chip": card[0].identity, "label": f"Blueprint {stage} socket",
        }
        machine.parts.extend((*socket, *card, print_labels.decal(
            f"{prefix}.label", stage.upper(), (x,.983,.317), (1,0,0), (0,0,1), .009, ink="pad-white")))
        machine.lines.append(_contact(f"{prefix}.carrier_mount", panel.identity, carrier.identity))
        if stage in ("integrity", "breakage"):
            import board_layout
            import timing_card

            timer = timing_card.machine(crystal_hz=16_000_000)
            parts = board_layout.board_mesh(timing_card.layout(timer), f"{name}.timer_{stage}",
                                           (x-.04,.585,-.281), (1,0,0), (0,0,1))
            parts[0].attributes.update(pcb_machine=asdict(timer), structural_timer=stage, period_s=10.)
            machine.parts.extend(parts)
    return machine


def ceiling_projector():
    name = "ceiling-projector"
    machine = _machine(name, "Ceiling projector", "DVI-D input and a fixed lens for the lab study wall.")

    def box(part, low, high, material, **attrs):
        machine.parts.append(_box(f"{name}.{part}", low, high, material, **attrs))

    box("ceiling_plate", (-.115,-.019,-.087), (.115,0,.087), "black_anodize")
    box("hanger", (-.029,-.263,-.029), (.029,-.019,.029), "black_anodize")
    box("case", (-.195,-.378,-.183), (.195,-.252,.150), "washer-enamel")
    box("lens_baffle", (-.105,-.365,.150), (.105,-.264,.157), "black_matte_paint")
    machine.parts.append(cbin._lathe(f"{name}.lens", (0,-.314,.157), (0,0,1),
        [(0,0),(0,.044),(.034,.044),(.034,0)], "clear-glass", role="projection-lens"))
    # Start the depth view beyond the housing and the front element.
    box("exit_pupil", (-.001,-.315,.198), (.001,-.313,.199), "black_matte_paint",
        render_primitive=False, wall_projector=True)
    video_port(machine, (.093,-.312,-.183), (0,0,-1), "in")
    receiver = pcb.Chip("video_rx", "nodus", (pcb.Pin("frame", "in", VIDEO),
                                              pcb.Pin("live", "in", FRAME_DESCRIPTOR)),
                        source="nodus.studio.blueprint.video_rx")
    design = pcb.Machine(name, [pcb.Board("input", [receiver])],
                         [pcb.Connector("dvi", "video_rx.frame", f"{name}.dvi", "dvi-d"),
                          pcb.Connector("live", "video_rx.live", f"{name}.live", "dvi-d")])
    live_socket = cbin.dvi_d_panel(f"{name}.live",(-.082,-.312,-.183),(0,0,-1),(0,1,0))
    live_socket[2].attributes.update(live_video_direction="in",face_normal=[0,0,-1])
    machine.parts.extend(live_socket)
    box("input", (-.135,-.358,-.161), (.135,-.355,.032), "fr4-laminate",
        role="circuit-board", pcb_machine=asdict(design))
    buffer = buffer_board()
    box("buffer", (-.135,-.338,-.161), (-.075,-.335,-.101), "fr4-laminate",
        role="circuit-board", pcb_machine=asdict(buffer))
    return machine


def projection_wall():
    machine = _machine("projection-wall", "Lab study wall", "Matte white wall area for the ceiling projector.")
    machine.parts.append(_box("projection-wall.face", (-1.18,-.66375,0), (1.18,.66375,.012),
                              "white-stucco", wall_projection_surface=True))
    return machine


def install_fiber(document):
    """Use one strand for the Blueprint feed and a passive panel for rack drops."""
    nodes = document["nodes"]
    endpoints = {n["fiber_face"]: n for n in nodes if n.get("fiber_face")}
    if not {"blueprint", "walk_collide"} <= endpoints.keys():
        return
    machine = _machine("house-fiber", "House fiber", "Duplex LC backbone and a dedicated Blueprint strand.")
    a, b = (endpoints[name] for name in ("blueprint", "walk_collide"))
    trench = "trench_contract" in document
    trench_runs = 0
    geometry_links={f"geometry_{service}":service for service in SERVICES}
    geometry_ports=placed_ports(nodes)

    # Only complete, independent snapshots can supersede a pending packet.
    # Layout, pose deltas and commands must remain ordered. Each camera feed has its own Phong view fiber: a view is a
    # snapshot of one feed, and one latest-only fiber for two feeds let each feed's view replace the other's.
    latest = set(geometry_links)
    policies = {name: cable_factory.optical_fifo(latest=True) for name in latest}
    policies["camera_status"] = {"slots": 2, "keep": 0}
    outlet_reach = {"ai_control": .118, "ai_receiver": .145, "camera_status": .127, "frame_orders": .147}

    def policy(name):
        return policies.setdefault(name, cable_factory.optical_fifo())

    def plug(name, side, at, axis, target):
        parts = cable_factory.optical_plug(f"{name}.{side}",at,axis,(0,1,0),policy(name))
        parts[0].attributes.update(connected_to=target, direction=list(axis),service_connector="lc-plug")
        for part in parts:
            part.attributes["service_cable"] = name
        machine.parts.extend(parts)

    def cord(name, ends, at, thru, *, in_trench=False, updates=None):
        nonlocal trench_runs
        left, right = [np.asarray(p, dtype=float) for p in at]
        raceway=None
        if trench and not updates:
            # Keep patches inside one chassis or rack off the house trunks.
            if in_trench or ends[0].split("/")[:2]!=ends[1].split("/")[:2]:
                raceway,routed=rack_route(document,*thru,level="floor" if in_trench else None)
                if raceway:
                    thru=routed
        if in_trench and trench and not raceway:
            entry, exit = thru
            offset = (trench_runs%9-4)*.005
            trench_runs += 1
            thru = floor_service_route(document,entry,exit,"data",lane_offset_m=offset)
            raceway="floor-trench.data"
        if updates and trench and (lab := document["rooms"].get("clinical_lab")) and document.get("site"):
            start,end=thru
            lane=SERVICES.index(updates["service"])
            trench_z,trench_y,*_=FLOOR_LANES["data"]
            offset=(lane-1)*.007
            exterior_x=lab["at_m"][0]+lab["size_m"][0]+.36+lane*.035
            exit=(exterior_x,trench_y,trench_z+offset)
            burial=document["site"]["grade_y_m"]-.42-lane*.035
            yard=[exit,(exterior_x,burial,exit[2]),(exterior_x,burial,end[2]),
                  (end[0],burial,end[2]),end]
            thru=[*floor_service_route(document,start,exit,"data",lane_offset_m=offset),*yard[1:]]
            duct_pts=cable_factory._fillet(yard[:-1]+[np.asarray(end)-[0,.075,0]],.035)
            machine.parts.append(cbin._tube(f"{name}.yard_duct",duct_pts,.011,"pvc-pipe-blue",
                                           role="optical-fiber-conduit",service_layer="data"))
            raceway="yard-geometry-data"
        if raceway and ("floor" in raceway or updates):
            fit_data_drops(document,machine,name,thru)
        points = cable_factory._fillet([left, *thru, right], .035)
        optical={"from":ends[0],"to":ends[1],"transport":"nodus-fifo","duplex":True,"fifo":policy(name)}
        if updates: optical["updates"]=updates
        machine.parts.append(cbin._tube(name, points, .0023, "fibre-aqua", role="optical-fiber",
            service_cable=name, service_raceway=raceway, optical_fiber=optical))

    contact = []
    for role, n in (("blueprint", a), ("walk", b)):
        p, axis = np.asarray(n["reference_position"]), np.asarray(n["face_normal"])
        plug("blueprint_strand",role,p,axis,n["identity"])
        contact.append((p+.027*axis,p+.106*axis))
    (p,via_p),(q,via_q) = contact
    cord("blueprint_strand",(a["identity"],b["identity"]),(p,q),(via_p,via_q),in_trench=True)

    for index, (name, start, end) in enumerate((
        ("geometry_bounds", "desk_bounds", "filter_bounds"), ("geometry_pose", "walk_pose", "filter_pose"),
        ("camera_view", "camera_view", "filter_view"), ("camera_plan", "filter_plan", "camera_plan"),
        ("camera_backup", "desk_backup", "camera_backup"), ("walk_override", "filter_override", "walk_override"),
        ("phong_view", "camera_phong", "phong_view"),
        ("phong_studio_view", "camera_phong_studio", "phong_studio_view"),
        ("resident_order", "resident_order", "walk_resident_order"),
        ("resident_receipt", "walk_resident_receipt", "resident_receipt"),
        ("resident_avatar", "walk_avatar_pose", "avatar_projector_pose"),
        ("resident_service_request", "resident_service_request", "bridge_request"),
        ("resident_service_response", "bridge_response", "resident_service_response"),
        ("ai_control", "ai_walk", "game_io_ai_in"),
        ("ai_receiver", "game_io_ai_out", "walk_ai"),
        ("camera_groups", "camera_groups", "filter_groups"),
        ("shadow_views", "camera_shadow_views", "filter_shadow_views"),
        ("shadow_masks", "filter_shadow_masks", "camera_shadow_masks"),
        ("emissive_importance", "filter_importance", "camera_importance"),
        ("phong_importance", "camera_phong_importance", "phong_importance"),
        *((f"geometry_{service}",f"geometry_{service}_out",f"geometry_{service}_in") for service in SERVICES),
        ("camera_status", "camera_status", "phong_status"),
        ("frame_orders", "camera_frame_orders", "render_timing_request"),
    )):
        if start not in endpoints or end not in endpoints:
            continue
        left, right = endpoints[start], endpoints[end]
        leads = []
        for suffix, node in (("tx", left), ("rx", right)):
            seat, axis = np.asarray(node["reference_position"]), np.asarray(node["face_normal"])
            plug(name,suffix,seat,axis,node["identity"])
            reach = outlet_reach.get(name, .118 if name in geometry_links or index >= 14 else .105 + .024 * index)
            leads.append((seat + .027*axis, seat + reach*axis))
        (p, via_p), (q, via_q) = leads
        updates=None
        if name in geometry_links:
            publisher,out=geometry_ports.get(left["identity"],(None,None))
            receiver,inp=geometry_ports.get(right["identity"],(None,None))
            if out!="out" or inp!="in":
                raise ValueError(f"{name}: expected a wired geometry snapshot publisher and receiver")
            updates={"service":geometry_links[name],**policy(name),"bytes":REGION_BYTES,
                     "payload":REGION_PAYLOAD,"publisher":publisher,"receiver":receiver}
        cord(name,(left["identity"],right["identity"]),(p,q),(via_p,via_q),
             in_trench=start.startswith("desk_"),updates=updates)

    # Mount a patch point behind the laboratory rack. Rack rooms without an
    # optical switch get passive wall drops.
    origin = np.asarray(b["reference_position"])
    patch = origin + np.array((-.18,.38,0.))
    machine.parts.append(_box("distribution_panel", patch+(-.020,-.14,-.032), patch+(.006,.030,.032),
                              "black_anodize", role="fiber-patch-panel"))
    grouped = defaultdict(list)
    for n in nodes:
        if n.get("hull") == "front-panel" and n.get("rack"):
            grouped[n.get("room_id") or n.get("home_room") or n["placement"]].append(n)
    for index, (room, panels) in enumerate(sorted(grouped.items())):
        if room not in document.get("rooms", {}) and not room.startswith("lab_"):
            continue
        anchor = sorted(panels, key=lambda n: n["identity"])[0]
        bridges = [n for n in nodes if n.get("switch_port", {}).get("backbone_drop")
                   and (n.get("room_id") or n.get("home_room") or n["placement"]) == room]
        out = patch + np.array((.010,-index*.026,0.))
        if bridges:
            endpoint = bridges[0]
            end = np.asarray(endpoint["reference_position"])
            # Adapter axes are ordered across, up, into the panel.
            normal = -np.asarray(endpoint["box_axes"][2])
            end += normal*.008
            identity = endpoint["identity"]
        else:
            end = np.asarray(anchor["reference_position"], dtype=float) + (.30,-.10,.0)
            normal, identity = (0,0,1), f"house_fiber/{room}_drop"
            machine.parts.extend(cbin.lc_adapter(f"{room}_drop",end,normal,(0,1,0),caps=False))
        machine.parts.extend(cbin.lc_adapter(f"trunk_{index}",out,(1,0,0),(0,1,0),caps=False))
        name = f"trunk_{index}_cord"
        origin = f"house_fiber/trunk_{index}"
        plug(name,"a",out,(1,0,0),origin)
        plug(name,"b",end,normal,identity)
        lead = end + .028*np.asarray(normal)
        start = out + (.028,0,0)
        cord(name,(origin,identity),(start,lead),(out+(.095,0,0),end+.095*np.asarray(normal)),
             in_trench=True)

    add = compose([Placement("house_fiber", machine, (0,0,0))])
    nodes.extend(add["nodes"])
    document["edges"].extend(add["edges"])
    for n in add["nodes"]:
        if line := n.get("optical_fiber"):
            updates=line.get("updates",{})
            document["edges"].append({"identity": n["identity"]+".link", "a": line["from"], "b": line["to"],
                "constraint": "flexible-cable", "transport_domain": "optical", "in_view": False,
                "jacket": n["identity"], **updates})


def install_projection_cable(document):
    _install_dvi(document,"dvi_direction","projection_cable","dvi_video","Blueprint DVI-D cable")
    _install_dvi(document,"live_video_direction","live_projection_cable","live_projection_video","Live DVI-D cable")
    _install_dvi(document,"map_console_dvi","map_console_dvi","map_console_video","Map Console DVI-D cable",
                 rack_run=True)
    _install_dvi(document,"timing_slime_dvi","timing_slime_dvi","timing_slime_video",
                 "Slime to DT mixer DVI-D cable", rack_run=True, pixels=(640,360))
    _install_dvi(document,"slime_dvi","slime_dvi","slime_video","DT mixer to house mixer DVI-D cable", rack_run=True,
                 pixels=(640,360))
    _install_dvi(document,"lab_tv_dvi","lab_tv_dvi","lab_tv_video","Lab TV DVI-D cable", rack_run=True,
                 pixels=(640,360))
    _install_dvi(document,"lab_vcr_dvi","lab_vcr_dvi","lab_vcr_video","Lab VCR DVI-D cable", rack_run=True,
                 pixels=(640,360))


def _install_dvi(document,direction_key,placement,record,title,*,rack_run=False,pixels=(1920,1080)):
    endpoints = {n[direction_key]: n for n in document["nodes"] if n.get(direction_key)}
    if endpoints.keys() != {"out", "in"}:
        return
    a, b = (endpoints[direction] for direction in ("out", "in"))
    machine = _machine(placement,title,"Video between racks." if rack_run else "Ceiling raceway run to the projector.")
    leads = []
    for direction, n in (("desk", a), ("ceiling", b)):
        center, normal = np.asarray(n["reference_position"]), np.asarray(n["face_normal"])
        axes = (np.cross((0,1,0), normal), (0,1,0), normal)
        plug = cbin._box(f"{direction}_dvi_shell", center + .013*normal,
                         (.018,.007,.013), axes, "black_matte_paint", role="dvi-plug")
        plug.attributes.update(connected_to=n["identity"], service_cable="dvi")
        if rack_run:
            plug.attributes.update(direction=list(normal), service_connector="dvi-plug")
        machine.parts.append(plug)
        leads.append(center + .026*normal)
    start, end = leads
    raceway=None
    if not rack_run or a["identity"].split("/")[:2]!=b["identity"].split("/")[:2]:
        entry=start+.065*np.asarray(a["face_normal"])
        exit=end+.065*np.asarray(b["face_normal"])
        raceway,routed=rack_route(document,entry,exit,level="ceiling" if not rack_run else None)
    if raceway:
        if raceway.endswith("/floor.data"):
            fit_data_drops(document,machine,"dvi",routed)
        path=[start,*routed,end]
    elif rack_run:
        rear = min(start[2],end[2])-.145
        height = max(start[1],end[1])+.10
        path = [start,(start[0],start[1],rear),(start[0],height,rear),
                (end[0],height,rear),(end[0],end[1],rear),end]
    else:
        ceiling = end[1]+.29
        path = [start, start+.04*np.asarray(a["face_normal"]),
                (start[0],ceiling,start[2]+.04), (end[0],ceiling,start[2]+.04),
                (end[0],ceiling,end[2]-.06), (end[0],end[1],end[2]-.06), end]
    points = cable_factory._fillet(path,.025)
    machine.parts.append(cbin._tube("dvi", points, .004, "black_matte_paint", role="dvi-cable",
        service_cable="dvi",service_raceway=raceway,
        **{record:{"from": a["identity"], "to": b["identity"], "format": "DVI-D", "pixels": list(pixels)}}))
    add = compose([Placement(placement, machine, (0,0,0))])
    document["nodes"].extend(add["nodes"])
    jacket, = (n for n in add["nodes"] if n.get(record))
    document["edges"].append({"identity": jacket["identity"]+".link", "a": a["identity"], "b": b["identity"],
        "constraint": "flexible-cable", "transport_domain": "digital-video", "in_view": False,
        "jacket": jacket["identity"]})

# ---- manufactured products declared beside their definition (manufacture.py: make / model / version / lot / batch)
import manufacture  # noqa: E402

manufacture.declare_catalogue("blueprint", ('blueprint-projector',), make="Studio", version="1", lot="chassis-sheet-1",
                              batch="0", made_by=manufacture.FABRICATOR["assembler"])
