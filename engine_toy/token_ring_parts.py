"""The IBM 8228 Multistation Access Unit: the Token Ring hub at the top of every rack.

A rack is a table, and its stack runs down through its machines (crt_bench.stack_chain). The 8228 is where that stack
meets the world: RING IN, the rack table's Input (its FIFO IN), and RING OUT, its Output (its FIFO OUT), for linking
racks ring to ring as 8228s were. Between them, its eight lobe ports carry the ring: lobe 1 down to the top machine's
stack card, and the bottom machine's stack card back up to lobe 2. Every IBM Data Connector closes the ring behind
itself when nothing is plugged in (its shorting bars), so an empty lobe passes the ring on, as an 8228's did.

The 8228 is passive: no cord, no power. 2U on the rails: a beige box 17.5 in wide, 2.5 in tall, 6.5 in deep, its ten
IBM Data Connectors across its front, RI at the left, the lobes 1 to 8, RO at the right.
"""
from __future__ import annotations

import numpy as np

import connector_bin as cbin
import lab_instrument as lab
import rack_parts as rack
from light_table_parts import _machine
from machines import MachinePart

MAU_UNITS = 2
MAU_BODY = (0.4445, 0.0635, 0.1651)     # 17.5 x 2.5 x 6.5 in
MAU_PORT_PITCH = 0.0420
MAU_PORTS = ("RI", "1", "2", "3", "4", "5", "6", "7", "8", "RO")


def ibm_8228(identity, u, *, detail="full"):
    """The 8228 hung in units u and u+1: (machine, {port name: (connector head identity, face centre)}).
    `detail` "full" or "simple", as connectors.ConnectorSpec.parts."""
    import connectors
    m = _machine(identity, "IBM 8228 Multistation Access Unit",
                 "A passive Token Ring hub: RING IN, eight lobes and RING OUT, IBM Data Connectors across its front.")
    y0 = rack.bottom_of_units() + u * lab.RACK_U
    yc = y0 + 0.5 * MAU_UNITS * lab.RACK_U
    t = 0.0015
    z = 0.5 * t + 2 * rack.HOLE_HALF * 0.1
    plate = MachinePart(f"{identity}.plate", "structural-member", (0.0, yc, z),
                        (0.5 * lab.RACK_PANEL_WIDTH, 0.5 * (MAU_UNITS * lab.RACK_U - 0.0008), 0.5 * t), mass_kg=0.4,
                        material="beige-wrinkle-paint", part_role="panel")
    W, H, D = MAU_BODY
    body = MachinePart(f"{identity}.case", "structural-member", (0.0, yc, z - 0.5 * t - 0.5 * D),
                       (0.5 * W, 0.5 * H, 0.5 * D), mass_kg=2.2, material="beige-wrinkle-paint", part_role="mau-case")
    m.parts = [plate, body]
    spec = connectors.find("IBM-DC", "hermaphroditic", "panel")
    ports = {}
    for k, name in enumerate(MAU_PORTS):
        x = (k - 0.5 * (len(MAU_PORTS) - 1)) * MAU_PORT_PITCH
        at = (x, yc, z + 0.5 * t)
        head = f"{identity}.port_{name.lower()}"
        if detail == "full":
            parts = cbin.ibm_data_connector(head, at, (0.0, 0.0, 1.0), (0.0, 1.0, 0.0), mount="panel", colour="black",
                                            flange=False)
        else:
            parts = connectors.simplify(cbin.ibm_data_connector(head, at, (0.0, 0.0, 1.0), (0.0, 1.0, 0.0),
                                                                mount="panel", flange=False))
        parts[0].attributes.update(mau_port=name, label=name, mau=identity,
                                   ring={"RI": "ring-in", "RO": "ring-out"}.get(name, "lobe"))
        m.parts += parts
        ports[name] = (head, np.asarray(at, float) + np.array([0.0, 0.0, 0.0080]))
    del spec
    rack._service_panel(m, plate, u, (0.0, yc), plate.half_extent_m[:2], z + 0.5 * t)
    plate.attributes["rack"]["units"] = MAU_UNITS
    return m, ports
