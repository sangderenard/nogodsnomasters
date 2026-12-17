LEVEL 2: THE SHELL STOPS STEPPING THE HOUSE (2026-12-17)

DONE

  Nodus 5027a33: the graph's own clock. nodus_headless_clock_start(g, period,
  max_dt) ticks the top canvas on a runtime thread in real time, one tick in
  flight at most, hook and contract ports served at each boundary. While it
  runs, nodus_headless_step refuses. Tested: a nested canvas carries 12 values
  in order with the caller only publishing and consuming ports.

WHY THE CLOCK IS NOT ON IN THE GAME YET

  MapMachine::frame steps the house, and around that step 22 helpers write
  straight into machine fields on the shell's thread and read results back
  after the step. They work only because the shell and the house take turns.
  With the house on its own clock, each of those writes is a race. Each must
  become a wire before the clock goes on.

  What the helpers push in, by kind:

  A. Time. dt written into fields: slime dt_command, tone elapsed, sheet
     motion period_s, every socketed board's "dt", the Fabricator panel
     period, the generator card period, the Light and light controls
     simulation_dt. A row already receives dt with its tick; the compiled
     board wrappers read a "dt" column the shell fills instead.
  B. Power. mains_inlet_v, line_v, analog_supply_v into boards and tones,
     from house_power_, which the shell simulates (scene.step_house_power).
  C. Shell simulations the house should own: step_weather,
     step_house_power, step_irrigation, step_pond, move_doors.
  D. Lockstep one-shots: Fabricator period set then zeroed, pulses zeroed
     after the step, edit card pins with a run-count wait, live take,
     server reply boxes read as text fields.
  E. Already on ports (fine under a clock, read on the shell's thread):
     walk receipts, inventory receipts, game I/O signals, pond wires, slime
     commands, SDL dump.
  F. Other: learning/HAL, curtain cards, avatar feed and receive, printer
     Wi-Fi, programmer target, socketed board chip mounting.

  Also 15 places outside the live loop step the house and wait (card
  actions, load, verification, offline stills).

SLICES, IN ORDER

  1. Time: a board design declares its time input; the generated wrapper
     fills it from the row's own tick dt (fixed in the wrapper generator, not
     in generated code). The shell's dt writes go.
  2. Power: the house electrical system as a machine; volts out on wires to
     board and tone inlets.
  3. Weather, pond, irrigation, doors as machines.
  4. One-shots and the rest (D, F) as orders and receipts on ports.
  5. The 15 waiting call sites become request-now, read-later.
  6. Clock on in the game; MapMachine::frame/idle and every step call go.
