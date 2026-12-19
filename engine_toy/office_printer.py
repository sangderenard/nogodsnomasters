"""Office laser printer and its paper order board."""
from dataclasses import asdict

import numpy as np

import connector_bin as cbin
import fab_chips
import pcb
from light_table_parts import _machine
from print_labels import decal
from room_parts import _box


def paper_printer():
    name = "office-laser"
    machine = _machine(name, "Office laser printer", "Wi-Fi printer with a flatbed scanner and two paper drawers.")
    for part, low, high, surface in (
        ("base", (-.31,.03,-.29), (.31,.42,.24), "white-enamel"),
        ("engine", (-.32,.42,-.30), (.32,.75,.13), "white-enamel"),
        ("engine_left", (-.32,.42,.13), (-.268,.75,.24), "white-enamel"),
        ("engine_right", (.268,.42,.13), (.32,.75,.24), "white-enamel"),
        ("engine_top", (-.268,.658,.13), (.268,.75,.24), "white-enamel"),
        ("scanner", (-.33,.75,-.30), (.33,.85,.25), "reference-gray"),
        ("scan_lid", (-.33,.85,-.30), (.33,.91,.25), "white-enamel"),
        ("scan_glass", (-.20,.843,-.235), (.20,.852,.12), "clear-glass"),
        ("drawer_1", (-.286,.065,.241), (.286,.218,.267), "reference-gray"),
        ("drawer_2", (-.286,.235,.241), (.286,.391,.267), "reference-gray"),
        ("status_bezel", (.112,.775,.244), (.30,.84,.277), "black-nylon"),
        ("status_screen", (.129,.791,.275), (.240,.824,.280), "display-screen"),
    ):
        machine.parts.append(_box(f"{name}.{part}",low,high,surface))
    machine.parts.extend((
        _box(f"{name}.door_glass",(-.267,.431,.238),(.267,.606,.251),"white-enamel",
             role="door-leaf",cabinet_door={"initial_deg":0.,"open_deg":100.,"width_m":.534,"height_m":.175},
             paper_service_door=True),
        _box(f"{name}.door_pull",(.136,.524,.250),(.226,.552,.267),"black-nylon",role="door-pull"),
        _box(f"{name}.hinge_0",(-.272,.448,.242),(-.262,.475,.252),"nickel-plate",role="hinge"),
        _box(f"{name}.hinge_1",(-.272,.565,.242),(-.262,.592,.252),"nickel-plate",role="hinge"),
        _box(f"{name}.paper_path",(-.245,.446,.132),(.245,.58,.153),"reference-gray"),
        cbin._lathe(f"{name}.feed_roller",(-.222,.516,.173),(1,0,0),[(0,0),(0,.018),(.444,.018),(.444,0)],
                    "black-nylon",role="feed-roller"),
        _box(f"{name}.separator_pad",(-.064,.482,.157),(.064,.495,.188),"black-nylon",role="separator-pad"),
    ))
    machine.parts.append(decal(f"{name}.jam_legend","PAPER PATH",(-.042,.549,.154),(1,0,0),(0,0,1),
                               .009,ink="pad-black"))
    machine.parts.append(_box(f"{name}.output_tray",(-.255,.608,.244),(.255,.628,.346),
                              "black-nylon",output_pickup="Office printer output",paper_output=True))
    machine.parts.append(decal(f"{name}.legend","OFFICE LASER",(-.275,.792,.252),(1,0,0),(0,0,1),
                               .008,ink="pad-black"))
    antenna = cbin._lathe(f"{name}.radio",(.274,.694,-.282),(0,1,0),
                          [(0,.004),(.075,.003),(.086,.001)],"black-nylon",
                          office_printer_radio=True,network_interface={"port":"radio","serves":False})
    machine.parts.append(antenna)
    supply = cbin._box(f"{name}.power",(0.,.18,-.291),(.019,.013,.009),np.eye(3),
                       "black-nylon",role="mains-inlet")
    machine.parts.append(supply)
    network = fab_chips.wifi_network_board(paper=True)
    order = network.chips[-1].pin("received").signal
    laser = pcb.Chip("laser","python",(
        pcb.Pin("request","in",order), pcb.Pin("printed","out",order),
    ),source="office_printer:print_packet")
    processing = pcb.Board("laser-engine",[laser],[pcb.Trace("radio.received",("laser.request",))])
    design = pcb.Machine(name,[network,processing],[
        pcb.Connector("radio","phy.radio_rx",antenna.identity,"wifi"),
    ],ribbons=[pcb.Ribbon("radio_link","network","laser-engine",8,carries={"radio.received":2},
                          ground=(1,8),part=f"{name}.radio_link")])
    machine.parts.extend((
        _box(f"{name}.board",(-.238,.482,-.254),(.167,.486,.023),"fr4-laminate",
             role="circuit-board",pcb_machine=asdict(design)),
        _box(f"{name}.radio_link",(.130,.486,-.219),(.155,.517,-.167),
             "ribbon-grey",role="internal-ribbon"),
    ))
    return machine


def print_single_sheet(order, paper):
    """Exit-board pins carry the printed sheet identity and the remaining paper."""
    if order <= 0 or paper <= 0:
        return 0,paper
    return order,paper-1


PAD_LIFE = 300
PRINTED, JAMMED, OPEN, EMPTY, CLEARED, READY = range(1, 7)


def print_packet(request):
    """The laser board replies with the job ID, updated counters, and result."""
    packet = pcb.unpack(request,"i64")
    if len(packet) == 2:  # Installed packages using the original radio contract.
        return pcb.pack(print_single_sheet(*packet),"i64")
    order, paper, feeds, jammed, cover_open, _ = packet
    if order == 0:
        result = READY
    elif order == -1:
        if not cover_open:
            result = JAMMED if jammed else READY
        else:
            result = CLEARED if jammed else READY
            jammed = 0
    elif jammed:
        result = JAMMED
    elif cover_open:
        result = OPEN
    elif paper == 0:
        result = EMPTY
    else:
        paper -= 1
        feeds += 1
        wear = min(1., feeds / PAD_LIFE)
        # The feed counter gives a repeatable roll without a global random state.
        roll = ((feeds * 0x9E3779B9) & 0xFFFF_FFFF) / 2**32
        jammed = int(roll < .005 + .30 * wear**4)
        result = JAMMED if jammed else PRINTED
    return pcb.pack((order, paper, feeds, jammed, cover_open, result),"i64")

# ---- manufactured products declared beside their definition (manufacture.py: make / model / version / lot / batch)
import manufacture  # noqa: E402

manufacture.declare("machine/office-laser", make=manufacture.SUPPLIER, model="office-laser", version="1",
                    lot="vendor-stock-1", batch="vendor-run-1", classes=("office-laser",), source="purchased")
