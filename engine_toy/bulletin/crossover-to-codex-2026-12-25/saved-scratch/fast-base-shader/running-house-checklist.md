# Live shaders: what to look at and measure in the running house

Everything here is **native**: the house's own renderer, on the RTX 3060. Nobody has carried this list out. All the code
is on the default branches; only nodus `413e4dd` may not be in the running build yet: ask the coordinator.
Measured outside the house on 2026-12-25: Base and Cartoon about 5 ms a frame, Studio 38 to 141 ms.

## How the numbers come out

Start the house with `NODUS_VIDEO_PROFILE` set. The house's error log then carries, for the player feed:

- `[video profile] feed=0 draw_ms=… output_ms=… gap_ms=…` one line a frame: the draw, the send, the idle gap.
- `[shader profile] … gpu_ms=a,b,c,d,e,f cpu_ms=… wait_ms=…` the frame split by pass.
- `[light profile] … point_maps=N` how many lamp shadow pictures were drawn that frame.
- `[video path] <microseconds> auto_base|auto_studio <lane> <median in microseconds>` each time AUTO turns a lane.

Frame time below means `draw_ms + output_ms` of feed 0; frames per second is 1000 / (that + `gap_ms`).
Take 300 frames of each, moving the camera the whole time (a feed is only drawn when its view changes), and give
the median and the 90th percentile.

**What else was on the graphics card.** The frame time (pin 48, `draw_ms`) waits for the card, so it also holds the
time spent waiting for other programs' work on the same card. Beside every number write down what else was drawing
while it was taken, from two readings, one as the 300 frames start and one as they end:

- `nvidia-smi pmon -c 1 -s um` (every program on the card, its share and memory) and `nvidia-smi --query-gpu=utilization.gpu,clocks.sm,power.draw --format=csv`.
- By name if present: the house's own other work (which feeds were drawing, a camera or light-table picture, a Vulkan
  or OpenGL compute row), a second Nodus, Ollama or another model, a browser with the live page or a video open,
  the desktop window, a recording or video encode.
- The same reading with the house stopped or idle once, as the baseline.

A number taken while another program used more than 5% of the card is kept, marked "shared", and not compared with one
that was not. Compare two shaders only when both lists are the same; take them back to back.

## Views (same three for every shader, 1280x720, nobody else in the house)

1. Rack room, standing at the door looking at the racks (many lamps, screens lit).
2. Yard, looking at the house front in daylight.
3. Walking the corridor from the rack room to the workshop (the lamp mix changes every step).

## 1. Frame time by shader

| SHADER | SHADOWS | Passing |
|---|---|---|
| Studio | FAST | The reference. In the logs of 2026-12-25 its median was 26 and 50 ms. |
| Studio | FULL | The reference for full shadows. Same condition. |
| Base | FAST | Median at most half of Studio FAST in each view, and at most 16.7 ms (60 a second). 90th percentile at most 33 ms. |
| Base | FULL | Standing still: within 20% of Base FAST (the lamp shadow pictures are kept, not redrawn). Moving in view 3: median at most 33 ms. |
| Cartoon | FAST | Median at most 1.3 times Base FAST. |

If Base FAST is not at most half of Studio FAST, the shader has not earned its name and the report must say so.

## 2. Lamp shadows refilling (Base, SHADOWS FULL)

Open and close a door in view 1 (casters change), and separately switch a room's lamps.
Read `point_maps` and the frame time for the next 120 frames.

- Passing: at most 3 pictures a frame; each of those frames at most 33 ms slower than the still frame; the whole
  set (about 234 pictures for 39 lamps) done inside 100 frames; frame time back to the still value after.
- Also look: no shadow popping across a wall while it refills, no light leaking through the rack room wall.

## 2b. The freeze that nodus `413e4dd` ends (Studio, SHADOWS FULL)

Stand still while the sun moves. `point_maps` stays 0 and no frame is longer than the others. Before the fix that frame
took about 1.65 s. After a door closes one long frame of about 1.7 s is still expected with Studio on FULL.

## 3. AUTO tripping and coming back

Every lane starts on Studio. Turn SHADER to Auto on the player's lane first. Each lane goes by its own feed's frames.
The machine's display shows the player's frame time first, the draw time second, and the shader drawn last
(0 Studio, 1 Base, 2 Cartoon). Log lines: `[video path] <us> auto_base <lane> <median us>` and `auto_studio`.

- Before AUTO is chosen: no `auto_` line, and every lane draws as it did before the lay.
- Agreement: the display's first number within 1 ms of `draw_ms + output_ms` on the same frame.
- Trip: in a view where Studio's median is over 33 ms, `auto_base 0` appears within 45 drawn frames and the picture
  becomes Base. Where Studio's median is under 33 ms it never appears in 60 seconds.
- Return: in a view where Base's median is under 12 ms, `auto_studio 0` appears 10 to 11 seconds after the trip.
- Heavy view: at most 5 returns to Studio a minute (each stay on Base is at least 10 s, each on Studio at least 3 s).
- Another lane left on Studio does not change while the player's lane turns.
- With SHADER on Studio, Base or Cartoon no `auto_` line appears.

The five numbers (frames, slow ms, quick ms, seconds of quick drawing and hold, least seconds on Base) are the
board's `auto_rule` column and can be changed without a build.

## 4. Switches and knobs, each clicked through every position

| Control | Positions | What must be seen |
|---|---|---|
| SHADER | Studio, Base, Cartoon, Auto | Picture changes within 2 frames; knob servo moves to the mark. |
| SHADOWS | Fast, Full | Under Base and Cartoon: lamp shadows appear (rack room right wall darkens from about 0.54 to about 0.24). |
| LAMP BOUNCE | 11 marks, 0 to .5, wraps | Under Base: the rack room ceiling darkens toward 0 and brightens toward .5; no change under Studio. |
| LAYERS | 12 | Each position removes the layer it names, under all three shaders. |
| MARKS | 11 | Under Cartoon only: the shade pattern changes. |
| FEED LANE | 4 | The other controls show and change that lane's settings only. |

RENDERER is gone from the faceplate (seen in the live house's photograph, 2026-12-25).

## 5. Views never checked in any build

- A lit screen in the rack room, a blueprint table slide, the wall projector's thrown picture, the key lamps on
  the photography set, and a camera with its iris opened (depth of field), each under Base and Cartoon.
  Passing: screens upright and readable, the projector's picture on the wall, no black or missing surfaces.

## 5b. Cartoon: sky and lens (none of it seen in the game yet)

- Outdoors, SHADER on Cartoon: the sky is a pale-to-deep blue gradient. Dark blue-black means the build is older
  than the clear fix in `draw_live`.
- Depth of field on, eye focused near: far parts are blurred, every ink line stays sharp, no dark fringe where the
  house meets the sky. Depth of field off: the same picture as with LAYERS on "blur".
