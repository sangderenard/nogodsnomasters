"""Room-sized Machine Sim assemblies and their site placement."""
import math
from dataclasses import replace

import connector_bin as cbin
from studio_arch import arch_wall, divider_dimmer
from flash_parts import monolight
from home_services import DRAIN_STACK_XZ, FLOOR_DRAIN_XZ, HUB_STACKS, install_home_services
from house_garden import gardens, lot_bounds, utility_court
from house_trenches import install_trenches
from hot_light_parts import fresnel
from house_config import HousePlan, customize_room
from house_program import (basement_program, ensuite, front_drive, office_furnishings, vestibule)
from house_terrain import TOPSOIL_DEPTH_M, graded_heights, raise_tiles, surface_heave, yard_tiles
import numpy as np
from house_lab import BAY_BACK, BAY_FRONT, dyno_train, lab_rack_row, pit_bounds
from house_parts import (
    FLOOR_DEPTH, HOUSE_BACK, HOUSE_FRONT, add_bay_window, add_room_wall, bathroom, bedroom_partition, domestic_room,
    bookcase, dining_table, exterior_wall, garage, pitched_roof, room_light, service_floor, shop_light,
)
from in_wall_parts import BOX_HEIGHT, BOX_WIDTH, in_wall_branch
from light_modifiers import hung_head, softbox
from light_table_parts import _machine
from light_table_scene import Placement, compose, yaw
from modular_assembly import AssembledMachine
from power_room_parts import (
    CUTAWAY_DEPTH, CUTAWAY_DIVIDER, CUTAWAY_HEIGHT, CUTAWAY_LEFT, CUTAWAY_RIGHT,
    power_room,
)
from room_parts import _box
from studio_mounts import on_stand, on_tripod
from studio_service_parts import install_services, photo_cords
from studio_room_parts import (
    DARK_BACK, DARK_DEPTH, DARK_FRONT, DARK_WIDTH, LANDING_WIDTH, dark_studio, fixture_source,
    floor_opening, party_wall, product_stage, stairs_and_landing, straight_flight, studio_flash,
    studio_camera_head, technical_pendant,
)

GRADE = CUTAWAY_HEIGHT + .16
STUDIO_HEIGHT = 3.14
DWELLING_X = CUTAWAY_RIGHT+DARK_WIDTH+LANDING_WIDTH
STUDIO_FRONT_EXTENSION = 2.35
LAB_ENTRY_WALL = 1.30          # where the rumpus room's wall divides between the control room's door and the lab's
PHOTO_SLEEVE = (4.54,4.96,.032,.365)
SIGNAL_SLEEVE = (1.47,1.69,.035,.24)
HOUSE_SUN = {"direction":[-.32,-.88,-.35],"color_linear":[1.55,1.42,1.22]}
EQUIPMENT_SHELL = {"floor_right", "carpet", "rear_right", "return_right",
                   "studio_ceiling", "cut_base_right"}
EQUIPMENT_CONTENTS = {"synth_rack", "scope_cabinet", "fabricator_rack", "photo_cabinet",
                      "lamp_table", "leg_lamp", "tungsten_feed"}


def _assembled(identity, label, document, **metadata):
    document.update(identity=identity, label=label, automation=False, **metadata)
    return AssembledMachine(identity, label, label, document)


def _owner(identity):
    placement, _, part = identity.partition("/")
    if placement in {"partition", "portal"} or part.startswith("power-room-conduit.load"):
        return "basement_services"
    if (placement in EQUIPMENT_CONTENTS or placement.startswith("baffle_")
            or part.rpartition(".")[2] in EQUIPMENT_SHELL
            or part.startswith(("power-room-wall.outlet_", "power-room-conduit.branch_",
                                "power-room-conduit.cord_"))):
        return "equipment"
    return "generator"


def _hub_stack_openings(machine,name,width,bottom,top,back,front,material):
    positions=[(x-CUTAWAY_LEFT,z) for x,z in HUB_STACKS]
    divisions=[0.,*((a[0]+b[0])/2 for a,b in zip(positions,positions[1:])),width]
    for i,(x,z) in enumerate(positions):
        clearance=.054
        floor_opening(machine,f"{name}_{i}",(divisions[i],divisions[i+1],bottom,top,back,front),
                      (x-clearance,x+clearance,z-clearance,z+clearance),material)


def basement_rooms(*, door_open_deg=78.0, cable_paths=None, stair_access=False, studio_service=False,
                   technical_work=False,lab_racks=None,rear_draft=None,assembler_station=False):
    """Package the existing utility, rack and cable assembly at room-local origins."""
    source = power_room(cutaway=True, door_open_deg=door_open_deg, cable_paths=cable_paths).document
    lab_racks=lab_racks or {}
    relocated=set()
    for key,(target_x,target_z) in lab_racks.items():
        selected=[n for n in source["nodes"] if n["identity"].startswith(key+"/")
                  and not n["identity"].startswith(key+"/speaker_")]
        if not selected:
            continue
        ids={n["identity"] for n in selected}
        relocated.update(ids)
        if key == "scope_cabinet":
            from crt_bench import cabinet_bench
            rack = cabinet_bench(power_drop=CUTAWAY_HEIGHT,speakers=False,binder=True,live_lcd=True,rear_draft=rear_draft)
        else:
            from fabricator import fabricator_rack, placeable_fabricator_rack
            rack_factory = placeable_fabricator_rack if assembler_station else fabricator_rack
            rack = rack_factory(power_drop=CUTAWAY_HEIGHT)
        contents = compose([Placement(key,rack,(0,0,0))])
        for node in contents["nodes"]:
            node["home_room"] = "clinical_lab"
        yield Placement(f"lab_{key}",_assembled(key,rack.label,contents),(target_x,0,target_z))
    groups = {"generator": ("Generator room", CUTAWAY_LEFT, CUTAWAY_DIVIDER - CUTAWAY_LEFT),
              "equipment": ("Equipment room", CUTAWAY_DIVIDER, CUTAWAY_RIGHT - CUTAWAY_DIVIDER),
              "basement_services": ("Basement party wall and services", CUTAWAY_DIVIDER, None)}
    ownership = {node["identity"]: _owner(node["identity"]) for node in source["nodes"]}
    for name, (label, x, width) in groups.items():
        nodes = [node for node in source["nodes"] if ownership[node["identity"]] == name]
        removed = {n["identity"] for n in nodes if n["identity"].startswith((
            "exhaust/","meter/","conduit/power-room-conduit.mast","conduit/power-room-conduit.service"))}
        removed.update(relocated)
        if lab_racks:
            removed.update(n["identity"] for n in nodes if n["identity"].startswith((
                "conduit/power-room-conduit.cord_1","conduit/power-room-conduit.cord_2")))
        if name == "equipment":
            lamp_feed = {key: f"contents/{value}" if key in ("source", "destination") else value
                         for key, value in source["lamp_feed"].items()} if source.get("lamp_feed") else None
            if stair_access:
                removed.add("shell/cutaway-shell.return_right")
            sleeve = studio_service and photo_cords(f"{name}/contents/{n['identity']}" for n in nodes
                                                    if n["identity"] not in removed)
            if sleeve:
                removed.add("shell/cutaway-shell.studio_ceiling")
            for side in ("left","right"):
                removed.update(n["identity"] for n in nodes
                               if n["identity"].startswith(f"scope_cabinet/speaker_{side}/"))
        else:
            lamp_feed = None
            if name == "generator":
                removed.update(n["identity"] for n in nodes
                               if n["identity"].startswith("shell/cutaway-shell.utility_ceiling_"))
                removed.add("shell/cutaway-shell.floor_left")
        inside = {n["identity"] for n in nodes} - removed
        edges = [edge for edge in source["edges"] if edge["a"] in inside and edge["b"] in inside]
        nodes = [n for n in nodes if n["identity"] in inside]
        contents = _assembled(f"{name}-contents", label, {"nodes": nodes, "edges": edges})
        placements = [Placement("contents", contents, (-x,0,0))]
        if width is not None:
            facade=_machine("basement-facade","Basement facade","Exterior wall at the basement perimeter.")
            finish="utility-plaster" if name=="generator" else "white-stucco"
            add_room_wall(facade,"front",width,0,CUTAWAY_DEPTH,0,CUTAWAY_HEIGHT,finish,cutaway_hidden=True)
            placements.append(Placement("facade",facade,(0,0,0)))
        if name == "generator":
            roof=_machine("utility-vent-roof","Utility vent roof opening","Sanitary vent penetration in the rear chase.")
            _hub_stack_openings(roof,"section",width,CUTAWAY_HEIGHT,CUTAWAY_HEIGHT+.15,-.115,
                                CUTAWAY_DEPTH,"utility-plaster")
            floor=_machine("generator-floor","Generator hub slab","Slab with a floor-drain opening.")
            dx,dz=FLOOR_DRAIN_XZ
            dx-=x
            floor_opening(floor,"deck",(0,width,-.15,0,0,CUTAWAY_DEPTH),
                          (dx-.044,dx+.044,dz-.044,dz+.044),"reference-gray")
            chase=_machine("utility-service-chase","Two-by-six service chase","Framing around the sanitary stack.")
            vx=DRAIN_STACK_XZ[0]-x
            for label,q in (("left",vx-.10),("right",vx+.10)):
                chase.parts.append(_box(f"utility-service-chase.{label}",(q-.019,0,-.06),(q+.019,CUTAWAY_HEIGHT,.08),
                                        "pine-framing"))
            placements.extend((Placement("drain_floor",floor,(0,0,0)),Placement("vent_roof",roof,(0,0,0)),
                               Placement("service_chase",chase,(0,0,0))))
        if name == "equipment":
            if stair_access:
                header=_machine("equipment-portal-head","Equipment portal head","Wall above the basement portal.")
                add_room_wall(header,"east",width,0,CUTAWAY_DEPTH,CUTAWAY_HEIGHT,GRADE,
                              "house-plaster",name="portal_head")
                placements.append(Placement("portal_head",header,(0,0,0)))
            placements.append(Placement("rack_task_fixture", hung_head(modifier="softbox", studio_light=7,
                                        power_stops=-3, size=(.85,.34), depth=.16, grid_cell=.075),
                                        (2.56, CUTAWAY_HEIGHT-.035, 2.74)))
            placements.append(Placement("technical_pendant",technical_pendant(work_mode=technical_work),
                                        (3.07,CUTAWAY_HEIGHT,1.48)))
            if sleeve:
                ceiling = _machine("equipment-ceiling","Equipment ceiling","Slab with an aligned service sleeve.")
                floor_opening(ceiling,"section",(0,width,CUTAWAY_HEIGHT,CUTAWAY_HEIGHT+.11,-.115,CUTAWAY_DEPTH),
                              PHOTO_SLEEVE,"white-stucco")
                placements.append(Placement("ceiling",ceiling,(0,0,0)))
            shelf_x,shelf_y = 4.07,1.73
            shelf = _machine("speaker-shelf","Bookshelf above lighting control","Shelf and wall brackets.")
            shelf.parts.append(_box("speaker-shelf.deck",(shelf_x-.36,shelf_y-.045,.022),
                                    (shelf_x+.36,shelf_y,.58),"studio-oak"))
            for i,dx in enumerate((-.24,.24)):
                shelf.parts.append(_box(f"speaker-shelf.bracket_{i}",(shelf_x+dx-.02,shelf_y-.19,.019),
                                        (shelf_x+dx+.02,shelf_y-.045,.28),"black_anodize"))
            placements.append(Placement("speaker_shelf",shelf,(0,0,0)))
            for side, dx in (("left",-.174),("right",.174)):
                prefix = f"scope_cabinet/speaker_{side}/"
                owned = sorted(n for n in removed if n.startswith(prefix))
                if not owned:
                    continue        # no scope cabinet placed: no monitors to shelve
                ids = set(owned)
                parts = [n for n in source["nodes"] if n["identity"] in ids]
                lines = [e for e in source["edges"] if e["a"] in ids and e["b"] in ids]
                baffle = next(n for n in parts if n["identity"].endswith(".baffle"))
                a = baffle["reference_position"]
                offset = (shelf_x+dx-a[0],shelf_y,.528-a[2])
                speaker = _assembled(f"room-speaker-{side}",f"{side.title()} monitor",{"nodes":parts,"edges":lines})
                placements.append(Placement(f"speaker_{side}",speaker,offset))
        local = compose(placements)
        paths = [node["identity"].split("/") for node in local["nodes"]]
        children = sorted({path[1] if path[0] == "contents" else path[0] for path in paths})
        room = None if width is None else {"size_m": [width, CUTAWAY_HEIGHT, CUTAWAY_DEPTH],
                                          "level": "basement", "contents": children}
        machine = _assembled(f"basement-{name}", label, local, room=room, lamp_feed=lamp_feed)
        yield Placement(name, machine, (x, 0, 0))


