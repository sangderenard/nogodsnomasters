"""A car battery and a bank of them, as machines.

`car_battery` is a group 31 flooded lead-acid battery: its polypropylene
case and lid, the vent caps, the rope handles at its ends, the SAE tapered
posts (+ and -), the lid's print. It carries its cell law's battery
(battery_cells.BATTERIES): a machine that IS a battery names the cells it
is made of, so a solver runs the law on that machine's state (the cells
batch as rows of one state tensor, battery_cells.CellBank).

`battery_bank` stands `count` of them side by side on a steel tray, each
turned so its + post faces the next one's - post: a series string is one
short jumper per pair (the harness is cable_factory's, not the bank's).
"""
from __future__ import annotations

import numpy as np

import battery_cells
import connector_bin as cbin
import print_labels
from assembly_ports import PartPort
from light_table_parts import _contact, _machine
from machines import MachinePart

#: group 31: length (along z), width (along x), case height to the lid's
#: top (y), m; the lid's lip, the posts' inset from the lid's +z end and
#: their offset either side of the centre line
LENGTH, WIDTH, HEIGHT = 0.330, 0.173, 0.222
LID = 0.018
POST_INSET, POST_OFFSET = 0.034, 0.052
#: the bank: the pitch between batteries, the tray's lip and plate
PITCH = 0.193
TRAY_LIP, TRAY_PLATE = 0.030, 0.003


def post_points(x0=0.0, z0=0.0, y0=0.0):
    """Where a battery standing at (x0, y0, z0) has its posts' bases: {"+": point, "-": point}."""
    z = z0 + 0.5 * LENGTH - POST_INSET
    return {"+": np.array((x0 - POST_OFFSET, y0 + HEIGHT, z)), "-": np.array((x0 + POST_OFFSET, y0 + HEIGHT, z))}


def car_battery(identity="car-battery", *, kind="car-group-31", label="Group 31 battery"):
    """One battery standing on y = 0, its centre on x = z = 0, its posts near its +z end."""
    battery = battery_cells.BATTERIES[kind]
    m = _machine(identity, label,
                 f"A {battery.nominal_v:.0f} V {battery.capacity_ah:.0f} Ah {battery.spec.chemistry} battery: "
                 f"{battery.series} cells in a polypropylene case, SAE top posts.")
    case_h = HEIGHT - LID
    case = MachinePart(f"{identity}.case", "structural-member", (0.0, 0.5 * case_h, 0.0),
                       (0.5 * WIDTH, 0.5 * case_h, 0.5 * LENGTH), mass_kg=battery.spec.mass_kg * battery.series,
                       material="polypropylene-black", part_role="battery-case",
                       attributes={"battery": {"kind": kind, "series": battery.series,
                                               "parallel": battery.parallel, "cell": battery.cell,
                                               "nominal_v": battery.nominal_v,
                                               "capacity_ah": battery.capacity_ah},
                                   "hull": "battery-case"})
    lid = MachinePart(f"{identity}.lid", "structural-member", (0.0, case_h + 0.5 * LID, 0.0),
                      (0.5 * WIDTH + 0.002, 0.5 * LID, 0.5 * LENGTH + 0.002), mass_kg=0.6,
                      material="polypropylene-black", part_role="battery-lid")
    m.parts = [case, lid]
    # the vent caps: a row of six down the lid's middle, one per cell
    for k in range(battery.series):
        z = -0.5 * LENGTH + 0.040 + k * (LENGTH - 0.110) / max(battery.series - 1, 1)
        m.parts.append(cbin._lathe(f"{identity}.vent_{k}", (0.0, HEIGHT, z), (0.0, 1.0, 0.0),
                                   [(0.0, 0.0), (0.0, 0.0105), (0.004, 0.0105), (0.005, 0.0090), (0.005, 0.0)],
                                   "polypropylene-black", role="battery-vent", segments=16))
    # the rope handles: a loop at each end, its ends in moulded lugs
    for k, side in enumerate((-1.0, 1.0)):
        z = side * (0.5 * LENGTH + 0.004)
        lugs = [np.array((sx, HEIGHT - 0.030, z)) for sx in (-0.045, 0.045)]
        loop = [lugs[0], lugs[0] + (0.0, 0.016, side * 0.010), (0.0, HEIGHT - 0.006, z + side * 0.016),
                lugs[1] + (0.0, 0.016, side * 0.010), lugs[1]]
        m.parts.append(cbin._tube(f"{identity}.handle_{k}", [np.asarray(p, float) for p in loop], 0.0035,
                                  "black-nylon", role="battery-handle", sides=8))
    # the posts, their ports: where a clamp's band seats
    points = post_points()
    for polarity, name in (("+", "plus"), ("-", "minus")):
        posts = cbin.battery_post(f"{identity}.{name}", points[polarity], polarity)
        post = posts[0]
        post.ports.append(PartPort(f"{post.identity}.terminal", post.identity, "dc-terminal",
                                   points[polarity] + (0.0, cbin.SAE_POST[polarity][2], 0.0),
                                   np.array((0.0, 1.0, 0.0)), cbin.SAE_POST[polarity][0], False,
                                   fluid="dc", role=f"battery-{name}"))
        m.parts += posts
        m.parts.append(print_labels.decal(f"{identity}.{name}_mark", "+" if polarity == "+" else "-",
                                          points[polarity] + (0.0, 0.0001, -0.024), (1.0, 0.0, 0.0),
                                          (0.0, 1.0, 0.0), 0.010, ink="pad-white"))
    m.parts.append(print_labels.decal(f"{identity}.rating", f"GROUP 31  {battery.nominal_v:.0f}V "
                                      f"{battery.capacity_ah:.0f}AH", (0.0, HEIGHT + 0.0001, -0.085),
                                      (0.0, 0.0, -1.0), (0.0, 1.0, 0.0), 0.008, ink="pad-white"))
    for part in m.parts[1:]:
        m.lines.append(_contact(f"{identity}.case_holds_{part.identity.rsplit('.', 1)[1]}", case.identity,
                                part.identity))
    return m


