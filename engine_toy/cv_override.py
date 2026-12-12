"""CV OVERRIDE: control voltages into a servo'd machine's controls over DB-25s on its back, and the 1U patch plate that
brings them to the front of the rack.

The port (on the machine's back, a female DB-25 a group of controls)
--------------------------------------------------------------------
    pins 1 .. 12, 14 .. 25   a control's CV each (PINS, in order), 0 .. 10 V over its travel; a stepped switch takes
                             its positions in equal steps
    pin 13 and the shell     ground
The servo card holds each line at -12 V through 100k. A plugged source (a few hundred ohms) overrides that pull, so
the card reads a line in 0 .. 10 V as a CV and a line below -1 V as nothing plugged. With a CV in, the card makes it
the control's servo target: the knob turns to follow it, as it follows automation, and the voltage wins over a SET
frame. Unplugged, the knob is the hand's and automation's again. Nothing at the plate is powered or switched.

The plate (1U, two rows of 24 BNC jacks on the front, a DB-25 a row on the back of its shallow box, jack n of a
row wired to PINS[n - 1])
--------------------------------------------------------------------------------------------------------------
A DB-25 snake (cable_factory.db25_snake) joins a machine's port to a plate. A breakout (cable_factory.db25_breakout)
takes the port straight to BNC plugs where there is no plate.
"""
from machines import MachinePart

import connector_bin as cbin
import lab_instrument as lab
from light_table_parts import _contact, _machine

PINS = tuple(range(1, 13)) + tuple(range(14, 26))
GROUND_PIN = 13
CV_RANGE = (0.0, 10.0)
UNPLUGGED_V, PULL_OHM, SENSE_BELOW = -12.0, 100e3, -1.0
PROTOCOL = "CV override: 0 .. 10 V over the control's travel; unplugged lines pulled to -12 V (100k), read as none"


def pinout(controls):
    """{pin: control} for up to 24 controls in order, ground on GROUND_PIN."""
    if len(controls) > len(PINS):
        raise ValueError(f"{len(controls)} controls: a DB-25 carries {len(PINS)}")
    return {**{PINS[k]: c for k, c in enumerate(controls)}, GROUND_PIN: "ground"}


def override_column(control):
    """The law column a control's override line drives ("matrix/knob_gain_1_1" -> cv_gain_1_1, an
    oscillator's COARSE -> <osc>_cv_frequency), or None where its chip reads no line yet."""
    insert, _, knob = control.rpartition("/")
    name = knob.removeprefix("knob_")
    if insert == "matrix" and name.startswith(("gain_", "level_")):
        return f"cv_{name}"
    if insert.startswith("osc_") and name == "coarse":
        return f"{insert}_cv_frequency"
    return None


def port(identity, at, *, controls, label):
    """A female panel DB-25 on a back at `at` (its face, the panel's outward normal -z): its parts, the first
    naming the port and carrying its pinout and, for each pin whose control's chip reads a line, the column
    it drives (`pin_columns`: the bench joins a breakout's tail on that pin to it)."""
    parts = cbin.dsub(identity, at, (0.0, 0.0, -1.0), (0.0, 1.0, 0.0), shell="B", gender="female",
                      mount="panel")
    head = parts[0]
    head.part_role = "cv-override-port"
    head.attributes.update({"control_label": label, "connector": "DB-25", "flow": "in", "protocol": PROTOCOL,
                            "pinout": pinout(controls), "cv_range_v": list(CV_RANGE),
                            "pin_columns": {str(PINS[k]): col for k, c in enumerate(controls)
                                            if (col := override_column(c))},
                            "unplugged_v": UNPLUGGED_V, "pull_ohm": PULL_OHM, "sense_below_v": SENSE_BELOW})
    return parts


def target(volts, positions=0):
    """The servo target (0 .. 1 of travel) a CV makes, or None for an unplugged line; a stepped control's
    `positions` > 1 snaps it to the nearest step."""
    if volts < SENSE_BELOW:
        return None
    t = min(max((volts - CV_RANGE[0]) / (CV_RANGE[1] - CV_RANGE[0]), 0.0), 1.0)
    return round(t * (positions - 1)) / (positions - 1) if positions > 1 else t


# ------------------------------------------------------------------------------------------------ the plate
PLATE_ROWS = 2                        # a row a DB-25: 48 jacks, the high-density 1U BNC panel's two rows of 24
PLATE_JACKS = len(PINS)               # a row's
PLATE_PITCH = 0.0178                  # across a row
ROW_PITCH = 0.0175                    # between the rows
BOX_DEPTH = 0.045                     # the shallow box behind the plate that holds the wiring and the DB-25s


