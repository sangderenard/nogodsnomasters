"""The sync distributor's chip as a Nodus row: one camera sync edge fanned out to its outputs.

An AbstractTensor row function compiled to a Nodus row tool (the route the tone row and the hot-light rows
take, hot_light_rows.write_row_request). The batch is the distributor's output count, fixed when the machine
is built; every column is [batch]. The row is the distributor board's `sync` chip (pcb_studio), ticked once a
board step (pcb_studio.STEP_HZ, 50 us): no transient of the trigger circuit is simulated, only when each
output's contact closes.

  trigger         the wired IN (sync_in), the built-in receiver's trigger (radio_sync) heard only while the
                  transmitter's channel (radio_channel, 0 for silence) equals the RX CH DIP (in_channel), or TEST:
                  the same in every lane
  edge            a rising trigger while a lane is armed (its last pulse over) restarts that lane's clock
                  (`since`, seconds since the edge; IDLE when it has run out)
  main flash      DELAY (delay_ms) after the edge, later if the lane's pre-flashes need the room
  pre-flashes     FLASHES - 1 of them (FLASHES 1, 2, 3): the last PRE_LEAD_S before the main flash, an earlier one
                  PRE_SPACING_S before that (flash_parts.PRE_FLASH); `pre` is 1 during a pre-flash's closure
  out             the lane's contact, closed PULSE_S for each flash while its ON toggle (enabled) is up; the radio
                  relays it on the lane's channel (a connector's matter, pcb_studio)
  fired           the lane's FIRED LED: lit LED_HOLD_S from its main flash
  armed           the lane's last pulse is over (the panel's ARMED LED is every lane armed)

Selections are gates, clamp((x + EPS) / EPS, 0, 1) for x >= 0, so the row is straight-line tensor arithmetic.
"""
from flash_parts import DELAY_MS, FLASH_COUNTS, PRE_FLASH

PULSE_S = 0.002
LED_HOLD_S = 0.2
PRE_LEAD_S = PRE_FLASH["lead_ms"] / 1000.0
PRE_SPACING_S = PRE_FLASH["spacing_ms"] / 1000.0
#: the clock's value with no sequence: past every lane's last pulse and LED
IDLE = DELAY_MS[1] / 1000.0 + PRE_LEAD_S + (max(FLASH_COUNTS) - 2) * PRE_SPACING_S + PULSE_S + LED_HOLD_S + 1.0
#: a gate's width (s): far below the 50 us board step
EPS = 1e-7

SYNC_SOURCE = f'''
def sync_row(sync_in, radio_sync, radio_channel, in_channel, test, enabled, delay_ms, flashes, since, last, dt):
    eps = {EPS!r}
    heard = radio_sync * (1.0 - ((radio_channel - in_channel).abs() / 0.5).clamp(min=0.0, max=1.0))
    a = 0.5 * (sync_in + heard + (sync_in - heard).abs())
    trigger = 0.5 * (a + test + (a - test).abs())
    pres = (flashes - 1.0).clamp(min=0.0, max=2.0)
    has_pre = ((pres - 0.5) * 1000000.0).clamp(min=0.0, max=1.0)
    two_pre = ((pres - 1.5) * 1000000.0).clamp(min=0.0, max=1.0)
    room = has_pre * ({PRE_LEAD_S!r} + two_pre * {PRE_SPACING_S!r})
    d = delay_ms / 1000.0
    main = 0.5 * (d + room + (d - room).abs())
    armed = ((since - main - {PULSE_S!r} + eps) / eps).clamp(min=0.0, max=1.0)
    rising = ((trigger - 0.5) * 1000000.0).clamp(min=0.0, max=1.0) * ((0.5 - last) * 1000000.0).clamp(min=0.0, max=1.0)
    start = rising * armed
    t = since * (1.0 - start)
    on = ((enabled - 0.5) * 1000000.0).clamp(min=0.0, max=1.0)
    m0 = ((t - main + eps) / eps).clamp(min=0.0, max=1.0)
    m1 = ((t - main - {PULSE_S!r} + eps) / eps).clamp(min=0.0, max=1.0)
    p0 = main - {PRE_LEAD_S!r}
    q0 = ((t - p0 + eps) / eps).clamp(min=0.0, max=1.0) - ((t - p0 - {PULSE_S!r} + eps) / eps).clamp(min=0.0, max=1.0)
    p1 = p0 - {PRE_SPACING_S!r}
    q1 = ((t - p1 + eps) / eps).clamp(min=0.0, max=1.0) - ((t - p1 - {PULSE_S!r} + eps) / eps).clamp(min=0.0, max=1.0)
    pre = on * (has_pre * q0 + two_pre * q1)
    out = on * (m0 - m1) + pre
    f1 = ((t - main - {PULSE_S + LED_HOLD_S!r} + eps) / eps).clamp(min=0.0, max=1.0)
    fired = on * (m0 - f1)
    since_next = (t + dt).clamp(max={IDLE!r})
    return out, pre, fired, armed, since_next, trigger
'''
SYNC_INPUTS = ("sync_in", "radio_sync", "radio_channel", "in_channel", "test", "enabled", "delay_ms",
               "flashes", "since", "last", "dt")
SYNC_OUTPUTS = ("out", "pre", "fired", "armed", "since_next", "last_next")


def lane_values(parameters, outputs):
    """The row's per-lane settings, [outputs] each, from the distributor's law parameters."""
    return {"enabled": [parameters[f"out_{n}_enabled"] for n in range(1, outputs + 1)],
            "delay_ms": [parameters[f"out_{n}_delay_ms"] for n in range(1, outputs + 1)],
            "flashes": [parameters[f"out_{n}_flashes"] for n in range(1, outputs + 1)],
            "in_channel": [parameters["in_channel"]] * outputs}


def row_request(output_dir, *, batch, turing_root=None, backend="llvm"):
    """Write the sync row's Nodus row-tool request for a distributor of `batch` outputs -> its path."""
    import hot_light_rows
    return hot_light_rows.write_row_request("sync_row", SYNC_SOURCE, SYNC_INPUTS, SYNC_OUTPUTS, batch, output_dir,
                                            turing_root=turing_root, backend=backend)


def write_machine_table(machine, output_dir, product_receipt):
    """Install the compiled sync chip with the placed circuit's initial settings."""
    import hot_light_rows
    import pcb

    chip = machine.chips()["sync"]
    return hot_light_rows.write_machine_table(
        machine, chip, "SyncDistributor", output_dir, product_receipt, fields=SYNC_INPUTS,
        inputs=("sync_in", "radio_sync", "radio_channel", "test", "enabled", "delay_ms", "flashes"),
        outputs=SYNC_OUTPUTS[:-2], retained={"since_next": "since", "last_next": "last"},
        values={"dt": pcb.schedule(machine).period_s, "since": IDLE, "last": 0},
        vectors=lane_values(chip.settings, chip.batch),
    )
