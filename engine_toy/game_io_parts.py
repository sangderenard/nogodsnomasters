"""The game rack's removable media bays and controller interface."""

import board_layout
import pcb
import panel_adjusters
import print_labels
import timing_card
from dataclasses import asdict

from room_parts import _box
from synth_rack_parts import rack_chassis


AI_CONTROL=pcb.Signal("i64",5,1,120.,"Walk / Collide control frame")
# forward, strafe, look x/y in mouse counts, look x/y in radians, action flags, present.
PLAYER_CONTROL=pcb.Signal("f64",8,1,120.,"player control frame")
# What only the window's main thread can read: mouse motion x/y and whether the game holds the cursor.
MOUSE_HAND=pcb.Signal("f64",3,1,120.,"mouse motion and play")
AI_ROUTED_CONTROL=pcb.Signal("i64",6,1,120.,"Walk / Collide actor and control frame")
# The Antenna Driver's signals: the dump the system-call bridge hands it, what its receiver sends on, and the one
# video wire its transmitter carries out to the window.
SDL_DUMP=pcb.Signal("f64",36,1,120.,"SDL dump: keys, mouse, pads")
HELD_KEYS=pcb.Signal("i64",8,1,120.,"held keys")
GAMEPAD=pcb.Signal("f64",8,1,120.,"gamepad state")
WINDOW_VIDEO=pcb.Signal("i64",8,1,120.,"window video frame")
FRONT_CONTROLLERS=4
BOT_CONTROLLERS=8
TURN_ORDER=pcb.Signal("i64",3,1,120.,"actor action and game energy interval")
TURN_SPAN=pcb.Signal("i64",4,1,1.,"round mode, connected actors, seed and energy")
TURN_MEMORY_ORDER=pcb.Signal("i64",6,1,1.,"managed state checkpoint, restore or commit request")
TURN_MEMORY_RECEIPT=pcb.Signal("i64",2,1,1.,"managed state receipt")
TURN_PERMIT=pcb.Signal("i64",3,1,120.,"actor action permission")
TURN_STATUS=pcb.Signal("i64",5,1,120.,"round actor, elapsed time and provisional energy")
CLOCK_ORDER=pcb.Signal("i64",3,1,120.,"HouseClockOrder")
SEAT_SWITCH_BANK=pcb.Signal("bool",8,1,1.,"eight independent player seat switch contacts")


