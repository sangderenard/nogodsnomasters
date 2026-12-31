"""Reusable residential furniture, room programmes, and yard geometry."""
import math

import numpy as np

import connector_bin as cbin
from house_parts import assembled, domestic_room, room_light, shop_light
import dyno_desk
from house_lab import BAY_BACK, BAY_FRONT, glazed_bay, lab_equipment, lab_rack_row, pit_bounds, pit_extent
from light_table_parts import _machine
from light_table_scene import Placement, yaw
from room_parts import _box, hung_door


def utility_workbench(*, machine_service=False):
    m=_machine("utility-bench","Utility workbench","Wood top on a steel frame.")
    width=.90 if machine_service else .69
    m.parts.append(_box("utility-bench.top",(-width,.88,-.31),(width,.935,.31),"studio-oak",
                        machine_service=machine_service))
    for i,x in enumerate((-.62-(width-.69),.62+(width-.69))):
        for j,z in enumerate((-.24,.24)):
            m.parts.append(_box(f"utility-bench.leg_{i}_{j}",(x-.024,0,z-.024),
                                (x+.024,.88,z+.024),"galvanized-steel"))
    if machine_service:
        from print_labels import decal

        m.parts.extend((
            _box("utility-bench.notebook-cover",(.48,.935,-.129),(.77,.940,.129),"black-nylon"),
            _box("utility-bench.notebook",(.49,.940,-.123),(.76,.948,.123),"white-enamel",
                 workbench_notebook=True),
            _box("utility-bench.notebook-spine",(.48,.940,-.129),(.496,.950,.129),"black-nylon"),
            decal("utility-bench.notebook-label","CHIP NOTEBOOK",(.625,.948,.063),(1.,0.,0.),(0.,1.,0.),.009,
                  ink="pad-black"),
            _box("utility-bench.panel-sketchbook-cover",(.49,.935,.151),(.80,.939,.295),"black-nylon"),
            _box("utility-bench.panel-sketchbook",(.50,.939,.156),(.79,.948,.289),"white-enamel",
                 workbench_panel_sketchbook=True),
            decal("utility-bench.panel-sketchbook-label","PANEL SKETCHBOOK",(.644,.948,.222),
                  (1.,0.,0.),(0.,1.,0.),.008,ink="pad-black"),
            _box("utility-bench.circuit-sketchbook",(.18,.936,-.139),(.44,.949,.135),"white-enamel",
                 workbench_circuit=True),
            decal("utility-bench.circuit-sketchbook-label","PCB LAYOUT",(.31,.949,.036),
                  (1.,0.,0.),(0.,1.,0.),.011,ink="pad-black"),
        ))
    return m


def cold_storage(kind):
    chest=kind=="chest-freezer"
    w,h,d=(1.04,.90,.67) if chest else (.79,1.78,.73)
    m=_machine(kind,kind.replace("-"," ").title(),"Insulated household cold-storage cabinet.")
    m.parts.append(_box(f"{kind}.body",(-w/2,.033,-d/2),(w/2,h-.056,d/2-.03),
                        "washer-enamel",role="refrigerated-cabinet",home_module=kind))
    if chest:
        m.parts.append(_box(f"{kind}.lid",(-w/2,h-.057,-d/2),(w/2,h,d/2),"white-stucco"))
        m.parts.append(_box(f"{kind}.handle",(-.13,h-.06,d/2),(.13,h-.028,d/2+.045),"steel-plate"))
    else:
        for name,y0,y1 in (("freezer",1.22,h),("fridge",.045,1.21)):
            m.parts.append(_box(f"{kind}.{name}_door",(-w/2,y0,d/2-.031),(w/2,y1,d/2),
                                "white-stucco"))
            m.parts.append(_box(f"{kind}.{name}_handle",(.23,y0+.16,d/2),(.26,y0+.41,d/2+.048),
                                "galvanized-steel"))
    return m