def bank_positions(count):
    """Each battery's centre on the tray, x across, the tray centred on x = 0."""
    return [np.array(((k - 0.5 * (count - 1)) * PITCH, TRAY_PLATE, 0.0)) for k in range(count)]


def battery_bank(count=4, *, kind="car-group-31", identity="battery-bank"):
    """`count` batteries side by side on a steel tray, every one with its + post to the left (-x): battery k's
    - post faces battery k+1's + post across the gap. Returns (the tray machine, [(name, battery, offset)]):
    the batteries are placed whole beside it, each its own machine."""
    tray = _machine(identity, f"Battery tray ({count})", f"A steel tray under {count} batteries.")
    span = (count - 1) * PITCH + WIDTH + 0.024
    black = dict(material="black_matte_paint", part_role="battery-tray")
    plate = MachinePart(f"{identity}.plate", "structural-member", (0.0, 0.5 * TRAY_PLATE, 0.0),
                        (0.5 * span, 0.5 * TRAY_PLATE, 0.5 * LENGTH + 0.012), mass_kg=6.0, **black)
    tray.parts = [plate]
    for name, centre, half in (("lip_front", (0.0, 0.5 * TRAY_LIP, 0.5 * LENGTH + 0.012),
                                (0.5 * span, 0.5 * TRAY_LIP, 0.0015)),
                               ("lip_back", (0.0, 0.5 * TRAY_LIP, -0.5 * LENGTH - 0.012),
                                (0.5 * span, 0.5 * TRAY_LIP, 0.0015)),
                               ("lip_left", (-0.5 * span, 0.5 * TRAY_LIP, 0.0),
                                (0.0015, 0.5 * TRAY_LIP, 0.5 * LENGTH + 0.012)),
                               ("lip_right", (0.5 * span, 0.5 * TRAY_LIP, 0.0),
                                (0.0015, 0.5 * TRAY_LIP, 0.5 * LENGTH + 0.012))):
        tray.parts.append(MachinePart(f"{identity}.{name}", "structural-member", centre, half, mass_kg=0.8,
                                      **black))
        tray.lines.append(_contact(f"{identity}.plate_holds_{name}", plate.identity, tray.parts[-1].identity))
    batteries = [(f"battery_{k}", car_battery(f"battery-{k}", kind=kind), centre)
                 for k, centre in enumerate(bank_positions(count))]
    return tray, batteries


CAR_BATTERY_PARTS = {"car-battery": lambda: car_battery()}
