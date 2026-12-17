RENDER REPAIR PLAN
Pinned 2026-12-16, rewritten the same day to the owner's intent.
Status: plan; nothing changed yet.

WHAT THIS IS FOR

The game is a Nodus canvas. It exists to show the Nodus system off by being
effective, self-evident, and able to be told as a metaphor: machines in a
house, cables between them. Nodes and edges do the work. So:

  - The shell is a shell. It puts input on ports, takes the newest frame off
    a port and presents it. SDL draws nothing of the game. The shell never
    steps the graph to get an answer, never waits on it, and never decides
    when the game renders.
  - Blocking is the worst thing any row can do. No row waits on another
    canvas, a fence, a lock held across work, or a reply.
  - Any canvas anywhere in the nesting must be able to run a true Free mode:
    on its own workers, at its own pace, not held to its parent's tick.

What each device is meant to be:
  - Phong machine: the house's renderer. It decides, on the house's own
    ticks and through its own timing card, when to draw.
  - Slime: a test device for a managed-time simulation with renderable
    output. Its frames are a LOW-PRIORITY BACKGROUND render job on the Phong
    machine. It proves a background job can run effectively without
    disturbing the player's view.
  - VCR: takes a video feed and turns it into files. Here it records the
    slime at the slime's own pace, from an auxiliary input on the Phong
    machine. It does not touch the main thread.
  - TV: a sink with its own presentation role. Leave it as it is.
  - Backup frame (the shell's local draw): only after a timeout shows the
    game's own rendering cannot keep up. Not before the first frame, not
    while a frame is merely in flight.

WHAT THE AUDIT FOUND AGAINST THAT

A. The live video path steps the house to wait for a render.
   After every buffer swap the shell calls worker.submit
   (studio_property_view.cpp:14335). submit waits by default
   (studio_map_machine.h:136); the wait loops this->frame(0.) -- a full
   house step at dt 0 -- until the Phong job finishes, up to 45 s
   (studio_map_machine.cpp:9223). Every displayed frame.
B. The shell decides when the game renders.
   It orders a frame every display frame (direct path: submit_live in
   present_walk_frame; buffered path: submit after swap) and writes the
   ticket straight onto the Phong cable (ComputeRack::submit_phong,
   studio_map_machine.cpp:2317). The Phong board's own order outlet (its
   exposure chip publishes circuit_.work, :939-943) is never fed.
C. Every shown feed is redrawn on every order, changed or not
   (VideoMatrix::needs_feed, studio_blueprint_machine.cpp:436).
D. No timing card on any render path (timing_card.py is fitted only to the
   DT rack's room card and the Blueprint Desk timers).
E. The slime is not a background job: its frame is drawn inside the same
   Phong job as the player's view (run_video), on the same order.
F. The VCR reads back the slime frame on the main thread (glReadPixels in
   the shell's poll_video, studio_property_view.cpp:3015-3022).
G. The shell's local renderer draws the full view on the main thread before
   the worker's first frame and whenever the buffered frame is not yet
   ready ("awaiting video"), with no timeout.
H. The Phong job holds the scene lock for its whole draw
   (studio_property_view.cpp:3190).
I. A canvas row runs the canvas it holds by calling nodus_headless_step,
   which waits for that canvas's tick (module_library/source/tools/
   canvas_row.cpp, host()). The row's worker blocks; the inner canvas
   cannot run free of its parent. Every canvas also builds its own
   full-size worker pool, with no shared budget.
J. Offline stills and verification also step the graph to wait (waiting
   submit; capture_still's idle(0.) retries; the compute check's
   frame(1/60) loop; load-time black frames).

THE REPAIR, IN ORDER

1. Take the shell out of the live render loop (A, B).
   Remove the waiting submit and its frame(0.) loop. The shell stops
   ordering frames at all: it reads the newest finished frame off the video
   output and presents it, or presents the last one again.
2. The Phong machine orders its own frames (B).
   The camera's view already reaches the Phong scene chip. The exposure
   chip forms the order on the house tick and sends it through its own
   outlet; the direct cable publish is removed. The window size the shell
   presents at goes in as an input port, nothing more.
3. The standard timing card on that outlet (D).
   timing_card.machine(...) unchanged, mounted as boot_room_timing mounts
   the room card. frequency_hz = most renders per second, gate_divisor = one
   in N, enabled 0 = no video; a turn not run is given back. Its inputs on
   board headers for the camera's face, the Resident's dial order and the
   energy controller.
4. Render on change (C).
   The player feed is drawn for a new camera revision or a changed scene,
   as the console and slime feeds already key on their revisions.
5. Slime as a low-priority background job on an auxiliary input (E).
   The slime's frames reach the Phong machine on an auxiliary input as
   their own orders, at the slime's own pace, queued behind the player's
   view; the Phong work row takes them when it has room.
6. VCR on that auxiliary feed (F).
   The VCR records the slime frames from the auxiliary input, reading back
   inside the work that drew them (or asynchronously, fenced, a frame
   later), and writes its files off the main thread.
7. Backup frame only on a timeout (G).
   The shell presents the last good frame while one is in flight. Only if
   no new frame has arrived within a timeout does the local draw take over,
   and it hands back as soon as the game's frames return.
8. No lock held across the draw (H).
   The Phong job reads what it needs from its own inputs; it does not hold
   the shell's scene lock for the whole render.
9. Nodus: true Free mode at any depth (I).
   A canvas row stops stepping the canvas it holds and waiting. It passes
   tokens in and out of the inner canvas's ports and returns; the inner
   canvas runs on its own scheduler, Scheduled on the parent's ticks or
   Free on its own. Worker pools get one budget across canvases instead of
   a full pool each.
10. Offline and verification stop stepping to wait (J).
   Request, then read on later frames through the house's own ticks.
   NODUS_STEP_GUARD and the step census are the proof.

TO TRACE BEFORE STEP 2

  - Where exec.studio.still is declared and what it runs.
  - The chain from the room timing card's turn to the slime geometry
    revision.
  - What else reads phong_generation / finished (stills, image turn).
  - What the TV's sink does with SDL, so step 1 leaves it untouched.