def sofa():
    m=_machine("sectional-sofa","Rumpus room sofa","Upholstered three-seat sofa.")
    for name,lo,hi in (
        ("base",(-1.20,.08,-.45),(1.20,.37,.45)),("back",(-1.20,.36,-.45),(1.20,.83,-.22)),
        ("arm_l",(-1.20,.35,-.23),(-.97,.64,.45)),("arm_r",(.97,.35,-.23),(1.20,.64,.45)),
        ("seat",(-.97,.37,-.22),(.97,.49,.43)),
    ):
        m.parts.append(_box(f"sectional-sofa.{name}",lo,hi,"studio-carpet"))
    return m


def basement_program(entry_x,split_x,right_x,back,front,height,garage_width,*,lab_front,sectioned=False,
                     sheet_panels=None,network_players=(1,),rack_printer=False,cable_products=(),
                     public_player_seats=0,seated_text=False):
    left=split_x-entry_x
    right=right_x-split_x
    divide=BAY_BACK
    offset=right-garage_width
    pit=[(a+offset,b+offset,c,d) for a,b,c,d in pit_bounds(garage_width)]
    pa,pb,pc,pd=pit_extent(pit)
    # The office takes the lab's back end from wall to wall, to past the pit's front edge. Under the garage its ceiling
    # is the garage floor's own steel deck and beams.
    bay_front=BAY_FRONT
    door_x=offset+.64
    # The plant room is reached by the freight hall (freight_access.py): its code stair from the cellar's rear door,
    # and its sidewalk freight elevator from the back yard.
    import freight_access
    plant_x0=.23
    annex=()
    if lab_front>front:
        from blueprint_machine import blueprint_machine, ceiling_projector, projection_wall
        from fabricator import bench_printer
        from house_compute import compute_rack
        from house_resident import resident_rack
        from learning_rack import avatar_learning_rack
        from sheet_metal_parts import brake_station, cutting_station, tone_cover_for_pickup
        from starter_garage import build_loose_machine
        from starter_garage_catalogue import INVENTORY
        rack_row = lab_rack_row(right,front,lab_front)
        resident_x, resident_z = rack_row["resident_rack"]
        compute_x, compute_z = rack_row["compute_rack"]
        wall=_machine("lab-retaining-wall","Front lab retaining wall","Concrete containment past the rumpus room.")
        wall.parts.append(_box("lab-retaining-wall.west",(-.21,0,front),(0,height,lab_front),
                               "concrete",role="room-wall",home_module="underground-retaining-wall"))
        driver = next(entry for entry in INVENTORY if entry.identity == "tool.bit-driver")
        bench_x, bench_z = right-1.03, lab_front-1.15
        desk_printer = () if rack_printer else (
            Placement("bench_printer",bench_printer(),(bench_x,.935,bench_z+.60),yaw(-math.pi/2)),)
        annex=(Placement("retaining_wall",wall,(0,0,0)),
               Placement("annex_light",room_light("clinical-annex",power=.80),(right*.53,height,(front+lab_front)/2)),
               # Light the front faces of the rear machine racks from the service aisle.
               Placement("rack_task_light",shop_light(model="4ft-2tube",drop_feet=.15,power=.90),
                         ((resident_x+compute_x)*.5,height,compute_z+.90)),
               Placement("annex_bench",utility_workbench(machine_service=True),(bench_x,0,bench_z),yaw(math.pi/2)),
               *desk_printer,
               Placement("bit_driver",build_loose_machine(driver,0),(bench_x-.10,.935,bench_z)),
               Placement("sheet_cutter",cutting_station(sheet_panels),(.68,0,lab_front-.58),yaw(math.pi)),
               Placement("sheet_brake",brake_station(tone_cover_for_pickup()),(1.72,0,lab_front-.58),yaw(math.pi)),
               # The resident rack now includes its HAL panel and AI controls (2026-12-21).
               Placement("resident_rack",resident_rack(power_drop=height,ai=True,public_player_seats=public_player_seats,seated_text=seated_text,geometry_filter_retrofit=seated_text or any(
                   cut.workpiece.blank.pattern.part.startswith("geometry-filter.") for cut in sheet_panels or ())),
                   (resident_x,0,resident_z)),
               Placement("avatar_rack",avatar_learning_rack(power_drop=height,switched_on=network_players),
                   ((resident_x+compute_x)*.5,0,resident_z)),
               Placement("compute_rack",compute_rack(power_drop=height,cable_products=cable_products),(compute_x,0,compute_z)),
               Placement("blueprint_machine",blueprint_machine(),(right*.52,0,lab_front-.64),yaw(math.pi)),
               Placement("ceiling_projector",ceiling_projector(),(right*.78,height,lab_front-3.21)),
               Placement("projection_wall",projection_wall(),(right*.78,1.60,lab_front-.027)))
    return (
        Placement("rumpus_room",domestic_room("rumpus-room",left,height=height,back=back,front=front,
                  interfaces=("west","east"),rear_window="solid",section_front=True,
                  furnishings=(Placement("sofa",sofa(),(2.12,0,2.42)),)),
                  (entry_x,0,0)),
        Placement("clinical_lab",domestic_room("clinical-lab",right,height=height,back=divide,front=lab_front,
                  interfaces=("west",),rear_window="solid",section_front=True,
                  rear_entry=door_x,glass_entry=True,entry_open_deg=28 if sectioned else 0,
                  ceiling_aperture=(offset,right,divide,bay_front),floor_aperture=(0,right,divide,bay_front),
                  furnishings=(Placement("lab_freezer",cold_storage("chest-freezer"),(2.28,0,2.97)),
                               *lab_equipment(right),*annex)),
                  (split_x,0,0)),
        Placement("clinical_service_bay",glazed_bay(right,bay_front-divide,height,
                  sectioned=sectioned,pan=(pa,pb,pc-divide,pd-divide),
                  furnishings=(Placement("lab_bench",utility_workbench(),(1.22,0,-1.65-divide)),
                               *dyno_desk.placements(right-dyno_desk.LENGTH-.04,.03))),
                  (split_x,0,divide)),
        # The cellar is the service hall: the bay's glass door on its front, the plant stair down at its east end.
        Placement("cellar",domestic_room("cellar",right,height=height,back=back,front=divide,
                  interfaces=("west","front"),rear_window="solid",rear_entry=freight_access.CELLAR_DOOR_X,
                  entry_frame_only=True),
                  (split_x,0,0)),
        Placement("plant_room",plant_room(right-plant_x0,back+.26,bay_front,
                  hall=(freight_access.HALL_X[0]-plant_x0,freight_access.HALL_X[1]-plant_x0,freight_access.HALL_HEIGHT)),
                  (split_x+plant_x0,-PLANT_DEPTH,0)),
        *freight_access.placements(split_x),
    )


