RENDER TIMING: THE STANDARD TIMING CARD IN THE PLAYER CAMERA
Pinned 2026-12-16. Status: the card exists; fitting it to the render path is not built.

THE CARD ALREADY EXISTS

engine_toy/timing_card.py is the house's standard board timing circuit
(commit b1eff3f, 2026-12-15). One SymPy law, compiled to a scalar LLVM
gate, decides each offered Nodus turn from the selected clock's seconds:

    inputs   clock_seconds (clock socket), frequency_hz, gate_divisor,
             opportunity_index, enabled, synchronize
    state    last_cycle, last_frequency
    outputs  due, give_back, run

    run = due this cycle AND enabled AND (opportunity mod divisor == 0)
    give_back = the turn was not taken: it goes back to the graph

It is already fitted twice:
  - the DT System rack's room timing card (slime_machine.dt_system,
    room_timing_card=True), mounted by MapMachine::boot_room_timing as
    "nodus.studio.room_timing_card" between the house clock and the
    DT controller;
  - the Blueprint Desk's per-stage timers (blueprint_machine.py),
    mounted by MapMachine::boot_desk_timing.

Its settings map directly onto what render timing needs:
    minimum delay  = 1 / frequency_hz   (one run per clock cycle at most)
    skip ratio     = gate_divisor       (one offered turn in N)
    no video       = enabled 0          (the turn is given back every time)
    resync         = synchronize        (rebase after a clock or rate change)

WHAT IS MISSING

No timing card sits on the render path. The PLAYER CAMERA
(house_resident.py, board nodus.studio.geometry.camera) sends its view
and its Phong work every turn. The work: fit one more standard card,
timing_card.machine(crystal_hz=...), in the camera between "view" and
"phong" (and decide about the shadow views, below), and mount it the way
boot_room_timing mounts the room card: house clock in on the clock
socket, the card's "run" gating the camera's outputs. Use the card as it
is. No new law, no second timing circuit.

The video matrix on the timing rack is downstream: it only routes frames
that are already rendered, so gating there would save nothing.

HOW CONTROLS REACH IT

frequency_hz, gate_divisor, enabled and synchronize are board-header
inputs, so anything that can put a value on a port sets them:
  - controls on the camera's face, for a player in the house;
  - the Resident's "dial" order, which an agent already sends over the
    relay (the card's inputs need control numbers the Resident reaches);
  - the house clock or the energy controller, for unattended runs.
The shell presents whatever frame arrives and keeps the last good one.

WHAT IT DOES NOT CHANGE

  - Stills on request go to the renderer at a chosen pose, not through
    the player camera, so the card does not thin them out.
  - The simulation step and house tick are unchanged; only render work
    is gated, and a turn not taken is given back.

OPEN QUESTIONS

  1. Which clock feeds the camera's card: the house clock (house time) or
     the system clock reference card (wall time)? Both cards exist.
  2. Does a closed gate also stop the shadow views and importance maps,
     or only the shaded frame?
  3. Does each avatar's camera get its own card (likely, once cameras are
     assignable to avatars)?
