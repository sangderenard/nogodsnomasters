"""The Fabricator assembler’s panel and sequence chip."""

import numpy as np
from numpy import int32


VACUUM_SETTLE_S = 0.5
E_BORE, E_TAKE, E_PLACE, E_PRESS, E_JOINT, E_HOME, E_CUT = 1, 2, 3, 4, 5, 6, 7
ASM_OPS = ("home", "drill", "pick", "solder", "print")
ASM_HOME, ASM_PICK, ASM_SOLDER = 1, 3, 4


def assembler_firmware(home, drill, pick, solder, print_, event, token, at, loaded, busy, steps, vacuum, parts,
                       speed, pos, homed, seek, op, request, last, origin, speed_run, item, placed_n, soldered_n, ack, fault,
                       waited, period_s):
    """Adapt the Python chip's packed lane pins to the same registers as the native row."""
    import pcb

    pos_lanes = pcb.unpack(pos, "f64") if isinstance(pos, (bytes, bytearray)) else pos
    origin_lanes = pcb.unpack(origin, "f64") if isinstance(origin, (bytes, bytearray)) else origin
    values = assembler_firmware_row(home, drill, pick, solder, print_, event, token, at, loaded, busy, steps, vacuum,
                                    parts, speed, np.asarray(pos_lanes), homed, seek, op, request, last,
                                    np.asarray(origin_lanes), speed_run, item, placed_n, soldered_n, ack, fault, waited,
                                    period_s)
    return tuple(pcb.pack(value, "f64") if i == 10 else value.item() for i, value in enumerate(values))


def assembler_firmware_row(home, drill, pick, solder, print_, event, token, at, loaded, busy, steps, vacuum, parts,
                           speed, pos, homed, seek, op, request, last, origin, speed_run, item, placed_n, soldered_n,
                           ack, fault, waited, period_s):
    """The assembler's panel and sequence. Pick and solder take the next part of the placement file each press;
    a TAKE event is acknowledged only once the vacuum switch says a part is on the nozzle (till then: HOLD)."""
    pressed = int32(home != 0) + 2 * int32(drill != 0) + 4 * int32(pick != 0)
    pressed = int32(pressed + 8 * int32(solder != 0) + 16 * int32(print_ != 0))
    home_edge = home != 0 and last % 2 == 0
    drill_edge = drill != 0 and (last // 2) % 2 == 0
    pick_edge = pick != 0 and (last // 4) % 2 == 0
    solder_edge = solder != 0 and (last // 8) % 2 == 0
    print_edge = print_ != 0 and (last // 16) % 2 == 0
    last_three = np.where(pick_edge, 3, np.where(solder_edge, 4, 5))
    first = int32(np.where(home_edge, 1, np.where(drill_edge, 2, last_three)))
    started = homed != 0 and op == 0 and (home_edge or drill_edge or pick_edge or solder_edge or print_edge)
    active = homed != 0 and op != 0
    empty = active and steps == 0
    finished = active and steps != 0 and loaded == request and not busy
    operation = int32(np.where(started, first, np.where(empty or finished, 0, op)))
    count = int32(request + int32(started))
    buttons = int32(np.where(homed != 0, pressed, last))
    start_position = np.where(started, pos, origin)
    new_board = started and operation == ASM_HOME
    placed = int32(np.where(new_board, 0, placed_n + int32(finished and op == ASM_PICK)))
    soldered = int32(np.where(new_board, 0, soldered_n + int32(finished and op == ASM_SOLDER)))
    selected_item = np.where(operation == ASM_PICK, placed, np.where(operation == ASM_SOLDER, soldered, 0))
    next_item = int32(np.where(started, selected_item, item))
    no_parts_left = started and (operation == ASM_PICK or operation == ASM_SOLDER) and next_item >= parts
    next_op = int32(np.where(no_parts_left, 0, operation))
    next_fault = int32(np.where(no_parts_left, 1, np.where(empty, 2, np.where(started, 0, fault))))
    next_speed = np.float64(np.where(started, speed, speed_run))
    waiting_for_part = event == E_TAKE and not vacuum
    acknowledged = event != 0 and not waiting_for_part
    next_wait = np.float64(np.where(waiting_for_part, waited + period_s, np.where(acknowledged, 0.0, waited)))
    waiting = waiting_for_part and next_wait > VACUUM_SETTLE_S
    next_ack = int32(np.where(acknowledged, at + 1, np.where(started, 0, ack)))
    return (np.uint8(next_op == 1), np.uint8(next_op == 2), np.uint8(next_op == 3),
            np.uint8(next_op == 4), np.uint8(next_op == 5), np.uint8(waiting), np.uint8(homed == 0),
            next_op, count, buttons, start_position, next_speed,
            next_item, placed, soldered, next_ack, next_fault, next_wait)