PLANT_DEPTH=4.40     # the plant room floor, below the basement floor: 4.05 m clear for the set and its gantry
PLANT_HEADROOM=.35   # its walls stop under the services run beneath the basement floor


def plant_room(width,back,front,*,hall):
    """A cast-in-place concrete room under the service bay and the hall, for the generating plant. Its rear wall is
    open to the freight hall (`hall`: x0, x1 and the opening's height), which leads to its stair and its elevator."""
    height=PLANT_DEPTH-PLANT_HEADROOM
    hall_x0,hall_x1,hall_height=hall
    shell=_machine("plant-room-shell","Plant room","Concrete slab and walls under the service bay.")
    shell.parts.append(_box("plant-room-shell.floor",(0,-.25,back),(width,0,front),"concrete",
                            role="floor-slab",room_finish="floor"))
    t=.25
    # Carry the finished floor through the thickness of the rear opening to the hall slab.
    shell.parts.append(_box("plant-room-shell.floor_rear",(hall_x0,-.25,back-t),(hall_x1,0,back),"concrete",
                            role="floor-slab",room_finish="floor"))
    # A ceiling deck closes the plant room below the services cavity without
    # changing its designed clear height or the freight opening.
    shell.parts.append(_box("plant-room-shell.ceiling",(-t,height,back-t),(width+t,height+.12,front+t),"concrete",
                            role="roof-slab",room_finish="ceiling"))
    for name,lo,hi in (("rear_west",(-t,-.25,back-t),(hall_x0,height,back)),
                       ("rear_east",(hall_x1,-.25,back-t),(width+t,height,back)),
                       ("rear_header",(hall_x0,hall_height,back-t),(hall_x1,height,back)),
                       ("front",(-t,-.25,front),(width+t,height,front+t)),
                       ("west",(-t,-.25,back),(0,height,front)),("east",(width,-.25,back),(width+t,height,front))):
        shell.parts.append(_box(f"plant-room-shell.{name}_wall",lo,hi,"concrete",role="room-wall",
                                home_module="underground-retaining-wall"))
    parts=[Placement("shell",shell,(0,0,0)),
           Placement("ceiling_light",room_light("plant-room"),(width*.42,height,(back+front)/2))]
    return assembled("plant-room","Plant room",parts,
                     room={"level":"ground","size_m":[width,height,front-back],"back_m":back,
                           "contents":[p.name for p in parts]})


