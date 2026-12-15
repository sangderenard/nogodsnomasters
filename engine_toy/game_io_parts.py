"""The game rack's removable media bays and controller interface."""

import pcb
import print_labels
from dataclasses import asdict

from room_parts import _box
from synth_rack_parts import rack_chassis


AI_CONTROL=pcb.Signal("i64",5,1,120.,"Walk / Collide control frame")
AI_ROUTED_CONTROL=pcb.Signal("i64",6,1,120.,"Walk / Collide actor and control frame")


def game_io():
    from blueprint_machine import fiber_port

    identity="game-io"
    case,(_,y),face=rack_chassis(identity,"Game I/O","Removable memory and player input.",units=2,
                                depth=.19,rated_w=5.,cooling="passive")
    event=pcb.Signal("i64",1,1,120.,"controller event")
    state=pcb.Signal("i64",1,1,1.,"game state record")
    controller=pcb.Chip("controllers","nodus",(
        pcb.Pin("keyboard","in",event),pcb.Pin("mouse","in",event),
        pcb.Pin("pad_1","in",event),pcb.Pin("pad_2","in",event),pcb.Pin("event","out",event),
    ),source="Studio controller FIFO")
    dispatch=pcb.Chip("actions","nodus",(pcb.Pin("event","in",event),pcb.Pin("action","out",event)),
                      source="Studio event FIFO to Walk / Collide and context actions")
    receiver=pcb.Chip("ai_receiver","nodus",(
        pcb.Pin("ai_in","in",AI_CONTROL),
        pcb.Pin("ai_out","out",AI_ROUTED_CONTROL),
    ),source="nodus.studio.game.ai_receiver")
    save=pcb.Chip("memory","nodus",tuple(pcb.Pin(channel,"in",state) for channel in
                  ("edition","resident","inventory","soil","water","power","shop"))+
                  tuple(pcb.Pin(f"card_{i}","out",state) for i in range(1,5)),
                  source="Studio memory card storage")
    circuit=pcb.Machine(identity,[pcb.Board("controllers",[controller,dispatch],
                                          [pcb.Trace("controllers.event",("actions.event",))]),
                                 pcb.Board("memory",[save],[]),
                                 pcb.Board("ai-receiver",[receiver])],
                        [pcb.Connector(name,f"controllers.{name}",kind="controller")
                         for name in ("keyboard","mouse","pad_1","pad_2")]+
                        [pcb.Connector(f"Card {i}",f"memory.card_{i}",kind="memory-card") for i in range(1,5)]+
                        [pcb.Connector(pin,f"ai_receiver.{pin}",f"{identity}.{pin}","lc-duplex")
                         for pin in ("ai_in","ai_out")])
    case.parts.append(_box(f"{identity}.board",(-.16,y-.021,-.10),(.16,y-.017,.050),"fr4-laminate",
                           role="circuit-board",pcb_machine=asdict(circuit),game_io_ai_board=True))
    rear=next(part for part in case.parts if part.attributes.get("hull")=="back-panel")
    back=rear.position[2]-rear.half_extent_m[2]
    for pin,x in (("ai_in",-.083),("ai_out",-.039)):
        fiber_port(case,pin,(x,y,back),(0,0,-1),f"game_io_{pin}")
    case.parts.append(_box(f"{identity}.status",(-.195,y+.018,face),(.18,y+.032,face+.004),
                           "black-nylon",game_io=True))
    case.parts.append(print_labels.decal(f"{identity}.legend","MEMORY     CONTROLLERS",(-.165,y+.025,face+.005),
                                         (1,0,0),(0,0,1),.005,ink="pad-white"))
    for slot in range(4):
        x=-.182+slot*.062
        case.parts.append(_box(f"{identity}.bay_{slot}",(x-.027,y-.021,face),(x+.027,y+.006,face+.005),"black-nylon"))
        case.parts.append(_box(f"{identity}.memory_card_{slot}",(x-.022,y-.016,face+.005),(x+.022,y+.001,face+.026),
                               "blackened_steel",memory_bay=slot+1))
    for index,(x,actor,color) in enumerate(((.085,"resident","orange"),(.161,"player","blue")),1):
        case.parts.append(_box(f"{identity}.control_{index}",(x-.029,y-.023,face),(x+.029,y+.005,face+.008),
                               "black-nylon",controller_port=index,ai_receiver_seat=actor))
        case.parts.append(_box(f"{identity}.receiver_{index}",(x-.023,y-.020,face+.008),(x+.023,y+.002,face+.029),
                               f"cable-band-{color}",wireless="bluetooth",ai_receiver=actor,ai_receiver_inserted=True))
        case.parts.append(print_labels.decal(f"{identity}.control_label_{index}",actor.upper(),
                                             (x,y-.030,face+.001),(1,0,0),(0,0,1),.004,ink="pad-white"))
    return case