def rear_yard():
    """The screened service court over the utility hub."""
    m = _machine("rear-yard", "Generator service court", "Brick exhaust screen, service paving and garden storage.")
    width = CUTAWAY_DIVIDER - CUTAWAY_LEFT

    def slab(name, low, high, material):
        m.parts.append(_box(f"{m.identity}.{name}", low, high, material))

    for prefix,y0,y1,material in (("soil",-.104,-.025,"yard-subsoil"),("turf",-.025,0,"yard-turf")):
        _hub_stack_openings(m,prefix,width,y0,y1,-.11,CUTAWAY_DEPTH,material)
    # the court's turf is the generator room's roof: floor of the path the court opens on
    for part in m.parts:
        if part.identity.startswith("rear-yard.turf_"):
            part.attributes["garden_zone"]="front_path"
    # a flange round each pipe that comes up through it, over the turf's hole
    for i,(x,z) in enumerate(HUB_STACKS):
        x-=CUTAWAY_LEFT
        slab(f"pipe_collar_{i}",(x-.075,-.004,z-.075),(x+.075,.004,z+.075),"galvanized-steel")
        m.parts[-1].attributes.update(role="pipe-collar",garden_zone="front_path")
    utility_court(m,width)
    return m


# Where the photo set stands: (x, z) on the room's floor, z from the rear wall.
# CLOSE is the set as it fits the 4.48 m deep room on its own.  OPEN is the same
# set in the house's 10.4 m room, laid out by the Marble Studio's own rule
# (marble_light_placement.js, marble_room.js): the subject 3.1/7.1 of the way
# up the room, the keys 25 degrees either side of the camera and well out in
# front, the kickers 45 degrees behind, the background light on the floor behind
# the stage climbing the wall.  Yaw is each light's bearing to the subject.
# `throw` is what the longer distances ask of the lights: the keys' lens towards
# spot, and the flashes a stop up.
STUDIO_SETS = {
    "close": {"stage":(3.12,1.60),"camera":(3.12,3.29),"oblique":(4.39,2.94,44),
              "key_left":(1.19,2.26,109),"key_right":(5.08,2.26,-109),"fill":(4.85,1.10,-54),
              "kicker_left":(1.61,.57,66),"kicker_right":(4.60,.57,-66),
              "background":(1.45,1.27,133,11),"background_y":1.135,
              "sweep":(1.70,4.50),"sweep_run":1.56,"overhead":.16,
              "key_tilt":-13,"key_flood":.57,"flash_stops":-2,"key_y":1.963},
    "open": {"stage":(3.12,4.46),"camera":(3.12,7.96),"oblique":(4.99,6.40,44),
             "key_left":(1.60,7.72,155),"key_right":(4.64,7.72,-155),"fill":(1.10,6.60,137),
             "kicker_left":(1.17,2.51,45),"kicker_right":(5.07,2.51,-45),
             "background":(3.12,2.56,180,29),"background_y":.515,
             "sweep":(1.345,4.895),"sweep_run":3.95,"overhead":.16,
             "key_tilt":-13,"key_flood":.20,"flash_stops":-1,"key_y":2.10},
}

# The set's movable equipment, by placement names.  A stand is two units: "<unit>"
# is its legs, "<unit>_head" the mast and everything the mast carries: a lamp with its
# tilting bracket, a camera with its geared head and panoramic mount.  The stage,
# its underlight and the underlight's cradle are one unit.
# unit: (stand, carried, (placement, part) whose centre is the face)
STUDIO_STANDS = {
    "camera": ("camera_tripod", ("camera_geared_head", "camera_panorama", "camera_plate", "studio_camera"), ("studio_camera", ".front_glass")),
    "oblique": ("oblique_tripod", ("oblique_geared_head", "oblique_panorama", "oblique_plate", "oblique_camera"), ("oblique_camera", ".front_glass")),
    "key_left": ("key_left_stand", ("key_left_bracket", "key_left"), ("key_left", "fresnel.lens")),
    "key_right": ("key_right_stand", ("key_right_bracket", "key_right"), ("key_right", "fresnel.lens")),
    "fill": ("fill_stand", ("fill_bracket", "fill_head", "fill_modifier"), ("fill_modifier", ".front_diffuser")),
    "kicker_left": ("kicker_left_stand", ("kicker_left_bracket", "kicker_left"), ("kicker_left", ".front_diffuser")),
    "kicker_right": ("kicker_right_stand", ("kicker_right_bracket", "kicker_right"), ("kicker_right", ".front_diffuser")),
    "background": ("background_stand", ("background_bracket", "background"), ("background", "fresnel.lens")),
}
STUDIO_STAGE = ("product_stage", "underlight", "underlight_support")
STUDIO_STAGE_FOOT = ("underlight_support", "underlight-stand.base")
STUDIO_STAND_FOOT = "light_table.tripod.hub"
STUDIO_MAST = ("light_table.tripod.mast", "light_table.tripod.mast_top", "light_table.tripod.column_tail",
               "light_table.tripod.column_screw")