def personal_computer():
    m=_machine("desk-pc","Personal computer","Desktop tower, monitor, keyboard and mouse.")
    for name,lo,hi,material in (
        ("tower",(.37,0,-.23),(.58,.39,.09),"black_anodize"),
        ("monitor",(-.31,.14,-.22),(.25,.47,-.15),"black_matte_paint"),
        ("screen",(-.29,.16,-.15),(.23,.45,-.147),"display-screen"),
        ("stand",(-.076,.026,-.195),(.042,.147,-.148),"black_anodize"),
        ("foot",(-.145,0,-.237),(.12,.026,-.11),"black_anodize"),
        ("keyboard",(-.26,.001,.018),(.19,.025,.171),"black_matte_paint"),
        ("mouse",(.247,.001,.056),(.316,.028,.164),"black_anodize"),
        ("speaker",(-.54,.001,-.197),(-.432,.184,-.077),"black_anodize"),
        ("drive_dock",(.33,.001,.105),(.55,.041,.164),"galvanized-steel"),
    ):
        m.parts.append(_box(f"desk-pc.{name}",lo,hi,material,role="office-computer"))
    return m


def parlor_seat(name,width,*,upholstery="bed-throw"):
    m=_machine(name,name.replace("-"," ").title(),"Turned feet, upholstered cushions, and a timber frame.")
    x=width/2
    for label,lo,hi,finish in (
        ("frame",(-x,.12,-.35),(x,.35,.35),"door-panel"),
        ("back",(-x,.34,-.35),(x,.93,-.14),upholstery),
        ("cushion",(-x+.11,.34,-.13),(x-.11,.48,.335),upholstery),
        ("left_arm",(-x,.29,-.145),(-x+.105,.65,.31),upholstery),
        ("right_arm",(x-.105,.29,-.145),(x,.65,.31),upholstery),
    ):
        m.parts.append(_box(f"{name}.{label}",lo,hi,finish,role="parlor-seating"))
    for side in (-1,1):
        for z in (-.25,.25):
            m.parts.append(cbin._lathe(f"{name}.foot_{side}_{z}",(side*(x-.09),0,z),(0,1,0),
                                      [(0,.028),(.036,.036),(.10,.021),(.145,.032)],
                                      "door-panel",segments=12,role="turned-furniture-foot"))
    return m


BULLETIN_ENV="STUDIO_BULLETIN_DIR"