def wired_game_io(automator):
    """Fit the two ends of the native device and admitted-player links."""
    from board_from_pcb import lay_out
    from house_compute import _fit_case_board
    from server_parts import fit_rj45

    identity = "game-io"
    case, (_, y), face = rack_chassis(identity, "Game I/O", "Wired first-person player controls.",
                                    units=2, depth=.19, rated_w=5., cooling="passive")
    jack = fit_rj45(case, name="head", label="WIRED INPUT", serves=False)
    # The board layout serializes wide frame pins as CLK, DATA, STB.
    device = pcb.Signal("i64", 1, 32, 120., "native keyboard, mouse, and pad sample")
    ethernet = pcb.Signal("i64", 1, 1, 120., "frame")
    mouse = pcb.Signal("i64", 8, 1, 120., "mouse sample and press counts")
    wheel = pcb.Signal("f64", 1, 1, 120., "mouse wheel")
    lens = pcb.Signal("f64", 5, 1, 120., "player lens adjustment")
    inventory = pcb.Signal("i64", 4, 1, 120., "inventory order")
    aim = pcb.Signal("i64", 1, 1, 60., "Walk / Collide aim")
    reticle = pcb.Signal("i32", 1, 1, 60., "reticle RGBA")
    head = pcb.Chip("head", "nodus", (
        pcb.Pin("line", "in", ethernet), pcb.Pin("device_input", "out", device), pcb.Pin("device_wheel", "out", wheel),
    ), source="tcp_byte_stream")
    desk = pcb.Chip("aim", "nodus", (
        pcb.Pin("ray", "in", aim), pcb.Pin("pointer", "out", reticle),
        pcb.Pin("device_input", "in", device), pcb.Pin("player_input", "out", device),
        pcb.Pin("device_wheel", "in", wheel), pcb.Pin("player_wheel", "out", wheel),
    ), source="control_desk")
    decoder = pcb.Chip("receiver", "nodus", (
        pcb.Pin("input", "in", device), pcb.Pin("keyboard", "out", HELD_KEYS),
        pcb.Pin("mouse", "out", mouse), pcb.Pin("pad_1", "out", GAMEPAD), pcb.Pin("pad_2", "out", GAMEPAD),
    ), source="sdl_input")
    controller = pcb.Chip("controllers", "nodus", (
        pcb.Pin("keyboard", "in", HELD_KEYS), pcb.Pin("mouse", "in", mouse),
        pcb.Pin("input_b", "in", PLAYER_CONTROL), pcb.Pin("wheel", "in", wheel),
        pcb.Pin("control", "out", PLAYER_CONTROL), pcb.Pin("player_lens", "out", lens),
        pcb.Pin("inventory_order", "out", inventory),
    ), source="game_controller")
    boards = [
        pcb.Board("controllers", [head, decoder, controller], [
            pcb.Trace("head.device_input", ("aim.device_input",)),
            pcb.Trace("head.device_wheel", ("aim.device_wheel",)),
            pcb.Trace("receiver.keyboard", ("controllers.keyboard",)),
            pcb.Trace("receiver.mouse", ("controllers.mouse",)),
        ]),
        pcb.Board("aim", [desk], [
            pcb.Trace("aim.player_input", ("receiver.input",)),
            pcb.Trace("aim.player_wheel", ("controllers.wheel",)),
        ]),
    ]
    leads = [
        pcb.Ribbon("device", "controllers", "aim", 10, {"head.device_input": 2, "head.device_wheel": 5}, (1, 10)),
        pcb.Ribbon("admitted", "aim", "controllers", 10, {"aim.player_input": 2, "aim.player_wheel": 5}, (1, 10)),
    ]
    design = pcb.Machine("wired-player-hand", boards, [
        pcb.Connector("Wired input", "head.line", jack.identity, "rj45"),
        pcb.Connector("Joystick Reader", "controllers.input_b", kind="controller"),
    ], ribbons=leads)
    io_job = lay_out(design, "controllers")
    aim_job = lay_out(design, "aim")
    _fit_case_board(case, design, f"{identity}.board", -.145, .105, job=io_job)
    _fit_case_board(automator, design, f"{automator.identity}.aim_board", -.12, .105, job=aim_job)
    case.parts.append(print_labels.decal(f"{identity}.legend", "GAME I/O", (-.155, y, face+.005),
                                         (1, 0, 0), (0, 0, 1), .005, ink="pad-white"))
    return case, design, {"controllers": io_job, "aim": aim_job}