def studio_units(graph, room="photo_studio/"):
    """Each movable unit of the set as it stands in `graph`: its parts, its as-built
    point (the floor under a stand's pole, or a head's face) and its bearing, atan2(x, z)
    in degrees from the foot to the face, or along the lens of a camera whose pupil is
    over the foot.  No set, no units."""
    nodes = [(n["identity"][len(room):], n) for n in graph["nodes"] if n["identity"].startswith(room)]
    if not nodes:
        return []
    parts = [name for name, _ in nodes]
    parts += [e["identity"][len(room):] for e in graph.get("edges", ()) if e["identity"].startswith(room)]

    def one(placement, ending):
        node, = (n for name, n in nodes if name.startswith(placement + "/") and name.endswith(ending))
        return node

    def foot(node):
        x, y, z = (float(v) for v in node["reference_position"])
        return [x, y - float(node["body_half_extent_m"][1]), z]

    def unit(name, members, at, yaw_deg):
        return {"unit": name, "members": [room + part for part in members], "at": at, "yaw_deg": yaw_deg}

    result = [unit("stage", [p for p in parts if p.split("/")[0] in STUDIO_STAGE],
                   foot(one(*STUDIO_STAGE_FOOT)), 0.0)]
    for name, (stand, carried, face) in STUDIO_STANDS.items():
        mast = {f"{stand}/{part}" for part in STUDIO_MAST}
        legs = [p for p in parts if p.split("/")[0] == stand and p not in mast]
        head = [p for p in parts if p.split("/")[0] in carried or p in mast]
        pole = one(stand, STUDIO_STAND_FOOT)["reference_position"]
        ground = min(foot(n)[1] for part, n in nodes if part.startswith(f"{stand}/light_table.tripod.foot_"))
        at = [float(pole[0]), ground, float(pole[2])]
        glass = one(*face)
        front = [float(v) for v in glass["reference_position"]]
        out = [front[0] - at[0], front[2] - at[2]]
        if math.hypot(*out) < .005:
            out = [glass["lathe_axis"][0], glass["lathe_axis"][2]]
        bearing = round(math.degrees(math.atan2(*out)), 3)
        result.append(unit(name, legs, at, bearing))
        result.append(unit(name + "_head", head, front, bearing))
    return result


def photo_studio(*, east_wall=True, studio_service=False, inset_panel=False, front_extension=None, back=0.,
                 camera_media=False):
    """Room-local Marble Studio equipment, with room dimensions in metres.

    `back` is the rear wall's datum (0, or negative to run the room further
    back).  With a front extension the set is spread over the whole room
    (STUDIO_SETS["open"]); without one it is the close set."""
    width = CUTAWAY_RIGHT - CUTAWAY_DIVIDER
    depth, height = CUTAWAY_DEPTH, STUDIO_HEIGHT
    stand = STUDIO_SETS["close" if front_extension is None else "open"]
    shell = _machine("photo-studio-shell", "Photo studio shell", "Studio deck and enclosing plaster walls.")

    def slab(name, low, high, material, **attributes):
        shell.parts.append(_box(f"{shell.identity}.{name}",low,high,material,**attributes))

    if studio_service:
        floor_opening(shell,"deck",(0,width,-.16,0,back-.115,depth),PHOTO_SLEEVE,"studio-oak")
    else:
        slab("deck", (0,-.16,back-.115), (width,0,depth), "studio-oak")
    seams = round(21*(depth-back)/depth)
    for i in range(seams):
        z = back + (i + .5)*(depth-back)/seams
        if studio_service and PHOTO_SLEEVE[2] < z < PHOTO_SLEEVE[3]:
            slab(f"deck_seam_left_{i}", (.01,.0003,z), (PHOTO_SLEEVE[0],.0012,z+.003), "door-panel")
            slab(f"deck_seam_right_{i}", (PHOTO_SLEEVE[1],.0003,z), (width-.01,.0012,z+.003), "door-panel")
        else:
            slab(f"deck_seam_{i}", (.01,.0003,z), (width-.01,.0012,z+.003), "door-panel")
    slab("rear_wall_substrate", (0,0,back-.115), (width,height,back-.073), "studio-wall")
    box_x, outlet_height, box_spacing = .62, .45, 1.35
    left, right = box_x-BOX_WIDTH/2, box_x+BOX_WIDTH/2
    slab("rear_finish_left", (0,0,back-.014), (left,height,back), "studio-wall")
    slab("rear_finish_right",(right,0,back-.014),(width,height,back),"studio-wall")
    for i, (y0,y1) in enumerate(((0,outlet_height-BOX_HEIGHT/2),
                                 (outlet_height+BOX_HEIGHT/2,outlet_height+box_spacing-BOX_HEIGHT/2),
                                 (outlet_height+box_spacing+BOX_HEIGHT/2,height))):
        slab(f"rear_finish_{i}", (left,y0,back-.014), (right,y1,back), "studio-wall")
    slab("device_stud", (right,0,back-.070), (right+.038,height,back-.014), "pine-framing")
    if inset_panel:
        a,b,c,d=1.625,1.975,1.105,1.615
        for side,z0,z1,y0,y1 in (("rear",back-.115,a,0,height),("front",b,3.76,0,height),
                                 ("below",a,b,0,c),("above",a,b,d,height)):
            slab(f"west_return_panel_{side}",(-.092,y0,z0),(0,y1,z1),"studio-wall")
    else:
        slab("west_return", (-.092,0,back-.115), (0,height,3.76), "studio-wall")
    slab("west_return_at_cut",(-.092,0,3.76),(0,height,depth+.13),"studio-wall",cutaway_hidden=True)
    if east_wall:
        slab("east_return", (width,0,back), (width+.11,height,depth), "studio-wall")
    else:
        slab("east_return_at_cut", (width,0,DARK_FRONT), (width+.11,height,depth), "studio-wall")
    slab("ceiling",(-.092,height,back-.115),(width+.11,height+.135,3.50),"white-stucco")
    slab("ceiling_at_cut",(-.092,height,3.50),(width+.11,height+.135,depth),
         "white-stucco",cutaway_hidden=True)
    room_width, room_depth = width, depth
    if front_extension is None:
        add_room_wall(shell,"front",width,0,depth,0,height,"studio-wall",cutaway_hidden=True)
        slab("fascia", (-.092,-.16,depth), (width+.11,-.045,depth+.016), "white-stucco")
    else:
        extension_width, extension_front = front_extension
        room_width, room_depth = max(width, extension_width), extension_front
        slab("deck_extension", (0,-.16,depth), (extension_width,0,extension_front), "studio-oak")
        slab("west_extension", (-.092,0,depth+.13), (0,height,extension_front+.11), "studio-wall")
        if extension_width > width:
            slab("extension_rear_return", (width,0,depth-.115), (extension_width,height,depth), "studio-wall")
        elif extension_width < width:
            slab("extension_front_return", (extension_width,0,depth), (width+.11,height,depth+.115),
                 "studio-wall", cutaway_hidden=True)
        slab("extension_ceiling", (-.092,height,depth), (extension_width,height+.135,extension_front),
             "white-stucco", cutaway_hidden=True)
        slab("extension_roof", (-.30,height+.135,depth),
             (extension_width+.083,height+.27,extension_front+.37), "roof-shingle", cutaway_hidden=True)
        slab("extension_fascia", (-.092,-.16,extension_front),
             (extension_width,-.045,extension_front+.016), "white-stucco", cutaway_hidden=True)
        add_bay_window(shell,"front",extension_width,extension_front,height,cutaway_hidden=True)
    paper_left,paper_right = stand["sweep"]
    slab("sweep", (paper_left,0,back+.018), (paper_right,2.57,back+.043), "studio-sweep")
    slab("sweep_floor", (paper_left,.002,back+.035), (paper_right,.004,back+stand["sweep_run"]), "studio-sweep")
    stage_x,stage_z = stand["stage"]
    camera_x,camera_z = stand["camera"]
    oblique_x,oblique_z,oblique_yaw = stand["oblique"]
    stops = stand["flash_stops"]
    if camera_media:
        from camera_exposure_card import studio_camera_with_media
        camera = studio_camera_with_media()
    else:
        camera = studio_camera_head(sync_channel=1)
    oblique = studio_camera_head()
    placements = [
        Placement("shell", shell, (0,0,0)),
        Placement("product_stage", product_stage(), (stage_x,0,stage_z)),
        *on_tripod("camera",camera,(camera_x,1.397,camera_z),None),
        Placement("studio_camera",camera,(camera_x,1.397,camera_z)),
        # its legs turned so that none reaches into the way through to the office door
        *on_tripod("oblique",oblique,(oblique_x,1.587,oblique_z),yaw(math.radians(oblique_yaw)),leg_deg=60.),
        Placement("oblique_camera",oblique,(oblique_x,1.587,oblique_z),yaw(math.radians(oblique_yaw))),
        Placement("branch_receptacle", in_wall_branch(separation=box_spacing), (box_x,outlet_height,0)),
        Placement("ceiling_fixture", fixture_source(hung_head(modifier="softbox", studio_light=6, power_stops=-1.0,
                                                              size=(1.50,.96), grid_cell=.09, depth=.34),
                                                    "overhead", profile="xenon_flash", power=.5, cone=(.93,.48), full=.8, level=1/8),
                  (stage_x,height-.068,stage_z+stand["overhead"])),
    ]
    if camera_media:
        import camera_link

        handheld = studio_camera_with_media()
        # the removable camera reaches PLAYER CAMERA over the photo rack's Wi-Fi router
        camera_link.wifi_adapter(handheld, (-.070, .054, .020))
        for part in handheld.parts:
            part.attributes.pop("camera_head", None)
            if part.identity == f"{handheld.identity}.body":
                part.attributes["handheld_camera"] = True
        placements.append(Placement("handheld_camera", handheld, (stage_x + .65, 1.27, stage_z)))
    if front_extension is not None:
        from curtain_parts import curtain

        extension_width, extension_front = front_extension
        placements.append(Placement("bay_curtain",curtain(extension_width-.78,height-.74),
                                    (extension_width/2,height-.23,extension_front-.43)))
    key_y = stand["key_y"]
    for name in ("key_left", "key_right"):
        x, z, angle = stand[name]
        fixture = fixture_source(fresnel(tilt_deg=stand["key_tilt"], flood=stand["key_flood"]), name,
                                 profile="tungsten_3200k", power=1., cone=(.99,.82), full=16., level=1/2)
        rotation = yaw(math.radians(angle))
        placements.extend((*on_stand(name, fixture, (x,key_y,z), rotation), Placement(name, fixture, (x,key_y,z), rotation)))
    fill_x, fill_z, fill_yaw = stand["fill"]
    monolight_at = (fill_x,1.62,fill_z)
    rotation = yaw(math.radians(fill_yaw))
    fill = monolight(studio_light=8,power_stops=stops)
    placements.extend((
        *on_stand("fill", fill, monolight_at, rotation),
        Placement("fill_head", fill, monolight_at, rotation),
        Placement("fill_modifier", fixture_source(softbox(size=(.75,.52),depth=.24,grid_cell=.095,studio_light=8),
                                                  "fill", profile="xenon_flash", power=.5, cone=(.93,.48), full=1.2, level=1/4),
                  monolight_at, rotation),
    ))
    for name, channel in (("kicker_left",2),("kicker_right",3)):
        x, z, angle = stand[name]
        placements.extend(studio_flash(name,channel,(x,1.72,z),yaw(math.radians(angle)),
                                       size=(.34,.81),depth=.25,power=.22,stand=True,power_stops=stops,
                                       full=.6, level=1/4))
    spot_x, spot_z, spot_yaw, spot_tilt = stand["background"]
    spot = fixture_source(fresnel(tilt_deg=spot_tilt,flood=.32),"background",profile="tungsten_2800k",power=.33,cone=(.99,.82),
                          full=16.,level=1/2)
    spot_at, rotation = (spot_x,stand["background_y"],spot_z), yaw(math.radians(spot_yaw))
    placements.extend((*on_stand("background", spot, spot_at, rotation, spread_m=.30),
                       Placement("background",spot,spot_at,rotation)))
    up = ((1,0,0),(0,0,1),(0,-1,0))
    placements.extend(studio_flash("underlight",10,(stage_x,.34,stage_z),up,size=(1.98,1.02),depth=.42,power=.22,full=.16,level=1/8))
    pedestal = _machine("underlight-stand","Under-table light cradle","Short support below the glazing.")
    pedestal.parts.append(_box("underlight-stand.base",(-.17,0,-.16),(.17,.045,.16),"black_anodize"))
    pedestal.parts.append(_box("underlight-stand.post",(-.024,.045,-.030),(.024,.24,.030),"aluminium"))
    placements.append(Placement("underlight_support",pedestal,(stage_x,0,stage_z)))
    # The set is measured from the rear wall; the shell and the bay's curtain
    # stay where they were built.
    placements = [p if p.name in ("shell", "bay_curtain") else
                  replace(p, at_m=(p.at_m[0], p.at_m[1], p.at_m[2]+back)) for p in placements]
    if front_extension is not None:
        import photo_desk

        # The desk is measured from the front wall, against the west wall before the curtain.
        placements.extend(photo_desk.placements(photo_desk.END_GAP, front_extension[1]-photo_desk.FROM_FRONT))
        import photo_rack

        placements.append(photo_rack.placement())
    return _assembled("marble-photo-studio", "Marble Studio photo room", compose(placements),
                      room={"size_m": [room_width,height,room_depth-back], "back_m": back, "level": "ground",
                            "contents": [placement.name for placement in placements]})


