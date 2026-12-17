RENDER TIMING CARD: PLAYING WITHOUT VIDEO, OR AT A SET RATE
Pinned 2026-12-16. Status: idea, not built.

WHAT IT IS

A card that decides how often the house sends anything to be rendered.
It holds two settings:

    Minimum delay   the least time between two frames sent to render
                    (seconds of house time; 0 = no limit)
    Skip ratio      send one frame in N that the delay allows
                    (1 = every one; 0 = send none: no video at all)

With the delay at 0 and the ratio at 1, the house renders as it does
today. Raising either thins the frames out. A ratio of 0 lets the house
run with no video: the simulation, the walk, the machines and the
Resident all keep running, and the screen shows the last frame it got.

WHY

  - Agents and simulated runs do not watch a screen. An agent driving the
    Resident over the relay wants stills when it asks for them (and,
    later, a still every few seconds), not sixty frames a second it never
    reads.
  - A long simulated run, such as a generator test, the brine pool
    filling with heat, or a day of weather, can run far faster with
    rendering cut to a frame a second or none.
  - A player can choose a very low frame rate as well: a slow machine, a
    test session, or a deliberately sparse look at a long run.

WHERE IT FITS

  The PLAYER CAMERA on the resident rack (house_resident.py, board
  nodus.studio.geometry.camera). It is where a view becomes work for the
  Phong machine: its "view" output feeds the fibre to the renderer, and
  its "phong" and "phong_importance" outputs carry what the Phong machine
  shades. Gating there stops the work before it is done. The video matrix
  on the timing rack is downstream: it only routes frames that were
  already rendered to the shell, the TV and the projector, so gating
  there would save nothing.

  So: an expansion card in the camera, on the path from "view" to
  "phong". It is a counter and a clock: each house tick it adds the
  tick's dt, and when the minimum delay has passed and the skip count
  comes round, it lets that view through; otherwise the Phong machine
  gets nothing that tick.

  The camera's face gets two controls for the settings (a dial for the
  delay and a selector for the ratio, including OFF), so a player sets it
  by hand like any other panel.

HOW CONTROLS SEND IT

  The card's two settings are inputs on ports, so anything that can put a
  value on a port can set them:

  - the camera's own dials (a player in the house);
  - the Resident's existing "dial" order (control number, value 0-1),
    which an agent already sends over the relay. Giving the camera's
    dials control numbers the Resident can reach lets an agent turn video
    down for a run and up again for a still;
  - the house clock and the energy controller's server can set them the
    same way for scheduled or unattended runs.

  None of this needs the shell. The shell presents whatever frame
  arrives and keeps showing the last good one when none does. It never
  asks for a frame and never waits for one.

WHAT IT DOES NOT CHANGE

  - Stills on request (the capture job, and the agent stills still to
    build) go straight to the renderer at a chosen pose. They are not
    player frames, so the card does not thin them out.
  - The simulation step and the house tick are unchanged. Only the work
    sent to render is thinned.

OPEN QUESTIONS

  1. Should the delay count house time (so a slowed or sped-up house
     keeps its ratio) or wall time (so a player gets a steady rate)? As
     written it counts house time.
  2. Should OFF also stop the shadow views and importance maps the camera
     sends, or only the shaded frame?
  3. Does the Resident's own view (for agent stills) get its own card, or
     share this one with a separate ratio?