def game_io(*, reserved_seats=4, public_seats=0, avatar=False):
    from blueprint_machine import fiber_port

    for value in (reserved_seats, public_seats):
        if type(value) is not int or not 0 <= value <= 255:
            raise ValueError("Player seat switches accept one unsigned byte per bank")
    import avatar_card

    identity="game-io"
    case,(_,y),face=rack_chassis(identity,"Game I/O","Removable memory and player input.",units=2,
                                depth=.19,rated_w=5.,cooling="passive")
    event=pcb.Signal("i64",1,1,120.,"controller event")
    state=pcb.Signal("i64",1,1,1.,"game state record")
    # The player's two inputs: A is the keyboard (read by the chip) with the mouse handed in by the window;
    # B is the Joystick Reader. The chip adds them into one control frame for Walk / Collide.
    controller=pcb.Chip("controllers","nodus",(
        pcb.Pin("input_a","in",MOUSE_HAND),pcb.Pin("input_b","in",PLAYER_CONTROL),
        pcb.Pin("control","out",PLAYER_CONTROL),pcb.Pin("event","out",event),
        pcb.Pin("reserved_seats","state",SEAT_SWITCH_BANK),
        pcb.Pin("public_seats","state",SEAT_SWITCH_BANK),
    ),source="nodus.studio.game.controllers",
        settings={"reserved_seats": reserved_seats, "public_seats": public_seats})
    dispatch=pcb.Chip("actions","nodus",(pcb.Pin("event","in",event),pcb.Pin("action","out",event)),
                      source="Studio event FIFO to Walk / Collide and context actions")
    receiver=pcb.Chip("ai_receiver","nodus",(
        pcb.Pin("ai_in","in",AI_CONTROL),
        pcb.Pin("ai_out","out",AI_ROUTED_CONTROL),
    ),source="nodus.studio.game.ai_receiver")
    save=pcb.Chip("memory","nodus",tuple(pcb.Pin(channel,"in",state) for channel in
                  ("edition","resident","inventory","soil","water","power","shop"))+
                  tuple(pcb.Pin(f"card_{i}","out",state) for i in range(1,5))+
                  (pcb.Pin("turn_order","in",TURN_MEMORY_ORDER),pcb.Pin("turn_receipt","out",TURN_MEMORY_RECEIPT)),
                  source="Studio memory card storage")
    platformer=pcb.Chip("platformer","nodus",(
        pcb.Pin("span","in",TURN_SPAN),
        *(pcb.Pin(f"source_{i}","in",TURN_ORDER) for i in range(1,FRONT_CONTROLLERS+BOT_CONTROLLERS+1)),
        pcb.Pin("memory_receipt","in",TURN_MEMORY_RECEIPT),
        pcb.Pin("actor_permit","out",TURN_PERMIT),
        pcb.Pin("memory_order","out",TURN_MEMORY_ORDER),
        pcb.Pin("world_time","out",CLOCK_ORDER),
        pcb.Pin("turn_state","out",TURN_STATUS),
    ),source="game_platformer")
    circuit=pcb.Machine(identity,[pcb.Board("controllers",[controller,dispatch,platformer],
                                          [pcb.Trace("controllers.event",("actions.event",))]),
                                 pcb.Board("memory",[save,*(avatar_card.chips()[0] if avatar else ())],avatar_card.chips()[1] if avatar else []),
                                 pcb.Board("ai-receiver",[receiver])],
                        [pcb.Connector("Keyboard / mouse","controllers.input_a",kind="controller"),
                         pcb.Connector("Joystick Reader","controllers.input_b",kind="controller"),
                         pcb.Connector("Reserved seats","controllers.reserved_seats",
                                       f"{identity}.reserved_seats.window_top", "panel-control"),
                         pcb.Connector("Public seats","controllers.public_seats",
                                       f"{identity}.public_seats.window_top", "panel-control")]+
                        [pcb.Connector(f"Controller {i}",f"platformer.source_{i}",f"{identity}.control_{i}","controller")
                         for i in range(1,FRONT_CONTROLLERS+1)]+
                        [pcb.Connector(f"Bot {i}",f"platformer.source_{FRONT_CONTROLLERS+i}",f"{identity}.bot_{i}","lc-duplex")
                         for i in range(1,BOT_CONTROLLERS+1)]+
                        [pcb.Connector("World time","platformer.world_time",kind="clock-socket")]+
                        [pcb.Connector(f"Card {i}",f"memory.card_{i}",kind="memory-card") for i in range(1,5)]+
                        [pcb.Connector(pin,f"ai_receiver.{pin}",f"{identity}.{pin}","lc-duplex")
                         for pin in ("ai_in","ai_out")])
    case.parts.append(_box(f"{identity}.board",(-.16,y-.021,-.10),(.16,y-.017,.050),"fr4-laminate",
                           role="circuit-board",pcb_machine=asdict(circuit),game_io_ai_board=True,game_platformer=True,
                           player_seats={"reserved": reserved_seats, "public": public_seats}))
    if avatar:                 # its chips run by the timing card beside the board
        clock=timing_card.machine(crystal_hz=16_000_000,boot=True)
        card=board_layout.board_mesh(timing_card.layout(clock),f"{identity}.timing",(.02,y-.006,-.098),(1.,0.,0.),(0.,0.,1.))
        card[0].attributes.update(pcb_machine=asdict(clock))
        case.parts+=card
    rear=next(part for part in case.parts if part.attributes.get("hull")=="back-panel")
    back=rear.position[2]-rear.half_extent_m[2]
    for role, label, x, value in (
        ("reserved_seats", "RESERVED", .088, reserved_seats),
        ("public_seats", "PUBLIC", .133, public_seats),
    ):
        case.parts.extend(panel_adjusters.recessed_dip(
            f"{identity}.{role}", (x, y, back), column=role, label=label,
            bits=[(value >> bit) & 1 for bit in range(8)],
        ))
    for pin,x in (("ai_in",-.083),("ai_out",-.039)):
        fiber_port(case,pin,(x,y,back),(0,0,-1),f"game_io_{pin}")
    for index,x in enumerate((-.175,-.145,-.115,-.008,.025,.058,.091,.124),1):
        fiber_port(case,f"bot_{index}",(x,y,back),(0,0,-1),f"game_io_bot_{index}")
    case.parts.append(_box(f"{identity}.status",(-.195,y+.018,face),(.18,y+.032,face+.004),
                           "black-nylon",game_io=True))
    case.parts.append(print_labels.decal(f"{identity}.legend","MEMORY     CONTROLLERS",(-.165,y+.025,face+.005),
                                         (1,0,0),(0,0,1),.005,ink="pad-white"))
    for slot in range(4):
        x=-.182+slot*.062
        case.parts.append(_box(f"{identity}.bay_{slot}",(x-.027,y-.021,face),(x+.027,y+.006,face+.005),"black-nylon"))
        case.parts.append(_box(f"{identity}.memory_card_{slot}",(x-.022,y-.016,face+.005),(x+.022,y+.001,face+.026),
                               "blackened_steel",memory_bay=slot+1))
    for index,x in enumerate((.052,.094,.136,.178),1):
        actor={1:"resident",2:"player"}.get(index)
        case.parts.append(_box(f"{identity}.control_{index}",(x-.016,y-.023,face),(x+.016,y+.005,face+.008),
                               "black-nylon",controller_port=index,**({"ai_receiver_seat":actor} if actor else {})))
        if actor:
            case.parts.append(_box(f"{identity}.receiver_{index}",(x-.014,y-.020,face+.008),(x+.014,y+.002,face+.029),
                                   f"cable-band-{'orange' if actor=='resident' else 'blue'}",wireless="bluetooth",ai_receiver=actor,ai_receiver_inserted=True))
        case.parts.append(print_labels.decal(f"{identity}.control_label_{index}",str(index),
                                             (x,y-.030,face+.001),(1,0,0),(0,0,1),.004,ink="pad-white"))
    return case


