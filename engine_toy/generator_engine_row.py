"""Run the installed generator's EngineCycleSim across the machine boundary.

The desktop package keeps the executable and its runtime directory together.
The line protocol receives elapsed seconds, a start contact, and resisting
shaft torque in Nm.
It publishes crank RPM, crank angle in degrees, and whether combustion has
caught. The caller owns the clock and the transfer switch.
"""

from contextlib import redirect_stdout
import math
import os
import sys

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

from engine_cycle_sim import EngineCycleSim
from engines import get


def run(engine_id, commands, readings):
    engine = EngineCycleSim(get(engine_id))
    engine.stop()
    requested = False
    for command in commands:
        seconds, start, torque = map(float, command.split())
        if not (0.0 < seconds <= 0.1 and start in (0, 1) and math.isfinite(torque) and torque >= 0):
            raise ValueError("Invalid generator shaft input")
        if start and not requested:
            engine.engage_starter()
        elif requested and not start:
            engine.starter.release()
            engine.state.ignition_cut = True
        requested = bool(start)
        engine.external_crank_torque_nm = -torque
        if requested or engine.state.rpm > 0:
            engine.step(seconds)
        state = engine.state
        running = requested and not state.cranking and not state.stalled and not state.ignition_cut and state.rpm > 0
        print(f"{state.rpm:.12g} {state.crank_angle_deg:.12g} {int(running)}", file=readings, flush=True)


if __name__ == "__main__":
    protocol = sys.stdout
    with redirect_stdout(sys.stderr):
        run(sys.argv[1], sys.stdin, protocol)