def assemble_rooms(placements):
    """Place independent room machines. A missing placement contributes no contents."""
    placements = tuple(placements)
    if len({p.name for p in placements}) != len(placements):
        raise ValueError("Room placement names must be unique")
    document = compose(placements)
    rooms = {p.name: {"machine": p.machine.identity, **p.machine.document["room"],
                      "at_m": list(p.at_m), "rotation": p.matrix().tolist()}
             for p in placements if (getattr(p.machine, "document", None) or {}).get("room")}
    # Outdoor rooms a machine declares (the garden's courts, back yard, pond, front tree, arbor).
    for p in placements:
        for room_id,room in ((getattr(p.machine,"document",None) or {}).get("rooms") or {}).items():
            left,right,rear,front=room["bounds_xz_m"]
            turn=np.asarray(p.matrix(),dtype=float)
            # Same record shape as an indoor room: a box from its own corner.
            rooms[room_id]={"machine":p.machine.identity,"kind":"outdoor",**room,
                            "size_m":[right-left,room["height_m"],front-rear],"back_m":0.,"contents":[],
                            "at_m":(np.asarray(p.at_m,dtype=float)+turn@np.array([left,0.,rear])).tolist(),
                            "rotation":turn.tolist()}
    # A place reached only through gates from one room is a room inside it (the barn, woodshop and
    # garden shed are reached only from the back yard). Follow the hierarchy the gates already draw.
    entries={}
    for p in placements:
        for gate in ((getattr(p.machine,"document",None) or {}).get("gateways") or ()):
            entries.setdefault(gate["to_zone"],[]).append(gate)
    for child,gates in entries.items():
        parents={gate["from_zone"] for gate in gates}
        if len(parents)!=1 or (child in rooms and rooms[child].get("parent")):
            continue
        parent,=parents
        record=rooms.setdefault(child,{"kind":"outdoor","label":child.replace("_"," ").capitalize()})
        record["parent"]=parent
        record["doors"]=sorted({*record.get("doors",()),*(gate["id"] for gate in gates)})
        if "size_m" not in record:
            # A building placed in the yard: its room is the box its own parts fill.
            placed={q.name:q for q in placements}.get(child)
            boxes=[(np.asarray(n["reference_position"])-n["body_half_extent_m"],
                    np.asarray(n["reference_position"])+n["body_half_extent_m"])
                   for n in document["nodes"] if n["placement"]==child and "body_half_extent_m" in n]
            low=np.min([a for a,_ in boxes],axis=0) if boxes else np.array([*gates[0]["center_xz_m"][:1],0.,gates[0]["center_xz_m"][1]])
            high=np.max([b for _,b in boxes],axis=0) if boxes else low
            record.update(machine=placed.machine.identity if placed else "",at_m=low.tolist(),
                          size_m=(high-low).tolist(),back_m=0.,rotation=np.eye(3).tolist(),
                          contents=[child] if placed else [])
    for node in document["nodes"]:
        if node["placement"] in rooms:
            node["room_id"] = node["placement"]
        elif node.get("home_room") in rooms:
            node["room_id"] = node["home_room"]
    lab=rooms.get("clinical_lab")
    if lab:
        lab["contents"]=[*lab["contents"],*(p.name for p in placements
                         if p.name in {"lab_scope_cabinet","lab_fabricator_rack"})]
    for p in placements:
        feed = (getattr(p.machine, "document", None) or {}).get("lamp_feed")
        if feed is not None:
            document["lamp_feed"] = {key: f"{p.name}/{value}" if key in ("source", "destination") else value
                                     for key, value in feed.items()}
    return _assembled("studio-cutaway-building", "Marble Studio building cutaway", document, rooms=rooms)