def blank_player_machine(avatars=()):
    """The level's player seats. `avatars` are the cards (avatar_card.Card) in its bays, the first in bay 1."""
    import avatar_card

    return avatar_card.write(game_io(public_seats=4, avatar=True), avatars)


def antenna_driver():
    """The 1U in-game wireless video transmitter driving the workshop dipole."""
    identity="antenna-driver"
    case,(_,y),face=rack_chassis(identity,"Antenna Driver","The house's in-game wireless programme transmitter.",
                                units=1,depth=.12,rated_w=2.,cooling="passive")
    radio=pcb.Chip("broadcast","nodus",(pcb.Pin("video","in",WINDOW_VIDEO),
                    pcb.Pin("radio_video","out",WINDOW_VIDEO)),source="radio_broadcast")
    circuit=pcb.Machine(identity,[pcb.Board("driver",[radio])],[
        pcb.Connector("Programme video","broadcast.video",kind="dvi"),
        pcb.Connector("Mast","broadcast.radio_video",kind="radio")])
    case.parts.append(_box(f"{identity}.board",(-.14,y-.016,-.07),(.14,y-.013,.030),"fr4-laminate",
                           role="circuit-board",pcb_machine=asdict(circuit),antenna_driver_board=True))
    # The coax jack on the back: its feed line runs up to the wood shop mast (pirate_radio_rack, yard_workshops).
    case.parts.append(_box(f"{identity}.coax_jack",(.17,y-.006,-.125),(.19,y+.014,-.12),"galvanized-steel",
                           role="connector-jack"))
    for text,x,height in (("ANTENNA DRIVER",-.10,.005),("RX",.06,.0035),("TX",.10,.0035)):
        case.parts.append(print_labels.decal(f"{identity}.legend_{text.split()[0].lower()}",text,
                                             (x,y,face+.001),(1,0,0),(0,0,1),height,ink="pad-white"))
    for index,(x,color) in enumerate(((.06,"green"),(.10,"orange")),1):
        case.parts.append(_box(f"{identity}.lamp_{index}",(x-.004,y-.014,face),(x+.004,y-.006,face+.003),
                               f"cable-band-{color}"))
    return case


