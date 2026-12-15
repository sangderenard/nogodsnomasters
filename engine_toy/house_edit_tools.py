"""Hand tools and portable workshop fixtures."""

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


def garden_junction_case():
    """An outdoor service enclosure with feet and a rear mounting plate."""
    name="garden-junction-case"
    label="Garden junction case"
    machine=_machine(name,label,"Gasketed enclosure for garden wiring and boards.")
    shell=_box(f"{name}.shell",(-.115,.028,-.084),(.115,.194,.079),"galvanized-steel",
               portable_label=label)
    _port(shell,"feet","machine-support",(0,0,0),(0,-1,0),.085,mating=False,role="portable-rest")
    _port(shell,"bracket","machine-support",(0,.108,-.094),(0,0,-1),.073,mating=False,role="portable-wall")
    machine.parts.extend((
        shell,
        _box(f"{name}.plate",(-.083,.052,-.094),(.083,.166,-.083),"stainless-sheet",role="wall-mount"),
        _box(f"{name}.seal",(-.106,.037,.077),(.106,.186,.084),"black-nylon",role="weather-seal"),
        _box(f"{name}.lid",(-.109,.036,.084),(.109,.191,.094),"white-enamel",role="service-lid"),
        _box(f"{name}.latch",(.068,.086,.092),(.102,.133,.101),"blackened_steel",role="service-latch"),
    ))
    for x in (-.077,.077):
        for z in (-.055,.055):
            machine.parts.append(_box(f"{name}.foot_{x}_{z}",(x-.018,0,z-.017),
                                      (x+.018,.028,z+.017),"black-nylon",role="equipment-foot"))
    return machine
