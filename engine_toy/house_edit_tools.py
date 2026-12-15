"""The hand tools kept on the property and a movable shop stool."""

from light_table_parts import _machine, _port
from room_parts import _box


def edit_tool(mode):
    label, finish = {"room":("Room editor","cable-band-red"),
                     "placement":("Placement tool","cable-band-blue")}[mode]
    machine = _machine(f"{mode}-tool",label,"Handheld Studio property controller.")
    grip = _box(f"{mode}-tool.grip",(-.022,0,-.022),(.022,.17,.022),"black-nylon",
                portable_label=label,interaction_tool=mode)
    _port(grip,"rest","machine-support",(0,0,0),(0,-1,0),.02,mating=False,role="portable-rest")
    machine.parts.extend((grip,
        _box(f"{mode}-tool.head",(-.064,.148,-.034),(.064,.215,.034),finish),
        _box(f"{mode}-tool.face",(-.044,.169,-.037),(.044,.199,-.034),"white-enamel"),
        _box(f"{mode}-tool.radio",(-.025,.158,-.023),(.025,.19,-.019),"fr4-laminate",
             role="circuit-board",wireless="bluetooth"),
    ))
    return machine


def movable_stool():
    machine = _machine("shop-stool","Shop stool","Freestanding workshop stool.")
    seat = _box("shop-stool.seat",(-.19,.42,-.19),(.19,.47,.19),"studio-oak",portable_label="Shop stool")
    _port(seat,"rest","machine-support",(0,0,0),(0,-1,0),.12,mating=False,role="portable-rest")
    machine.parts.append(seat)
    for x in (-.145,.145):
        for z in (-.145,.145):
            machine.parts.append(_box(f"shop-stool.leg_{x}_{z}",(x-.022,0,z-.022),(x+.022,.43,z+.022),"blackened_steel"))
    return machine
