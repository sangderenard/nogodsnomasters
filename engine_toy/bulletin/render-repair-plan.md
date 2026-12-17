RENDER REPAIR PLAN
Pinned 2026-12-16. From the audit of every way the game draws an image.
Status: plan; nothing changed yet.

The rule every step follows (AGENTS.md): the shell is a shell. It puts input
on ports, takes output off ports, and presents frames. It never steps the
graph to get an answer and never waits on the graph. Request now, read later;
show the last good frame until a new one arrives.

WHAT THE AUDIT FOUND WRONG

A. The live video path steps the house to wait for a render.
   After every buffer swap the shell calls worker.submit
   (studio_property_view.cpp:14335). submit waits by default
   (studio_map_machine.h:136), and the wait loops this->frame(0.) -- a full
   house step at dt 0 -- until the Phong job finishes, up to 45 s
   (studio_map_machine.cpp:9223). Every displayed frame: the main thread is
   held for the whole render, and the house gets ticks nobody scheduled.
B. Frame orders do not come from the house.
   The Phong board's exposure chip has the house's own order outlet: it
   publishes circuit_.work to the GPU worker on the house tick
   (studio_map_machine.cpp:939-943). Nothing ever sets circuit_.work. The
   shell bypasses the board and writes tickets straight onto the Phong cable
   (ComputeRack::submit_phong, studio_map_machine.cpp:2317). So nothing in
   the house can decide how often to render.
C. Every shown feed is redrawn on every order, changed or not.
   run_video redraws each feed some screen selects (VideoMatrix::needs_feed,
   studio_blueprint_machine.cpp:436). The player feed is always selected.
D. No timing card on any render path. The standard card exists
   (timing_card.py) and is fitted only to the DT rack's room card and the
   Blueprint Desk timers.
E. The VCR reads back the whole slime frame on the main thread
   (glReadPixels in poll_video, studio_property_view.cpp:3015-3022) at 25 Hz
   of house time while recording.
F. The main thread draws the whole view a second time while the worker's
   frame is not ready: before the first worker frame (present_walk_frame,
   :10278) and on the buffered path's "awaiting video" recovery draw.
G. Offline stills and verification also step the graph to wait:
   capture/worker.capture use the waiting submit; capture_still retries
   idle(0.) up to 12 times (:2108-2117); the compute verification loops
   frame(1/60) up to 2400 times (studio_map_machine.cpp:2885-2958); the
   property-load black frames step idle(1/120). These are not live play,
   but they are the same forbidden pattern.

THE REPAIR, IN ORDER

1. Stop the live wait (fixes A).
   The buffered path sends its order without waiting, exactly as the direct
   path already does (one order in flight; if the last is unfinished, send
   none this frame) and presents the newest published feed frame.
   MapMachine::submit_phong loses its wait loop; nothing in live play calls
   a waiting submit. Check: the step census shows one shell step per frame
   and no extra ticks; the game draws with video on.
2. Orders originate in the house (fixes B).
   The shell's per-frame request becomes an input on the Phong board's
   exposure chip (a port, like the camera view it already takes). The chip
   sets circuit_.work and publishes it through its own outlet on the house
   tick. ComputeRack::submit_phong's direct cable publish is removed. The
   inventory image turn already shares that chip; keep its priority rule.
3. Fit the standard timing card to the Phong board's order outlet (fixes D).
   timing_card.machine(...) as it is, mounted the way boot_room_timing
   mounts the room card: house clock on the clock socket; "run" lets the
   chip's order out; a turn not run is given back and nothing is drawn.
   frequency_hz = most renders per second, gate_divisor = one in N,
   enabled 0 = no video. Its inputs on board headers so the camera's face,
   the Resident's dial order and the energy controller can set them.
   Check: with the card at 1 Hz the worker's job count drops to 1 Hz and the
   screen holds the last frame between.
4. Redraw a feed only when its source changed (fixes C).
   The player feed redraws on a new camera revision or a changed flag, the
   way the console and slime feeds already key on their revisions. An
   unchanged view re-presents the last texture.
5. VCR readback off the main thread (fixes E).
   Asynchronous readback into a pixel buffer, fenced, read a frame later;
   or the readback in the worker job that drew the frame.
6. No second full draw on the main thread (fixes F).
   Until the worker's first frame, and while video is awaited, present the
   last good frame (or a plain "awaiting video" panel), not a full local
   draw. The local renderer stays for the SDL route and for real recovery
   (unplugged fiber, safety mode, an exception).
7. Offline and verification paths stop stepping to wait (fixes G).
   They request, then read the result on later frames through the house's
   own ticks; their checks count frames, not loop on frame(0.)/idle().
   NODUS_STEP_GUARD and the step census are the proof.

TO TRACE BEFORE STEP 2

  - Where exec.studio.still is declared and what it runs.
  - The chain from the room timing card's turn to the slime geometry
    revision.
  - What else reads phong_generation / finished (stills, image turn) so
    step 1 does not break their bookkeeping.