def yard_ground(bounds, site, lab, pond, *, terrain_brushes=(), erosion_passes=0, irrigation_plot=None,
                basement_cuts=(), heave_receivers=None, studio_extension=None, freight_shaft=None,
                garden_rooms=None, shed_bounds=None):
    """Place grade-height lawns around the footprint and across its rear recesses."""
    x0,x1,z0,z1=bounds
    a,b,c,d=site
    m=_machine("house-site","House site","A continuous surrounding lawn and a cut through the front soil.")
    frontage=[("front",a,b,z1,d)]
    if lab:
        left,right,_,face=lab
        frontage=[("front_west",a,left,z1,d),("front_east",right,b,z1,d),
                  ("front_beyond_terrace",left,right,face,d)]
    if studio_extension is not None:
        left,right,face=studio_extension
        trimmed = []
        for part in frontage:
            name,l,r,back,front=part
            if l>=right or r<=left or back>=face:
                trimmed.append(part)
                continue
            trimmed.extend((name+suffix,x0,x1,z0,front)
                           for suffix,x0,x1,z0 in (
                               ("_west",l,max(l,left),back),
                               ("_east",min(r,right),r,back),
                               ("",max(l,left),min(r,right),face),
                           ) if x0<x1 and z0<front)
        frontage = trimmed
    px,pz=pond
    yard_parts=(
        ("west",a,x0,z0,z1),("east",x1,b,z0,z1),("rear",a,b,c,z0),
        *frontage,("studio_recess",x0,CUTAWAY_RIGHT if studio_extension is None else CUTAWAY_DIVIDER,z0,-.115),
        ("studio_front_recess",CUTAWAY_DIVIDER,CUTAWAY_RIGHT,CUTAWAY_DEPTH,z1),
    )
    drained=[]
    for name,left,right,back,face in yard_parts:
        xlo,xhi=max(px-2.18,left),min(px+2.18,right)
        zlo,zhi=max(pz-2.18,back),min(pz+2.18,face)
        if xlo<xhi and zlo<zhi:
            drained.extend((f"{name}_{edge}",u,v,p,q) for edge,u,v,p,q in (
                ("pond_w",left,xlo,back,face),("pond_e",xhi,right,back,face),
                ("pond_n",xlo,xhi,back,zlo),("pond_s",xlo,xhi,zhi,face)) if u<v and p<q)
        else:
            drained.append((name,left,right,back,face))
    if irrigation_plot is not None:
        px0, pz0 = irrigation_plot
        px1, pz1 = px0 + 7, pz0 + 3
        grade = graded_heights(px0+.25+np.arange(14)*.5, pz0+.25+np.arange(6)*.5,
                               terrain_brushes, erosion_passes, .5)
        lawn = []
        for name, left, right, back, face in drained:
            if left <= px0 < px1 <= right and back <= pz0 < pz1 <= face:
                lawn.extend((f"{name}_{edge}", u, v, p, q) for edge, u, v, p, q in (
                    ("plot_w", left, px0, back, face), ("plot_e", px1, right, back, face),
                    ("plot_n", px0, px1, back, pz0), ("plot_s", px0, px1, pz1, face),
                ) if u < v and p < q)
                for z in range(6):
                    for x in range(14):
                        x0, z0 = px0 + x*.5, pz0 + z*.5
                        zone = 1 + x//2 + 7*(z//2)
                        top = float(grade[x,z])-.006
                        m.parts.append(_box(f"house-site.irrigation_{x}_{z}",
                                            (x0,top-.54,z0), (x0+.5,top,z0+.5), "yard-subsoil",
                                            role="yard-grade", edited_terrain=True, irrigation_zone=zone))
            else:
                lawn.append((name, left, right, back, face))
        if not any(part.attributes.get("irrigation_zone") for part in m.parts):
            raise ValueError("The garden shed needs a clear irrigation plot")
        drained = lawn
    # The elevator's sidewalk doors are the grade surface over its open shaft.
    # Subdivide both turf and subsoil around the shaft before terrain tiling.
    if freight_shaft is not None:
        cut_x0, cut_x1, cut_z0, cut_z1 = freight_shaft
        opened = []
        for name,left,right,back,face in drained:
            xlo,xhi = max(left,cut_x0),min(right,cut_x1)
            zlo,zhi = max(back,cut_z0),min(face,cut_z1)
            if xlo>=xhi or zlo>=zhi:
                opened.append((name,left,right,back,face))
                continue
            opened.extend((f"{name}_{edge}",u,v,p,q) for edge,u,v,p,q in (
                ("shaft_w",left,xlo,back,face),("shaft_e",xhi,right,back,face),
                ("shaft_n",xlo,xhi,back,zlo),("shaft_s",xlo,xhi,zhi,face))
                if u<v and p<q)
        drained = opened
    heave = tuple(surface_heave(basement_cuts,heave_receivers or {},[part[1:] for part in drained]))
    # The actual lawn is walkable support. Partition its authored solids at
    # the garden room boundaries, so one turf piece never belongs to two map
    # places. Preserve the extents removed for the pond and freight shaft.
    zones={name:tuple(room["bounds_xz_m"]) for name,room in (garden_rooms or {}).items()
           if name in {"private_garden","west_courtyard","east_courtyard","pond"}}
    if shed_bounds is not None:zones["garden_shed"]=shed_bounds
    ordered_zones=sorted(zones.items(),key=lambda item:(item[1][1]-item[1][0])*(item[1][3]-item[1][2]))
    for name,left,right,back,face in drained:
        tiles = list(raise_tiles(yard_tiles(left,right,back,face,terrain_brushes,erosion_passes),heave))
        for index, (x0, x1, z0, z1, rise) in enumerate(tiles):
            tile = name if len(tiles) == 1 else f"{name}_{index}"
            edited = len(tiles) != 1 or rise != 0
            attributes = {"edited_terrain": True} if edited or irrigation_plot is not None else {}
            bottom = rise - .023
            intersecting=[(zone,rect) for zone,rect in ordered_zones if x0<rect[1] and x1>rect[0] and z0<rect[3] and z1>rect[2]]
            xs=sorted({x0,x1,*(x for _,rect in intersecting for x in rect[:2] if x0<x<x1)})
            zs=sorted({z0,z1,*(z for _,rect in intersecting for z in rect[2:] if z0<z<z1)})
            for i,(left_edge,right_edge) in enumerate(zip(xs,xs[1:])):
                for j,(back_edge,front_edge) in enumerate(zip(zs,zs[1:])):
                    piece=tile if len(xs)==len(zs)==2 else f"{tile}_room_{i}_{j}"
                    cx,cz=(left_edge+right_edge)/2,(back_edge+front_edge)/2
                    zone=next((zone for zone,rect in intersecting if rect[0]<=cx<=rect[1] and rect[2]<=cz<=rect[3]),None)
                    owned={"garden_zone":zone} if zone in {"private_garden","west_courtyard","east_courtyard"} else {}
                    m.parts.append(_box(f"house-site.{piece}_turf",(left_edge,bottom,back_edge),(right_edge,rise-.006,front_edge),
                                        "yard-turf",role="yard-grade",**attributes,**owned))
                    if not name.startswith("front") and name!="studio_front_recess":
                        m.parts.append(_box(f"house-site.{piece}_soil",(left_edge,min(-.18,bottom-.157),back_edge),
                                            (right_edge,bottom,front_edge),"yard-subsoil",role="yard-soil"))
    m.document={"lot_m":[[a,c],[b,c],[b,d],[a,d]],"grade_y_m":GRADE,
                "lawn_bounds_m":[part[1:] for part in drained]}
    return m


def dwelling_footprint(plan, entry_x=DWELLING_X):
    bay_x = entry_x+plan.kitchen_width+plan.living_width
    right = bay_x+plan.stair_width+plan.garage_width
    grounds = (CUTAWAY_LEFT,right,HOUSE_BACK-.14,HOUSE_FRONT)
    lot = lot_bounds(grounds,plan.setbacks_m,plan.lot_depth_scale,plan.courtyard_width_m)
    lab_face = min(HOUSE_FRONT+plan.lab_extension_m,lot[3]-3.) if plan.finish_basement else HOUSE_FRONT
    basement_x = bay_x if plan.basement_split_m is None else plan.basement_split_m
    return grounds,lot,basement_x,lab_face


def garage_front(plan, entry_x=DWELLING_X):
    """The garage's front wall: forward of the house front by the plan's front bay, over the lab terrace, but never
    so far that the arbor left in front of it is narrower than deep."""
    grounds,lot,basement_x,lab_face=dwelling_footprint(plan,entry_x)
    room=max(0.,(lab_face-HOUSE_FRONT)-(grounds[1]-basement_x))
    return HOUSE_FRONT+min(plan.garage_forward_m,room)


def basement_footprints(plan):
    if not plan.finish_basement:
        return ()
    (_,right,_,_),_,bay_x,lab_face = dwelling_footprint(plan)
    footprints = [(bay_x,right,HOUSE_BACK,HOUSE_FRONT)]
    if lab_face>HOUSE_FRONT:
        footprints.append((bay_x,right,HOUSE_FRONT,lab_face))
    return tuple(footprints)


