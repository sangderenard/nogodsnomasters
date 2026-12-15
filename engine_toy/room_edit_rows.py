"""Source card and socket contract for the rack's property editing machine."""

import pcb
from hot_light_rows import write_machine_table, write_row_request


NAME = "room_edit"
ORIGIN = "room_edit_rows.row_request(batch={batch})"
INPUTS = ("previous","direction","speed","elapsed","inward","forward",
          "soil_start","cavity","saved_heave","area","margin")
SOIL_INPUTS = ("soil_mass","soil_overhead","soil_dig","soil_packing","soil_cell_m3","soil_void_m3")
SOIL_OUTPUTS = ("soil_remaining","soil_overhead_remaining","soil_packed_height",
                "soil_mound_m3","soil_void_remaining","soil_response")
OUTPUTS = ("distance","frontier","heave","allowed")+SOIL_OUTPUTS
INPUTS += SOIL_INPUTS
SOURCE = '''
def room_edit_row(previous, direction, speed, elapsed, inward, forward,
                  soil_start, cavity, saved_heave, area, margin,
                  soil_mass, soil_overhead, soil_dig, soil_packing, soil_cell_m3, soil_void_m3):
    request = previous + direction * speed * elapsed
    d = request - ((request - forward).clamp(min=0.0))
    distance = d + ((-inward - d).clamp(min=0.0))
    frontier = soil_start + (distance - soil_start).clamp(min=0.0)
    heave = saved_heave + (area * (frontier - soil_start) - cavity).clamp(min=0.0)
    allowed = ((margin + 0.000000001) * 1000000000.0).clamp(min=0.0, max=1.0)
    loose = soil_mass * soil_dig
    open_cell = (1.0 - soil_mass * 1000000.0).clamp(min=0.0, max=1.0)
    falling = soil_overhead * open_cell * (1.0 - soil_dig)
    packed_height = falling * (1.0 - soil_packing)
    spoil = loose * soil_cell_m3 * (1.0 + soil_packing)
    mound = (spoil - soil_void_m3).clamp(min=0.0)
    void_remaining = (soil_void_m3 - spoil).clamp(min=0.0)
    return (distance, frontier, heave, allowed, soil_mass - loose + falling,
            soil_overhead - falling, packed_height, mound, void_remaining, soil_dig * 0.0 + 1.0)
'''


def machine():
    signal=pcb.Signal("f64",1,1,120.,"property edit work order")
    program=pcb.Chip(NAME,"nodus",
                     tuple(pcb.Pin(name,"in",signal) for name in INPUTS)+
                     tuple(pcb.Pin(name,"out",signal) for name in OUTPUTS),
                     source=ORIGIN.format(batch=1),batch=1)
    receive=pcb.Chip("bluetooth_rx","nodus",tuple(
        pin for name in INPUTS for pin in (pcb.Pin("air_"+name,"in",signal),pcb.Pin(name,"out",signal))),
        source="Nodus paired hand-tool request FIFO")
    transmit=pcb.Chip("bluetooth_tx","nodus",tuple(
        pin for name in OUTPUTS for pin in (pcb.Pin(name,"in",signal),pcb.Pin("air_"+name,"out",signal))),
        source="Nodus paired hand-tool response FIFO")
    requests=[pcb.Trace(f"bluetooth_rx.{name}",(f"{NAME}.{name}",)) for name in INPUTS]
    replies=[pcb.Trace(f"{NAME}.{name}",(f"bluetooth_tx.{name}",)) for name in OUTPUTS]
    link=pcb.Ribbon("tool-bus","tool-link","edit-card",34,
                    carries={trace.writer:i for i,trace in enumerate((*requests,*replies),1)})
    return pcb.Machine("edit-clearance",[
        pcb.Board("edit-card",[program],replies),
        pcb.Board("tool-link",[receive,transmit],requests)],
        [pcb.Connector(name,f"bluetooth_rx.air_{name}",kind="bluetooth") for name in INPUTS]+
        [pcb.Connector(name,f"bluetooth_tx.air_{name}",kind="bluetooth") for name in OUTPUTS],
        ribbons=[link])



def row_request(directory, *, batch=1, turing_root=None):
    return write_row_request("room_edit_row",SOURCE,INPUTS,OUTPUTS,batch,directory,turing_root=turing_root)


def socket_table(design, directory):
    return write_machine_table(design,design.chips()[NAME],"EditClearance",directory,None,
                               fields=INPUTS,inputs=INPUTS,outputs=OUTPUTS,
                               retained={},values={},vectors={})