def bulletin_board(width=1.20,height=.90):
    """A cork board for the office wall, facing +x. Its pinned documents are the text files in the
    folder named by STUDIO_BULLETIN_DIR, read when the board is opened."""
    board=_machine("bulletin-board","Office bulletin board",
                   f"Cork board; its pinned documents are the text files in ${BULLETIN_ENV}.")
    w,h,frame=width/2,height/2,.025
    board.parts.append(_box("bulletin-board.cork",(0,-h,-w),(.018,h,w),"cork-board",
                            role="bulletin-board",office_bulletin={"folder_env":BULLETIN_ENV}))
    for name,lo,hi in (("top",(0,h,-w-frame),(.028,h+frame,w+frame)),("bottom",(0,-h-frame,-w-frame),(.028,-h,w+frame)),
                       ("left",(0,-h,-w-frame),(.028,h,-w)),("right",(0,-h,w),(.028,h,w+frame))):
        board.parts.append(_box(f"bulletin-board.frame_{name}",lo,hi,"studio-oak",role="frame"))
    for k,(z,y,tilt) in enumerate(((-.36,.16,.04),(.02,.20,-.03),(.38,.12,.02),(-.20,-.22,-.02),(.24,-.20,.05))):
        sheet=_box(f"bulletin-board.sheet_{k}",(.018,y-.148,z-.105),(.020,y+.148,z+.105),"bond-paper",role="pinned-sheet")
        board.parts.append(sheet)
        board.parts.append(_box(f"bulletin-board.pin_{k}",(.020,y+.120,z-.007),(.030,y+.134,z+.007),"cable-band-red",
                                role="push-pin"))
    return board


def office_furnishings(width,back,front):
    import office_store
    import records_cabinet
    from office_printer import paper_printer
    from print_labels import decal
    from stock import catalogue_items

    x=width*.52
    desk_z=back+min(1.21,(front-back)*.36)
    desk=utility_workbench()
    catalogue = {key:{"description":part.what,"bin":part.held,"typical":part.typical}
                 for key,part in catalogue_items().items()}
    desk.parts.extend((
        _box("utility-bench.parts-catalogue",(-.60,.935,-.14),(-.34,.950,.10),"entry-door-blue",
             office_parts_catalogue=catalogue),
        decal("utility-bench.parts-catalogue-label","PARTS CATALOGUE",(-.47,.951,-.02),
              (1.,0.,0.),(0.,1.,0.),.010,ink="pad-white"),
        _box("utility-bench.equipment-catalogue",(-.30,.935,-.14),(-.06,.952,.10),"beige-wrinkle-paint",
             office_equipment_catalogue=True),
        decal("utility-bench.equipment-catalogue-label","PREBUILT EQUIPMENT",(-.18,.953,-.02),
              (1.,0.,0.),(0.,1.,0.),.009,ink="pad-white"),
        _box("utility-bench.mail-tray",(.34,.935,-.14),(.65,.942,.14),"black-nylon",office_mail=True),
        _box("utility-bench.mail-tray-back",(.34,.942,-.14),(.65,.97,-.13),"black-nylon"),
        _box("utility-bench.mail-tray-left",(.34,.942,-.13),(.35,.96,.14),"black-nylon"),
        _box("utility-bench.mail-tray-right",(.64,.942,-.13),(.65,.96,.14),"black-nylon"),
        decal("utility-bench.mail-tray-label","LETTERS",(.495,.943,.105),
              (1.,0.,0.),(0.,1.,0.),.008,ink="pad-white"),
    ))
    chair=parlor_seat("desk-chair",.63,upholstery="studio-carpet")
    guest=parlor_seat("guest-chair",.54,upholstery="studio-carpet")
    return (
        Placement("desk",desk,(x,0,desk_z)),
        Placement("pc",personal_computer(),(x+.13,.935,desk_z)),
        Placement("desk_chair",chair,(x,0,desk_z-.69)),
        Placement("guest_left",guest,(x-.46,0,desk_z+.81),yaw(math.pi)),
        Placement("guest_right",guest,(x+.46,0,desk_z+.81),yaw(math.pi)),
        Placement("paper_printer",paper_printer(),(width-.47,0,desk_z+.88),yaw(-math.pi/2)),
        Placement("couch",parlor_seat("office-couch",min(1.63,width-.30)),
                  (width*.46,0,front-.43),yaw(math.pi)),
        Placement("bulletin",bulletin_board(),(.005,1.45,(back+front)*.5)),
        Placement("safe",office_store.house_safe(),(width-.36,0,back+.34)),
        Placement("records_cabinet",records_cabinet.records_cabinet(),(width-.88,0,back+.34)),
    )