def cv_patch_plate(identity="cv-plate", *, labels=None, titles=("CV A", "CV B"), u=0):
    """A 1U plate of two rows of 24 BNC jacks, the top row wired to DB-25 A on the back of its box and the bottom
    to DB-25 B, jack n of a row to PINS[n - 1]. `labels` [row A's legends, row B's] (the controls each snake
    reaches, "" a spare); `u` the rack unit it hangs in."""
    import rack_parts
    rows = [list(r) for r in (labels or [[str(k + 1) for k in range(PLATE_JACKS)]] * PLATE_ROWS)]
    rows += [[]] * (PLATE_ROWS - len(rows))
    rows = [r + [""] * (PLATE_JACKS - len(r)) for r in rows]
    n = PLATE_ROWS * PLATE_JACKS
    m = _machine(identity, f"1U CV patch plate, {n} way",
                 f"{n} BNC jacks in two rows on the front of the rack, each row wired to a DB-25 behind: the far "
                 f"end of the snakes from a machine's CV ports.")
    y0 = rack_parts.bottom_of_units() + u * lab.RACK_U
    yc = y0 + 0.5 * lab.RACK_U
    t = 0.0015
    z = 0.5 * t
    plate = MachinePart(f"{identity}.plate", "structural-member", (0.0, yc, z),
                        (0.5 * lab.RACK_PANEL_WIDTH, 0.5 * (lab.RACK_U - 0.0008), 0.5 * t), mass_kg=0.35,
                        material="black_matte_paint", part_role="panel")
    hw = 0.5 * PLATE_PITCH * PLATE_JACKS + 0.004
    box = MachinePart(f"{identity}.box", "structural-member", (0.0, yc, -0.5 * BOX_DEPTH),
                      (hw, 0.5 * lab.RACK_U - 0.004, 0.5 * BOX_DEPTH), mass_kg=0.3, material="steel-plate",
                      part_role="enclosure", attributes={"hull": "back-panel"})
    m.parts = [plate, box]
    for r, (row, title) in enumerate(zip(rows, titles)):
        y = yc + (0.5 - r) * ROW_PITCH
        for k in range(PLATE_JACKS):
            x = (k - 0.5 * (PLATE_JACKS - 1)) * PLATE_PITCH
            name = f"cv_{'AB'[r]}{k + 1}"
            jack = lab.bnc_jack(identity, name, x, y, z + 0.5 * t, (0.0, 0.0, 1.0), label=row[k] or "-",
                                carries=f"{'AB'[r]}_pin_{PINS[k]}", flow="through")
            jack.attributes.update({"db25": title, "db25_pin": PINS[k], "spare": not row[k]})
            m.parts.append(jack)
            m.lines.append(_contact(f"{identity}.plate_holds_{name}", plate.identity, jack.identity))
        x = (r - 0.5) * 0.070
        db = cbin.dsub(f"{identity}.db25_{'ab'[r]}", (x, yc, -BOX_DEPTH), (0.0, 0.0, -1.0), (0.0, 1.0, 0.0),
                       shell="B", gender="female", mount="panel")
        db[0].part_role = "cv-override-port"
        db[0].attributes.update({"control_label": title, "connector": "DB-25", "flow": "through",
                                 "pinout": {**{PINS[k]: f"jack {'AB'[r]}{k + 1}: {row[k] or 'spare'}"
                                               for k in range(PLATE_JACKS)}, GROUND_PIN: "ground"}})
        m.parts += db
        m.lines.append(_contact(f"{identity}.box_holds_db25_{'ab'[r]}", box.identity, db[0].identity))
    for k, sx in enumerate((-1.0, 1.0)):
        m.parts.append(MachinePart(f"{identity}.screw_{k}", "structural-member",
                                   (sx * 0.5 * lab.RACK_HOLE_SPAN, y0 + lab.RACK_HOLES[0], z + 0.5 * t + 0.0008),
                                   (0.0035, 0.0035, 0.0008), mass_kg=0.002, material="steel-plate",
                                   part_role="fastener",
                                   attributes={"shape": "drum", "drum_axis": [0.0, 0.0, 1.0],
                                               "drum_radius_m": 0.0035, "drum_length_m": 0.0016}))
    return m


CV_PARTS = {"cv-patch-plate": cv_patch_plate}
