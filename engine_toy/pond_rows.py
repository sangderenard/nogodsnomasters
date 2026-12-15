"""The three independent program sockets and factory laws of the pond controller."""

from pathlib import Path

import pcb
from hot_light_rows import write_machine_table, write_row_request

STAGES = {
    "valve": (("gate","angle"),("aperture",),'''
def pond_valve_row(gate, angle):
    motion = (angle * 100.0).clamp(min=0.0, max=1.0)
    return gate.clamp(min=0.0, max=1.0) * motion
'''),
    "pipe": (("pressure","aperture","length"),("flow",),'''
def pond_pipe_row(pressure, aperture, length):
    pressure = pressure.clamp(min=0.0)
    pipe = pressure * 0.00160849543864 / length.clamp(min=1.0)
    jet = (pressure * 0.002).sqrt() * aperture.clamp(min=0.0, max=1.0) * 0.017530913
    return pipe - (pipe - jet).clamp(min=0.0)
'''),
    "water": (("volume","flow","dt","capacity"),("volume_next",),'''
def pond_water_row(volume, flow, dt, capacity):
    requested = volume + flow * dt
    return requested - (requested - capacity).clamp(min=0.0)
'''),
}


def origin(stage):
    return f"pond_rows.row_request({stage!r}, batch={{batch}})"


def board(stage):
    inputs,outputs,_=STAGES[stage]
    signal=pcb.Signal("f64",1,1,8.,"pond controller")
    name=f"pond-{stage}"
    chip=pcb.Chip(name,"nodus",tuple(pcb.Pin(pin,"in",signal) for pin in inputs)+
                 tuple(pcb.Pin(pin,"out",signal) for pin in outputs),source=origin(stage).format(batch=1))
    return pcb.Machine(name,[pcb.Board("socket",[chip])],
                       [pcb.Connector(pin,f"{name}.{pin}",kind="fifo") for pin in (*inputs,*outputs)])


def row_request(stage,directory,*,batch=1,turing_root=None):
    inputs,outputs,source=STAGES[stage]
    return write_row_request(f"pond_{stage}_row",source,inputs,outputs,batch,directory,turing_root=turing_root)


def socket_table(stage,design,directory):
    inputs,outputs,_=STAGES[stage]
    return write_machine_table(design,design.chips()[f"pond-{stage}"],f"Pond{stage.title()}",directory,
                               None,fields=inputs,inputs=inputs,outputs=outputs,retained={},values={},vectors={})


def factory_kernels(directory):
    """Turing builds the city pipe, pond volume and Engine Sim valve laws."""
    import sympy as sp
    from crt_law_kit import s
    from engine_cycle_sim import BUTTERFLY_MAX_ANGLE_DEG, butterfly_open_fraction
    from fluid_circuit_laws import hagen_poiseuille_mass_flow_kg_s
    from light_thermal import _compile

    gate,angle,pressure,aperture,length,volume,flow,dt,capacity=map(s,
        ("gate","angle","pressure","aperture","length","volume","flow","dt","capacity"))
    open_angle=sp.pi*BUTTERFLY_MAX_ANGLE_DEG/180
    waterhead=sp.Max(0,pressure)
    # Mass rate in kg/s equals volumetric rate in L/s at 1000 kg/m³.
    pipe=hagen_poiseuille_mass_flow_kg_s(waterhead,0,.008,length,.001,1000.)
    jet=1000*.62*sp.pi*.003**2*aperture*sp.sqrt(2*waterhead/1000)
    low,high,closed_loop=map(s,("low","high","closed_loop"))
    below=sp.Min(1,sp.Max(0,(low-volume)*1000))
    below_high=sp.Min(1,sp.Max(0,(high-volume)*1000))
    equations={
        "float":sp.Eq(s("fill_contact"),sp.Max(below,closed_loop*below_high)),
        "valve":sp.Eq(aperture,butterfly_open_fraction(open_angle*gate,angle,sp.cos)),
        "pipe":sp.Eq(flow,sp.Min(pipe,jet)),
        "water":sp.Eq(s("volume_next"),sp.Min(capacity,volume+flow*dt)),
    }
    result={}
    for stage,equation in equations.items():
        row=_compile((equation,),f"pond_{stage}_default",Path(directory))
        result[stage]={"library":row.library_path.name,"entry":row.name,"inputs":row.input_names}
    return result