def dwelling_wing(entry_x,*,garage_pose="closed",plan=None,sectioned=False,sheet_panels=None,studio_front=None,
                  rack_printer=False,cable_products=()):
    """Kitchen, living room, garage and a paired bedroom floor over the living area."""
    from garage_engine_shop import garage_engine_shop
    from game_reloader import reloader_station
    from garage_machine_tools import cnc_5axis, toolroom_lathe
    plan=HousePlan() if plan is None else plan
    kitchen_width,living_width,bay_width,garage_width=(
        plan.kitchen_width,plan.living_width,plan.stair_width,plan.garage_width)
    room_height,upper_height=STUDIO_HEIGHT,2.76
    upper_y=GRADE+room_height+FLOOR_DEPTH
    upper_ceiling=upper_y+upper_height
    wet_wall=-1.28
    living_x=entry_x+kitchen_width
    master_x=living_x-plan.master_width
    bay_x=living_x+living_width
    garage_x=bay_x+bay_width
    wall_back=HOUSE_BACK+1.19
    porch_x=entry_x-plan.vestibule_width
    office_x=porch_x-plan.office_width
    facade_z=HOUSE_FRONT+plan.vestibule_depth
    grounds,lot,basement_x,lab_face=dwelling_footprint(plan,entry_x)
    deck=(basement_x,garage_x+garage_width,HOUSE_FRONT,lab_face) if lab_face>HOUSE_FRONT else None
    bay_front=garage_front(plan,entry_x)
    office_interfaces = ("east",)
    studio_join = ()
    if studio_front is not None:
        office_interfaces += ("west",)
        studio_join = (Placement(
            "office_studio_entry",
            party_wall("office-studio-entry",studio_front-HOUSE_FRONT,room_height,.28,
                       open_deg=34 if sectioned else 0,finishes=("house-plaster","white-stucco")),
            (office_x,GRADE,HOUSE_FRONT),
        ),)
        west_return = _machine("office-west-return","Office exterior wall","Exterior wall beyond the studio door.")
        # The first .022 m closes the exposed end of the stud wall's cutaway skin.
        add_room_wall(west_return,"west",0,studio_front-.022,facade_z,0,room_height,
                      "house-plaster")
        studio_join += (Placement("office_west_return",west_return,(office_x,GRADE,0)),)
    street_path_x=porch_x+plan.vestibule_width/2
    stairs=straight_flight(upper_y-GRADE,z_center=0)
    end=stairs.document["upper_riser_x_m"]
    landing_z=HOUSE_FRONT-end
    stairs_room=_machine("house-stair-bay","Bedroom stairs","Open flight to the upper sleeping floor.")
    stairs_room.parts.extend((
        _box("house-stair-bay.floor",(0,-.15,HOUSE_BACK),(bay_width,0,HOUSE_FRONT),"studio-oak"),
        _box("house-stair-bay.landing",(0,upper_y-GRADE-.15,HOUSE_BACK),
             (bay_width,upper_y-GRADE,landing_z),"studio-oak"),
        _box("house-stair-bay.rear",(0,0,HOUSE_BACK-.13),
             (bay_width,upper_ceiling-GRADE,HOUSE_BACK),"house-plaster"),
        _box("house-stair-bay.landing_ceiling",(0,upper_ceiling-GRADE,HOUSE_BACK),
             (bay_width,upper_ceiling-GRADE+.12,landing_z),"house-plaster"),
        _box("house-stair-bay.flight_ceiling",(0,upper_ceiling-GRADE,landing_z),
             (bay_width,upper_ceiling-GRADE+.12,HOUSE_FRONT),"house-plaster"),
    ))
    add_room_wall(stairs_room,"east",bay_width,HOUSE_BACK,HOUSE_FRONT,room_height,upper_ceiling-GRADE,
                  "house-plaster",name="upper_exterior")
    add_room_wall(stairs_room,"front",bay_width,HOUSE_BACK,HOUSE_FRONT,room_height,
                  upper_ceiling-GRADE,"house-plaster")
    add_room_wall(stairs_room,"front",bay_width,HOUSE_BACK,HOUSE_FRONT,0,room_height,
                  "house-plaster",name="front_at_cut",cutaway_hidden=True)
    stair_bay = _assembled("bedroom-stairwell","Bedroom stairwell",compose([
        Placement("shell",stairs_room,(0,0,0)),
        Placement("landing_light",shop_light(model="2ft-2tube",drop_feet=.16,power=.30),
                  (bay_width/2,upper_ceiling-GRADE,(HOUSE_BACK+landing_z)/2)),
        Placement("flight_light",room_light("bedroom_stair",power=.80),
                  (bay_width/2,upper_ceiling-GRADE,landing_z+1.04)),
        Placement("lower_light",room_light("bedroom_stair_bottom",power=.35),
                  (bay_width/2,upper_ceiling-GRADE,HOUSE_FRONT-.68)),
        Placement("flight",stairs,(bay_width/2,0,HOUSE_FRONT),yaw(math.pi/2))]),
        room={"level":"split","size_m":[bay_width,upper_ceiling-GRADE,HOUSE_FRONT-HOUSE_BACK],
              "contents":["shell","flight","landing_light","flight_light","lower_light"]})
    hall=_machine("bedroom-gallery","Bedroom gallery","Rear hall between the stair landing and the bedroom doors.")
    service_floor(hall,"deck",living_width,HOUSE_BACK-.14,wall_back)
    hall.parts.extend((
        _box("bedroom-gallery.rear",(0,0,HOUSE_BACK-.14),(living_width,upper_height,HOUSE_BACK),"house-plaster"),
        _box("bedroom-gallery.ceiling",(0,upper_height,HOUSE_BACK-.14),
             (living_width,upper_height+.135,wall_back),"house-plaster",room_finish="ceiling"),
    ))
    foundation=_machine("house-foundation","House foundation","Cut earth and the driveway at yard grade.")
    extent=kitchen_width+living_width+bay_width+garage_width
    if not plan.finish_basement:
        foundation.parts.append(_box("house-foundation.concrete",(0,-.03,HOUSE_BACK-.2),
                                     (extent,GRADE-.15,HOUSE_FRONT),"yard-subsoil"))
    foundation.parts.extend((
        _box("house-foundation.entry_path",(-1.94,GRADE-.135,HOUSE_BACK-1.18),
             (.02,GRADE-.002,HOUSE_BACK),"yard-paver"),
        _box("house-foundation.front_path",(street_path_x-entry_x-.74,GRADE-.034,facade_z),
             (street_path_x-entry_x+.74,GRADE+.011,lot[3]),"yard-paver"),
    ))
    drive=front_drive(foundation,extent,GRADE,plan.setbacks_m[1],lot[3])
    drive_outer_x=entry_x+drive[-1][0]+min(1.43,.39*plan.setbacks_m[1])
    shed_placement = ()
    shed_xz = None
    if plan.garden_programmer != "none":
        from garden_shed import DEPTH, WIDTH, garden_shed

        shed_xz = ((grounds[0]+grounds[1])/2+2.15, lot[2]+3.15)
        x, z = shed_xz
        if x + WIDTH + .7 + 7 > lot[1] - .5 or z + DEPTH + 1.4 >= grounds[2] - 1.62:
            raise ValueError("The private garden needs clear space around both shed doors")
        shed_placement = (Placement("garden_shed", garden_shed(wall_programmer=plan.garden_programmer=="wall",
                            slots=plan.garden_slots,populated=plan.garden_cards), (x,GRADE,z)),)
    freight_shaft = None
    if plan.finish_basement:
        from freight_access import SHAFT_X, SHAFT_Z
        freight_shaft=(basement_x+SHAFT_X[0],basement_x+SHAFT_X[1],min(SHAFT_Z),max(SHAFT_Z))
    freight_apron_x=(freight_shaft[0]-1.50,freight_shaft[1]+1.50) if freight_shaft else None
    coop_placement = ()
    if plan.chicken_coop:
        from chicken_coop import coop_site, place_coop

        coop_bounds = coop_site(lot, grounds, plan.chicken_free_roam)
    else:
        coop_bounds = None
    courtyards=gardens(lot,grounds,street_path_x,facade_z,deck,drive_outer_x,shed_xz=shed_xz,coop_bounds=coop_bounds,
                       arbor_back=garage_front(plan,entry_x),freight_apron_x=freight_apron_x)
    if coop_bounds is not None:
        coop_placement = (place_coop(coop_bounds, grounds, GRADE, courtyards,
                                    count=plan.chicken_count, free_roam=plan.chicken_free_roam),)
    from yard_workshops import workshops
    yard_buildings=workshops(lot,grounds,GRADE,courtyards)
    piled_front=max([lab_face,*[cut["footprint_m"][3] for cut in plan.basement_cuts if cut["region"]=="lab-front"]])
    piled_right=max([grounds[1],*[cut["footprint_m"][1] for cut in plan.basement_cuts if cut["region"]=="garage-east"]])
    east_bank=drive_outer_x+piled_right-grounds[1]
    receivers = {"lab-front":(basement_x,grounds[1],piled_front,min(lot[3],piled_front+3.)),
                 "garage-east":(east_bank,min(lot[1],east_bank+3.5),grounds[2],HOUSE_FRONT)}
    shed_bounds=None
    if shed_xz is not None:
        from garden_shed import WIDTH as shed_width, DEPTH as shed_depth
        shed_bounds=(shed_xz[0],shed_xz[0]+shed_width,shed_xz[1],shed_xz[1]+shed_depth)
    site=yard_ground(grounds,lot,deck,courtyards.document["pond_xz_m"],
                     terrain_brushes=plan.terrain_brushes,erosion_passes=plan.terrain_erosion_passes,
                     irrigation_plot=(x + WIDTH + .7, z) if shed_xz is not None else None,
                     basement_cuts=plan.basement_cuts,heave_receivers=receivers,freight_shaft=freight_shaft,
                     studio_extension=(CUTAWAY_DIVIDER,office_x,studio_front) if studio_front else None,
                     garden_rooms=courtyards.document["rooms"],shed_bounds=shed_bounds)
    if plan.finish_basement:
        regions = plan.subsurface_map(receivers)
        regions["lab-front"]["underground_bounds_m"] = (basement_x,grounds[1],lab_face,lot[3])
        regions["garage-east"]["underground_bounds_m"] = (grounds[1],lot[1],HOUSE_BACK,lab_face)
        for region in regions.values():
            region["layers"] = [{"material":"soil","depth_m":[0.,TOPSOIL_DEPTH_M]},
                                {"material":"stone","depth_m":[TOPSOIL_DEPTH_M,GRADE]}]
        site.document["subsurface"] = regions
    site.document["driveway_centerline_xz_m"]=[[x+entry_x,z] for x,z in drive]
    site.document["garden"]=courtyards.document
    white=("house-plaster","house-plaster")
    basement=()
    if plan.finish_basement:
        basement=(
            *basement_program(entry_x,basement_x,garage_x+garage_width,HOUSE_BACK,HOUSE_FRONT,CUTAWAY_HEIGHT,
                              garage_width,lab_front=lab_face,sectioned=sectioned,sheet_panels=sheet_panels,
                              network_players=plan.network_players,rack_printer=rack_printer,cable_products=cable_products,
                              public_player_seats=plan.public_player_seats,seated_text=plan.seated_text),
            Placement("rumpus_entry",party_wall("rumpus-entry",HOUSE_FRONT-HOUSE_BACK,CUTAWAY_HEIGHT,
                      1.76-HOUSE_BACK,open_deg=30 if sectioned else 0,finishes=white),(entry_x,0,HOUSE_BACK)),
            Placement("clinical_entry",party_wall("clinical-entry",LAB_ENTRY_WALL+2.16,CUTAWAY_HEIGHT,
                      2.28,open_deg=24 if sectioned else 0,finishes=white),(basement_x,0,-2.16)),
            # The lab's own door: open, its leaf lies along the back office's glass front.
            Placement("lab_entry",party_wall("lab-entry",HOUSE_FRONT-LAB_ENTRY_WALL,CUTAWAY_HEIGHT,
                      .42,open_deg=90 if sectioned else 0,swing=-1,finishes=white),(basement_x,0,LAB_ENTRY_WALL)),
            Placement("cellar_entry",party_wall("cellar-entry",-2.16-HOUSE_BACK,CUTAWAY_HEIGHT,
                      .156,open_deg=0,finishes=white),(basement_x,0,HOUSE_BACK)),
        )
    entry_roof=_machine("front-entry-roof","Vestibule and office roof","Low roof over the two front rooms.")
    entry_roof.parts.append(_box("front-entry-roof.deck",(-.23,0,-.20),
                                  (plan.office_width+plan.vestibule_width+.22,.16,plan.vestibule_depth+.26),"roof-shingle"))
    return (
        *basement,
        Placement("vestibule",vestibule(plan.vestibule_width,HOUSE_FRONT,facade_z,room_height),(porch_x,GRADE,0)),
        Placement("office",domestic_room("office",plan.office_width,height=room_height,
                  back=HOUSE_FRONT,front=facade_z,interfaces=office_interfaces,section_front=True,
                  furnishings=office_furnishings(plan.office_width,HOUSE_FRONT,facade_z)),
                  (office_x,GRADE,0)),
        Placement("office_entry",party_wall("office-entry",plan.vestibule_depth,room_height,.62,
                  open_deg=40 if sectioned else 0,finishes=white),(porch_x,GRADE,HOUSE_FRONT)),
        *studio_join,
        Placement("entry_roof",entry_roof,(office_x,GRADE+room_height+.13,HOUSE_FRONT)),
        Placement("bathroom",bathroom(kitchen_width,HOUSE_BACK,wet_wall,height=room_height,
                  window=plan.window("bathroom_rear","clerestory"),interfaces=("west",)),(entry_x,GRADE,0)),
        Placement("bathroom_entry",party_wall("bathroom-entry",wet_wall-HOUSE_BACK,room_height,.71,
                  open_deg=56 if sectioned else 0,swing=-1,finishes=white),(entry_x,GRADE,HOUSE_BACK)),
        Placement("kitchen_entry",party_wall("entry-to-kitchen",HOUSE_FRONT-wet_wall,room_height,2.21,
                  with_door=False,finishes=white),(entry_x,GRADE,wet_wall)),
        Placement("kitchen",domestic_room("kitchen",kitchen_width,height=room_height,back=wet_wall,
                  interfaces=("rear","west","east"),section_front=True),(entry_x,GRADE,0)),
        Placement("kitchen_living_portal",party_wall("kitchen-to-living",HOUSE_FRONT-wet_wall,room_height,2.48,
                  with_door=False,finishes=white),(living_x,GRADE,wet_wall)),
        Placement("living_room",domestic_room("dining-room",living_width,height=room_height,
                  rear_window=plan.window("living_rear","picture"),interfaces=("east","west"),
                  section_front=True,furnishings=(Placement("dining_main",dining_table(2.10,1.03),
                  (living_width*.53,0,2.70)),)),(living_x,GRADE,0)),
        Placement("living_stairs_portal",party_wall("living-to-bedroom-stairs",HOUSE_FRONT-HOUSE_BACK,
                  room_height,3.33-HOUSE_BACK,with_door=False,finishes=white),(bay_x,GRADE,HOUSE_BACK)),
        Placement("bedroom_stairwell",stair_bay,(bay_x,GRADE,0)),
        Placement("bedroom_gallery",hall,(living_x,upper_y,0)),
        Placement("bedroom_west",domestic_room("bedroom-west",living_width/2,level="upper",back=wall_back,
                  height=upper_height,front_window=plan.window("bedroom_west_front"),
                  interfaces=("west","east"),hide_front_wall=True,entry_open_deg=49 if sectioned else 0),
                  (living_x,upper_y,0)),
        Placement("master_bedroom",domestic_room("master-bedroom",plan.master_width,level="upper",
                  height=upper_height,rear_entry=False,bed_width=1.92,interfaces=("west","east"),
                  rear_window=plan.window("master_rear","solid"),front_window=plan.window("master_front","twin"),
                  hide_front_wall=True,furnishings=(Placement("bookcase",bookcase(),(.52,0,2.9)),)),
                  (master_x,upper_y,0)),
        Placement("master_bath",ensuite(min(4.15,plan.master_width*.75),3.05,upper_height),
                  (master_x,upper_y,HOUSE_BACK)),
        Placement("bedroom_west_exterior",exterior_wall(HOUSE_FRONT-HOUSE_BACK,upper_height,
                  window=plan.window("bedroom_west_side","single")),(master_x,upper_y,HOUSE_FRONT),yaw(math.pi/2)),
        Placement("master_entry",party_wall("master-hall-entry",HOUSE_FRONT-HOUSE_BACK,upper_height,
                  .084,open_deg=34 if sectioned else 0,swing=-1,finishes=white),(living_x,upper_y,HOUSE_BACK)),
        Placement("bedroom_partition",bedroom_partition(wall_back,HOUSE_FRONT,upper_height),
                  (living_x+living_width/2,upper_y,0)),
        Placement("bedroom_east",domestic_room("bedroom-east",living_width/2,level="upper",back=wall_back,
                  height=upper_height,front_window=plan.window("bedroom_east_front"),
                  interfaces=("west",),hide_front_wall=True,entry_open_deg=49 if sectioned else 0),
                  (living_x+living_width/2,upper_y,0)),
        Placement("garage_separation",party_wall("garage-separation",bay_front-HOUSE_BACK,
                  room_height,3.33-HOUSE_BACK,open_deg=12 if sectioned else 0,swing=-1,finishes=white),(garage_x,GRADE,HOUSE_BACK)),
        Placement("garage",garage(garage_width,height=room_height,front=bay_front,door_pose=garage_pose,
                  window=plan.window("garage_rear"),interfaces=("west",),section_front=True,
                  service_pit=pit_bounds(garage_width) if plan.finish_basement else None,
                  service_bay=(BAY_BACK,BAY_FRONT,GRADE) if plan.finish_basement else None,
                  furnishings=(Placement("engine_shop",garage_engine_shop(garage_width),(0,0,0)),
                              Placement("game_reloader",reloader_station(),(garage_width*.38,0,-3.10)))
                  + ((Placement("dyno",dyno_train(garage_width,depth=GRADE),(0,0,0)),) if plan.finish_basement else ())
                  + ((Placement("cnc_5axis",cnc_5axis(),(1.35,0,bay_front-1.15)),
                      Placement("toolroom_lathe",toolroom_lathe(),(garage_width-1.53,0,bay_front-.45)),
                      Placement("front_bay_light",shop_light(model="8ft-2tube",drop_feet=.19,power=.66),
                                (garage_width*.46,room_height,bay_front-1.6)))
                     if bay_front>HOUSE_FRONT+2.2 else ())),
                  (garage_x,GRADE,0)),
        Placement("foundation_and_yard",foundation,(entry_x,0,0)),
        Placement("site",site,(0,GRADE,0)),
        Placement("estate_garden",courtyards,(0,GRADE,0)),
        *shed_placement, *yard_buildings, *coop_placement,
        Placement("studio_wing_roof",pitched_roof(width=master_x-CUTAWAY_DIVIDER,back=HOUSE_BACK,front=HOUSE_FRONT,
                  rise=1.03,section_front=2.55,overhang=plan.roof_overhang,material=plan.roof_material),
                  (CUTAWAY_DIVIDER,GRADE+STUDIO_HEIGHT+.13,0)),
        Placement("bedrooms_roof",pitched_roof(width=plan.master_width+living_width+bay_width,back=HOUSE_BACK,front=HOUSE_FRONT,
                  rise=1.36,overhang=plan.roof_overhang,material=plan.roof_material),
                  (master_x,upper_ceiling+.13,0)),
        Placement("garage_roof",pitched_roof(width=garage_width,back=HOUSE_BACK,front=bay_front,
                  rise=.92,section_front=2.43,overhang=plan.roof_overhang,material=plan.roof_material),
                  (garage_x,GRADE+room_height+.13,0)),
    )