def wall_clock():
    from dataclasses import asdict
    import pcb
    from game_io_parts import CLOCK_ORDER

    clock = _machine("wall-clock","House clock","Opens the house canvas and its timing controls.")
    position = pcb.Signal("i64", rate_hz=60., meaning="Player place index")
    seconds = pcb.Signal("f64", rate_hz=60., meaning="Room realtime")
    controller = pcb.Chip("clock", "nodus", (
        pcb.Pin("player_place", "in", position), pcb.Pin("room_realtime", "out", seconds),
        pcb.Pin("orders", "in", CLOCK_ORDER),
    ), source="nodus.studio.house_clock")
    circuit = pcb.Machine("house-clock", [pcb.Board("main", [controller])],
                          [pcb.Connector("Game world time","clock.orders",kind="clock-socket")])
    clock.parts.extend((
        _box("wall-clock.main", (-.054,-.042,.014), (.054,.042,.016),
             "fr4-laminate", role="circuit-board", pcb_machine=asdict(circuit)),
        cbin._lathe("wall-clock.case",(0,0,0),(0,0,1),
                    [(0,0),(0,.166),(.032,.166),(.037,.154),(.037,0)],
                    "studio-oak",segments=64),
        cbin._lathe("wall-clock.dial",(0,0,.038),(0,0,1),
                    [(0,0),(0,.152),(.002,.152),(.002,0)],
                    "white-enamel",role="control-button",control_role="momentary",
                    control_label="House canvas",clock_control="open",segments=64,
                    front_control_face=True),
    ))
    for mark in range(12):
        angle = mark*math.pi/6
        x,y = .128*math.sin(angle),.128*math.cos(angle)
        clock.parts.append(cbin._lathe(f"wall-clock.mark_{mark}",(x,y,.040),(0,0,1),
                            [(0,0),(0,.003),(.001,.003),(.001,0)],"black-nylon",segments=8))
    for name, angle, length, breadth in (("hour",305,.071,.006),("minute",48,.109,.003)):
        direction = np.array((math.sin(math.radians(angle)),math.cos(math.radians(angle)),0.))
        across = np.array((direction[1],-direction[0],0.))
        clock.parts.append(cbin._box(f"wall-clock.{name}",direction*length/2+(0,0,.043),
                       (breadth,length/2,.0015),np.asarray((across,direction,(0,0,1))),"black-nylon"))
    return clock


