"""The game rack's removable media bays and controller interface."""

import pcb
import print_labels
from dataclasses import asdict

from room_parts import _box
from synth_rack_parts import rack_chassis


def game_io():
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
    save=pcb.Chip("memory","nodus",tuple(pcb.Pin(channel,"in",state) for channel in
                  ("edition","resident","inventory","soil","water","power","shop"))+
                  tuple(pcb.Pin(f"card_{i}","out",state) for i in range(1,5)),
                  source="Studio memory card storage")
    circuit=pcb.Machine(identity,[pcb.Board("controllers",[controller,dispatch],
                                          [pcb.Trace("controllers.event",("actions.event",))]),
                                 pcb.Board("memory",[save],[])],
                        [pcb.Connector(name,f"controllers.{name}",kind="controller")
                         for name in ("keyboard","mouse","pad_1","pad_2")]+
                        [pcb.Connector(f"Card {i}",f"memory.card_{i}",kind="memory-card") for i in range(1,5)])
    case.parts.append(_box(f"{identity}.board",(-.16,y-.021,-.10),(.16,y-.017,.050),"fr4-laminate",
                           role="circuit-board",pcb_machine=asdict(circuit)))
    case.parts.append(_box(f"{identity}.status",(-.195,y+.018,face),(.18,y+.032,face+.004),
                           "black-nylon",game_io=True))
    case.parts.append(print_labels.decal(f"{identity}.legend","MEMORY     CONTROLLERS",(-.165,y+.025,face+.005),
                                         (1,0,0),(0,0,1),.005,ink="pad-white"))
    for slot in range(4):
        x=-.182+slot*.062
        case.parts.append(_box(f"{identity}.bay_{slot}",(x-.027,y-.021,face),(x+.027,y+.006,face+.005),"black-nylon"))
        case.parts.append(_box(f"{identity}.memory_card_{slot}",(x-.022,y-.016,face+.005),(x+.022,y+.001,face+.026),
                               "blackened_steel",memory_bay=slot+1))
    for index,x in enumerate((.085,.161),1):
        case.parts.append(_box(f"{identity}.control_{index}",(x-.029,y-.023,face),(x+.029,y+.005,face+.008),
                               "black-nylon",controller_port=index))
        case.parts.append(_box(f"{identity}.receiver_{index}",(x-.023,y-.020,face+.008),(x+.023,y+.002,face+.029),
                               "black-nylon",wireless="bluetooth"))
    return case