def studio_house(*, omit=(), door_open_deg=0., cable_paths=None, technical_work=False, garage_pose="closed",
                 plan=None,sheet_panels=None,rear_draft=None,assembler_station=False,camera_media=False,cable_products=()):
    """Build the complete Machine Sim house from its room and site recipe."""
    return _studio_house(omit,door_open_deg,cable_paths,technical_work,garage_pose,plan,sectioned=False,
                         sheet_panels=sheet_panels,rear_draft=rear_draft,assembler_station=assembler_station,
                         camera_media=camera_media,cable_products=cable_products)


def studio_cutaway(*, omit=(), door_open_deg=78.0, cable_paths=None, technical_work=False,
                   garage_pose="open",plan=None):
    """Opt into the section display of the same physical house."""
    return _studio_house(omit,door_open_deg,cable_paths,technical_work,garage_pose,plan,sectioned=True)


def _studio_house(omit,door_open_deg,cable_paths,technical_work,garage_pose,plan,*,sectioned,sheet_panels=None,
                  rear_draft=None,assembler_station=False,camera_media=False,cable_products=()):
    omitted = set(omit)
    plan=HousePlan() if plan is None else plan
    together = not (omitted & {"equipment","photo_studio"})
    dark = "dark_studio" not in omitted
    stair = "stairwell" not in omitted
    photo = "photo_studio" not in omitted
    entry_x=CUTAWAY_RIGHT+DARK_WIDTH+LANDING_WIDTH
    studio_front = (HOUSE_FRONT + min(STUDIO_FRONT_EXTENSION,plan.vestibule_depth)
                    if photo and dark and stair and "office" not in omitted else None)
    front_extension = ((entry_x-plan.vestibule_width-plan.office_width-CUTAWAY_DIVIDER,studio_front)
                       if studio_front is not None else None)
    utilities=not ({"generator","studio_wing_roof"} & omitted) and stair and dark
    (_,right,_,_),_,lab_x,lab_front=dwelling_footprint(plan)
    width=right-lab_x
    rack_row=lab_rack_row(width,HOUSE_FRONT,lab_front)
    racks={key:(lab_x+rack_row[key][0],rack_row[key][1])
           for key in ("fabricator_rack",)} if plan.finish_basement else {}
    if omitted & {"generator", "equipment"}:
        omitted.add("basement_services")
    basement = tuple(basement_rooms(door_open_deg=door_open_deg,cable_paths=cable_paths,stair_access=stair,
                                    studio_service=together,technical_work=technical_work,lab_racks=racks,
                                    rear_draft=rear_draft,assembler_station=assembler_station))
    sleeve = together and photo_cords(f"{p.name}/{node['identity']}" for p in basement
                                      for node in p.machine.document["nodes"])
    placements = (
        *basement,
        Placement("yard", rear_yard(), (CUTAWAY_LEFT,GRADE,0)),
        Placement("photo_studio",photo_studio(east_wall=not dark,studio_service=sleeve,inset_panel=utilities,
                                             front_extension=front_extension,back=DARK_BACK if dark else 0.,
                                             camera_media=camera_media),
                  (CUTAWAY_DIVIDER,GRADE,0)),
        Placement("dark_studio",dark_studio(STUDIO_HEIGHT,SIGNAL_SLEEVE,east_wall=not stair,west_shared=photo,west_open=photo,
                                             lighting=plan.dark_lighting),
                  (CUTAWAY_RIGHT,GRADE,0)),
        Placement("stairwell",stairs_and_landing(GRADE,STUDIO_HEIGHT,CUTAWAY_DEPTH,entry_open_deg=32 if sectioned else 0,
                  west_lower_shared="equipment" not in omitted,west_upper_shared=photo,east_upper_shared=dark,
                  east_lower_shared=dark and plan.finish_basement),
                  (CUTAWAY_RIGHT,0,0)),
    )
    placed = [p for p in placements if p.name not in omitted]
    if dark and "photo_studio" not in omitted:
        placed.append(Placement("studio_arch",arch_wall(DARK_BACK,DARK_FRONT,STUDIO_HEIGHT),
                                (CUTAWAY_RIGHT,GRADE,0),yaw(-math.pi/2)))
        # A dimmer on each face of the south pier, at switch height.
        pier_z, half = DARK_FRONT-.30, .083
        placed.append(Placement("divider_dimmer_bright",divider_dimmer("bright"),
                                (CUTAWAY_RIGHT-half,GRADE+1.20,pier_z),yaw(-math.pi/2)))
        placed.append(Placement("divider_dimmer_dark",divider_dimmer("dark"),
                                (CUTAWAY_RIGHT+half,GRADE+1.20,pier_z),yaw(math.pi/2)))
    if stair and dark:
        placed.append(Placement("dark_entry",party_wall("dark-entry-wall",DARK_DEPTH,STUDIO_HEIGHT,
                              .34-DARK_BACK,dark=True,dark_on_left=True,open_deg=40 if sectioned else 0),
                                (CUTAWAY_RIGHT+DARK_WIDTH,GRADE,DARK_BACK)))
        placed.extend(p for p in dwelling_wing(DWELLING_X,garage_pose=garage_pose,
                                              plan=plan,sectioned=sectioned,sheet_panels=sheet_panels,
                                              studio_front=studio_front,rack_printer=assembler_station,
                                              cable_products=cable_products)
                      if p.name not in omitted)
    if stair and "equipment" not in omitted:
        placed.append(Placement("stair_portal",party_wall("stair-party-wall",CUTAWAY_DEPTH,CUTAWAY_HEIGHT,2.04,
                                                          service_passage=dark,open_deg=4 if sectioned else 0),
                                (CUTAWAY_RIGHT,0,0)))
    building = assemble_rooms(customize_room(p,plan) for p in placed)
    building.document["outdoor_sun"] = {key:list(value) for key,value in HOUSE_SUN.items()}
    site=next((p for p in placed if p.name=="site"),None)
    if site is not None:
        building.document["site"]=site.machine.document
    from house_wall_geometry import apply_wall_edits
    apply_wall_edits(building.document,plan)
    if plan.door_openings:
        from house_openings import apply_openings

        apply_openings(building.document,plan)
    building.document["home_name"]=plan.name
    building.document["architectural_view"]={"clip_depth_m":plan.clip_depth_m if sectioned else None,
         "plane_z_m":HOUSE_FRONT+plan.vestibule_depth-plan.clip_depth_m
             if sectioned and plan.clip_depth_m is not None else None,
         "service_layers":list(plan.service_layers)}
    install_services(building.document, photo=together, signal=dark and "equipment" not in omitted,
                     lab_signal=bool(racks))
    from blueprint_machine import install_fiber, install_projection_cable
    if utilities:
        install_home_services(building.document,grade=GRADE,solar_travel_deg=plan.solar_travel_deg)
        from photo_desk import install_cord
        install_cord(building.document)
        from studio_cords import install_cords
        install_cords(building.document)
    if any(node["identity"]=="bedrooms_roof/gable-roof.rear_deck" for node in building.document["nodes"]):
        install_trenches(building.document,covers=plan.trench_covers)
    install_projection_cable(building.document)
    install_fiber(building.document)
    building.document["view"]="cutaway" if sectioned else "enclosed"
    if sectioned:
        for node in building.document["nodes"]:
            layer={"water":"water","extract":"ventilation","electrical":"electrical","solar":"electrical",
                   "outdoor_meter":"electrical","branch_wiring":"electrical",
                   "studio_services":"electrical","network_wiring":"electrical",
                   "roof_services":"electrical"}.get(node["identity"].partition("/")[0])
            layer=node.get("service_layer",layer)
            if layer and layer not in plan.service_layers:
                node["render_primitive"]=False
                node["view_hidden"]=True
            if plan.clip_depth_m is not None:
                continue
            if node.get("cutaway_hidden"):
                node["render_primitive"]=False
            if material:=node.get("cutaway_material"):
                node["physical_material"]=node["material"]
                node["material"]=material
                node["part_role"]="section-wall"
    return building


BUILDING_PARTS = {"room/marble-photo-studio": photo_studio,
                  "room/dark-studio": lambda: dark_studio(STUDIO_HEIGHT,SIGNAL_SLEEVE),
                  "fluorescent-shop-light": shop_light,
                  "section-gable-roof": lambda: pitched_roof(width=4.5,back=HOUSE_BACK,front=HOUSE_FRONT,
                                                            rise=1.25,section_front=2.75)}