def vestibule(width,back,front,height):
    shell=_machine("vestibule-shell","Vestibule shell","Weather lobby with a street-facing door.")
    shell.parts.append(_box("vestibule-shell.floor",(0,-.15,back),(width,0,front),"studio-oak"))
    shell.parts.append(_box("vestibule-shell.ceiling",(0,height,back),(width,height+.13,front),"white-stucco"))
    shell.parts.append(_box("vestibule-shell.east",(width,0,back),(width+.13,height,front),"house-plaster"))
    x=(width-1.04)/2
    for name,a,b,y in (("left",0,x,0),("right",x+1.04,width,0),("head",x,x+1.04,2.18)):
        shell.parts.append(_box(f"vestibule-shell.front_{name}",(a,y,front),(b,height,front+.13),
                                "house-plaster",cutaway_hidden=True))
    door=hung_door(finish_faces=("entry-door-blue","white-stucco"))
    for part in door.parts:
        part.attributes["cutaway_hidden"]=True
        if part.part_role=="door-leaf":
            part.attributes["door_lock"]={"action":"unlock","locked":False}
    decoration=_machine("vestibule-decoration","Parlor decorations","Framed art and a waiting room runner.")
    decoration.parts.extend((
        _box("vestibule-decoration.runner",(width*.39,.003,back+.34),(width*.61,.011,front-.57),"bed-throw"),
        _box("vestibule-decoration.picture_frame",(width-.015,1.31,back+.75),(width,1.95,back+1.47),"door-panel"),
        _box("vestibule-decoration.picture",(width-.02,1.377,back+.807),(width-.014,1.88,back+1.41),"bath-tile"),
    ))
    sofa_z=(back+front)/2+.31
    parts=[Placement("shell",shell,(0,0,0)),Placement("front_door",door,(x+1.04,0,front),yaw(math.pi)),
           Placement("light",room_light("vestibule"),(width/2,height,(back+front)/2)),
           Placement("decoration",decoration,(0,0,0)),
           Placement("clock",wall_clock(),(width,1.83,back+2.04),yaw(-math.pi/2)),
           Placement("east_settee",parlor_seat("parlor-settee",1.44),(width-.40,0,sofa_z),yaw(-math.pi/2))]
    if width>=2.75:
        parts.append(Placement("west_settee",parlor_seat("parlor-settee",1.44),(.40,0,sofa_z),yaw(math.pi/2)))
    return assembled("vestibule","Vestibule",parts,
                     room={"size_m":[width,height,front-back],"back_m":back,"level":"ground","contents":[p.name for p in parts]})


def ensuite(width,depth,height):
    m=_machine("master-bath","Master bath","Two vanities, a stone shower, and a walk-in tub.")
    sx=width-1.10
    door_left=(width-1.04)/2
    m.parts.extend((
        _box("master-bath.floor",(0,0,0),(width,.009,depth),"bath-tile"),
        _box("master-bath.east",(width-.043,0,0),(width,height,depth),"house-plaster",role="room-wall"),
        _box("master-bath.shower_tray",(sx,.011,1.13),(width-.07,.075,2.53),"reference-gray",role="stone-shower"),
        _box("master-bath.shower_stone",(width-.110,.071,1.11),(width-.047,2.18,2.53),"reference-gray",
             role="stone-shower",home_module="stone-shower"),
        _box("master-bath.shower_screen",(sx-.014,.068,1.62),(sx,2.06,2.52),"clear-glass",role="shower-screen"),
        _box("master-bath.toilet",(width-.70,.014,.19),(width-.19,.41,.76),"bath-porcelain"),
        _box("master-bath.tub_base",(.11,.034,1.10),(.89,.177,2.59),"bath-porcelain",role="walk-in-tub",
             home_module="walk-in-tub"),
        _box("master-bath.tub_far",(.11,.159,1.10),(.20,.64,2.59),"bath-porcelain"),
        _box("master-bath.tub_foot",(.19,.159,2.48),(.89,.64,2.59),"bath-porcelain"),
        _box("master-bath.tub_back",(.19,.159,1.10),(.89,.64,1.22),"bath-porcelain"),
        _box("master-bath.tub_side_front",(.81,.159,1.22),(.89,.64,1.65),"bath-porcelain"),
        _box("master-bath.tub_side_rear",(.81,.159,2.12),(.89,.64,2.48),"bath-porcelain"),
        _box("master-bath.tub_door",(.822,.159,1.65),(.89,.632,2.12),"bath-porcelain",
             role="tub-access-leaf",joint={"type":"revolute","axis":[0,1,0],"limit_deg":[0,92],
             "action":"open","value_deg":0,"origin_offset":[0,-.20,-.235]}),
        _box("master-bath.tub_seat",(.20,.33,1.22),(.81,.369,1.58),"bath-porcelain"),
    ))
    for i,x in enumerate((.54,1.39)):
        m.parts.extend((
            _box(f"master-bath.vanity_{i}",(x-.35,0,.10),(x+.35,.83,.59),"studio-oak",
                 role="vanity",home_module="master-bath-vanity"),
            cbin._lathe(f"master-bath.basin_{i}",(x,.829,.355),(0,1,0),
                        [(0,.053),(0,.20),(.075,.218),(.075,.188),(.031,.052)],"bath-porcelain",
                        segments=32,role="basin"),
            _box(f"master-bath.mirror_{i}",(x-.30,1.03,.036),(x+.30,1.84,.055),"aluminum_mirror"),
            cbin._tube(f"master-bath.tap_{i}",[(x,.83,.14),(x,1.045,.14),(x,1.045,.233)],
                       .013,"nickel-plate",role="faucet"),
        ))
    for label,a,b,y in (("left",0,door_left,0),("right",door_left+1.04,width,0),
                        ("head",door_left,door_left+1.04,2.18)):
        m.parts.append(_box(f"master-bath.front_{label}",(a,y,depth),(b,height,depth+.13),
                            "house-plaster",role="room-wall"))
    door=hung_door(open_deg=0)
    parts=[Placement("shell",m,(0,0,0)),Placement("entry",door,(door_left+1.04,0,depth),yaw(math.pi)),
           Placement("light",room_light("ensuite"),(width/2,height,depth/2))]
    return assembled(m.identity,m.label,parts,
                     room={"size_m":[width,height,depth],"back_m":0.,"level":"upper","contents":[p.name for p in parts]})