def satellite_circuit(kind):
    """Pin contracts of the workshop's two separate physical terminals."""
    if kind=="av":
        receiver=pcb.Chip("receiver","nodus",(pcb.Pin("dump","in",SDL_DUMP),pcb.Pin("keyboard","out",HELD_KEYS),
            pcb.Pin("mouse","out",MOUSE_HAND),pcb.Pin("pad_1","out",GAMEPAD),pcb.Pin("pad_2","out",GAMEPAD)),
            source="nodus.studio.sdl.input")
        transmitter=pcb.Chip("transmitter","nodus",(pcb.Pin("video","in",WINDOW_VIDEO),
            pcb.Pin("sdl_video","out",WINDOW_VIDEO)),source="nodus.studio.sdl.transmitter")
        return pcb.Machine("av-dish",[pcb.Board("terminal",[receiver,transmitter])],[
            pcb.Connector("Satellite RX","receiver.dump",kind="radio"),
            pcb.Connector("Satellite TX","transmitter.sdl_video",kind="radio"),
            pcb.Connector("Window video","transmitter.video",kind="dvi")])
    if kind!="data":
        raise ValueError(f"Unknown satellite terminal {kind!r}")
    signals=(("map_order",15,"MapOrder"),("decision",3,"JourneyRequest"),
             ("result",7,"RemoteDecisionResult"),("progress",4,"VcrReceipt"),
             ("bake_camera",8,"RecordedCameraPose"),("geometry",1,"geometry tensor handle"),
             ("playback_presented",13,"PlaybackPresented"))
    pins=tuple(pcb.Pin(name+suffix,direction,pcb.Signal("i64",width,1,60.,meaning))
               for name,width,meaning in signals for suffix,direction in (("_in","in"),("_out","out")))
    router=pcb.Chip("relay","nodus",pins,source="data_dish")
    return pcb.Machine("data-dish",[pcb.Board("terminal",[router])],[
        pcb.Connector("Satellite data RX","relay.map_order_in",kind="radio"),
        pcb.Connector("Satellite data TX","relay.geometry_out",kind="radio"),
        pcb.Connector("Playback events","relay.playback_presented_in",kind="rj45")])


def linear_amp():
    """A 2U RF linear amplifier dressed for the radio rack: finned top, a big meter and gaffer-tape labels. It is
    furniture of the rig, with no board of its own; the Antenna Driver above it is the transmitter."""
    identity="linear-amp"
    case,(_,y),face=rack_chassis(identity,"Linear Amp","Finned RF amplifier, the radio rack's dressing.",
                                units=2,depth=.30,rated_w=0.,cooling="passive")
    top=y+.040
    for index in range(9):
        x=-.16+index*.04
        case.parts.append(_box(f"{identity}.fin_{index}",(x-.003,top,-.27),(x+.003,top+.03,-.02),"galvanized-steel",
                               role="heatsink-fin"))
    case.parts.append(_box(f"{identity}.meter",(-.06,y-.022,face),(.06,y+.026,face+.004),"clear-glass",
                           role="panel-meter"))
    case.parts.append(_box(f"{identity}.meter_face",(-.056,y-.018,face-.002),(.056,y+.022,face),"white-stucco"))
    for text,x,dy,height in (("PIRATE FM",-.15,.018,.008),("LINEAR",.09,.018,.005),("DO NOT TOUCH",.09,-.012,.0035)):
        case.parts.append(_box(f"{identity}.tape_{text.split()[0].lower()}",(x-.004,y+dy-.007,face),
                               (x+len(text)*height*.75+.004,y+dy+.007,face+.0008),"white-stucco",role="gaffer-tape"))
        case.parts.append(print_labels.decal(f"{identity}.legend_{text.split()[0].lower()}",text,
                                             (x,y+dy-.003,face+.0012),(1,0,0),(0,0,1),height,ink="pad-black",
                                             align="left"))
    return case


def pirate_radio_rack():
    """The wood shop's open radio rack: the Antenna Driver, the house's wireless programme transmitter, over a finned linear amp, rigged
    like a pirate station. Its coax runs out the wall to the mast beside the shop."""
    import crt_bench

    rows=[[("linear_amp",linear_amp())],[("antenna_driver",antenna_driver())]]
    return crt_bench.racked_bench("woodshop-radio-rack","Woodshop radio rack",
                                  "In-game A/V broadcast, rigged like a pirate radio station.",8,rows,[],
                                  rack_style="open",keep_order=True,aux_strips=("wall",),
                                  aux_loads={"antenna_driver":0,"linear_amp":0})


def joystick_reader(*, wired_head=False):
    """A 1U reader: its chip reads the gamepads itself; the selector picks which one it passes on."""
    import lab_instrument as lab

    identity="joystick-reader"
    case,(_,y),face=rack_chassis(identity,"Joystick Reader","Reads the gamepads; the selector picks one.",
                                units=1,depth=.12,rated_w=1.,cooling="passive")
    pads = (
        pcb.Pin("pad_1", "in", GAMEPAD), pcb.Pin("pad_2", "in", GAMEPAD),
        pcb.Pin("select", "state", pcb.Signal("i64", 1, 1, 120., "pad select")),
    ) if wired_head else ()
    reader = pcb.Chip("reader", "nodus", (*pads, pcb.Pin("control", "out", PLAYER_CONTROL)),
                      source="nodus.studio.joystick_reader")
    connectors = [pcb.Connector("Game I/O", "reader.control", kind="controller")]
    if wired_head:
        connectors.append(pcb.Connector("PAD", "reader.select", f"{identity}.knob_select", "panel-control"))
    circuit = pcb.Machine(identity, [pcb.Board("reader", [reader])], connectors)
    if wired_head:
        from house_compute import _fit_case_board

        _fit_case_board(case, circuit, f"{identity}.board", -.10, .091, joystick_reader_board=True)
    else:
        case.parts.append(_box(f"{identity}.board", (-.14,y-.016,-.07), (.14,y-.013,.030), "fr4-laminate",
                               role="circuit-board", pcb_machine=asdict(circuit), joystick_reader_board=True))
    attrs={"control_pointer":f"{identity}.pointer_select","setting":"select","law_column":"select",
           "control_label":"PAD","control_role":"switch","control_positions":["Off","Pad 1","Pad 2"],
           "joystick_control":"pad_select"}
    parts,lines=lab.knob(identity,"select",.12,y,face+.0006,attrs)
    case.parts.extend(parts)
    case.lines.extend(lines)
    for text,x,height in (("JOYSTICK READER",-.10,.005),("OFF",.096,.0035),("1",.12,.0035),("2",.144,.0035)):
        case.parts.append(print_labels.decal(f"{identity}.legend_{text.split()[0].lower()}",text,
                                             (x,y+(.012 if len(text)<4 else 0),face+.001),
                                             (1,0,0),(0,0,1),height,ink="pad-white"))
    return case