def front_drive(machine,garage_edge,grade,east_setback,front_z):
    """Connected driveway slabs along the side exit and a quarter turn toward the lot front."""
    radius=min(2.08,max(.16,.54*east_setback))
    half=min(1.43,.39*east_setback)
    start_x,z=garage_edge+max(.35,half/2),-.525
    path=[(garage_edge,z)]
    path.extend((start_x+radius*math.sin(a),z+radius*(1-math.cos(a)))
                for a in np.linspace(0,math.pi/2,9))
    path.append((path[-1][0],front_z))
    for index,(start,end) in enumerate(zip(path,path[1:])):
        a,b=np.asarray(start),np.asarray(end)
        t=(b-a)/np.linalg.norm(b-a)
        center=(a+b)/2
        along=(t[0],0,t[1])
        across=(-t[1],0,t[0])
        m=.0 if index==0 else .085
        name="driveway" if index==0 else f"driveway_{index:02d}"
        machine.parts.append(cbin._box(f"{machine.identity}.{name}",(center[0],grade+.014,center[1]),
                         (np.linalg.norm(b-a)/2+m,.012,half),(along,(0,1,0),across),
                         "yard-paver",role="driveway-slab"))
    return path


def driveway_wall(x,back,front):
    m=_machine("driveway-wall","Brick driveway wall","Low masonry screen along the side of the back yard.")
    m.parts.append(_box("driveway-wall.mortar",(x-.11,0,back),(x+.11,.84,front),"rear-masonry-mortar"))
    for row in range(7):
        for i,z in enumerate(np.arange(back-(row%2)*.18,front,.36)):
            a,b=max(back,z),min(front,z+.35)
            if b>a:
                m.parts.append(_box(f"driveway-wall.brick_{row}_{i}",(x-.124,.006+row*.12,a),
                                     (x+.124,.119+row*.12,b),f"rear-masonry-{(i+row)%3}"))
    m.parts.append(_box("driveway-wall.coping",(x-.15,.84,back),(x+.15,.895,front),"reference-gray"))
    return m

# ---- manufactured products declared beside their definition (manufacture.py: make / model / version / lot / batch)
import manufacture  # noqa: E402

manufacture.declare_catalogue("furniture", ("desk-chair", "guest-chair", "office-couch", "parlor-settee",
                                            "sectional-sofa"), make="Studio", version="1", lot="kiln-dried-pine-1",
                              batch="0", made_by=manufacture.FABRICATOR["woodshop"])
manufacture.declare_catalogue("appliance", ("desk-pc", "chest-freezer", "fridge-freezer", "laundry"),
                              make=manufacture.SUPPLIER, version="1", lot="vendor-stock-1", batch="vendor-run-1",
                              made_by="", source="purchased")
