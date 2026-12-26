# fast-base-shader: crossover to Codex (2026-12-25, evening)

Read `00-coordinator.md` first. Items marked **checked today** were looked at on 2026-12-25 in the evening.
Items marked **remembered** come from notes and were not checked again. The Claude session that wrote this has stopped and
keeps nothing. This page, the folder `saved-scratch/fast-base-shader` beside it and the default branches are the whole job.
"I" and "me" below are that session.

**In one paragraph.** The house can draw a feed with three shaders: Studio (Marble Studio Phong, for photographs), Base
(fast) and Cartoon. A switch on the Phong machine picks one, and its fourth position, Auto, goes to Base when frames get
slow. All of that is merged, pushed, built, laid and present in the running house. **Measured today with the house's own
package on the RTX 3060, in a test program: Studio takes 38 to 141 ms a frame, Base and Cartoon about 5 ms.** What is
missing is the running house: nobody has turned the switch there and recorded what happened. That is the first thing to
do. The new faceplate is not owed any more: it is on the machine in the running house. The last commit, nodus `413e4dd`,
which stops a 1.65 second freeze, is merged (`9aa4544`). When this was written it was not yet built into the running
house, and **nothing of it was ever looked at in the game** (section 6, step 1).

"Studio" below always means the shader, not the room.

---

## 1. The task

### The owner's words (dates UTC; "to me" = typed in this conversation)

| When | Words |
|---|---|
| 12-24, through the main session, the start | "can you start a sub conversation where we'll try to tune a fast base case shader designed to be as fast as possible while being as visually good as we can get, where our existing shader is for photographic effect and science, we'd be making one to shunt to when things get too difficult to process for a live player" |
| 12-24 12:09, to me. **Replaces the brief's web-first reading** | "this was never ever to be about the web, this was about making a shader for the game, so if you could remove the focus on the web, recognize the real shader is also the marble studio phong shader just adapted to glsl. If we want to try to flex we can try to make something that compiles through turing into web and regular shaders. just a thought, we could try a mode that just uses fill and sun and makes everything emissive just look the color. But I was wondering if there was a right way to build it from the fastest possible skeleton" |
| 12-24 12:15, to me. **Replaces my plan to tune the original** | "I want you to not start with a tuning of the original. I want you to start from basic gaming principles and use best practices to make a skeleton that doesn't inherit any ideosyncracies and is just performant eye candy" |
| 12-24 12:31, to me | "let's do both, um, I need to know what nodus changes you need. I think this is a good stable of shaders, I want you to add a cartoonish cell shader, stylistic, free and energetic, sharp lines outlining cells permitting tiny detail and broad colorful swaths, I think put screens in the game on the cheapest possible shader, some of them might be able to be hand made an even faster one for their purpose" ("both" = smooth lamp light, and screens) |
| 12-24, to me | "When you're done I want the house to have the capacity to switch between shaders, like a selector knob on the phong machine that picks which shader it's going to use and thus what the buffer contract will be, wired into a circuit correctly and made into a fully fabricated machine" |
| 12-24, to me | "check timings and see how much AA we can get on the cell shaded before it's not faster anymore" |
| 12-24, to me | "well, profiling aside, we should be able to fix all of these options and settings into the phong machine at which point they should work in general, I think" |
| 12-24 12:57, to me | "if you could find a way to wire up the layers of the marble studio shader, so we can easily flip through it's options or even use them on these other shaders, like DoF which I'm not sure we've enabled at all yet properly or if we just use a fixed f22 or something" |
| 12-24 13:24, to me | "Start in checkouts" (work in a checkout, not in the main folders) |
| 12-24, to me | "oh, check with your parent, it might be our job to make sure nodus can swap GL for the llvm cpu build you know? so that any time we want to place GL content somewhere that has no GPU it's automatically handled right. some of that or all of that might be done by the parent. coordinate as you finish with them for them to take on your work to their work" |
| 12-24 13:51, to me | "your parent is running the show coordinate final landing and cleanup with them" |
| 12-24, to me | "I would like a little bit of bombastic out of scale shade dots, just also properly sized ones, it's like leopard print, in fact if you know how to make procedural animal patterns, I'd love to be able to use any mix of them for assigning to the shading of cells" |
| 12-24 14:26, to me | "Preset knob" (how the mix is chosen: this is the MARKS switch) |
| 12-24 17:32, to me | "add lamp shadows tied to the shadow knob" |
| 12-25 03:48, through the main session | "there might not be an exit from the viewfinder, there wasn't last I looked. the camera viewfinder was meant to be when lens eeffects became pronounced, or at least, selectable? now we aspire to the lens informed view in the form of full time studio? in the future the camera willl also trigger ray tracting. as things are now I think it just aught to mean you get to make conscious choices of settings, including being able to get bigger apertures, longer lenses" |

The continuation report of 12-24 says the shade marks were my own addition. That is wrong: the owner asked for them.

From the brief, still in force: a second shader "beside the existing one, never a replacement or an edit that slows or
changes the existing one"; "do not restart the house or gateway, do not build Nodus, do not push, do not delete
anything, do not edit or reload Apache"; files under `turing/examples/meowdoku/web/` are public the moment they are saved
in the main folder.

### What the owner decided (12-24 evening, "all your picks"). Do not ask these again

| Decision | State today |
|---|---|
| Lamp bounce is the only further control. Ink weight and colour push stay fixed | done, on the faceplate in the house (**checked today**) |
| The changed faceplate is a new version of the compute-rack product | done: `version="2"`, `engine_toy/house_compute.py:788` (**checked today**) |
| RENDERER (SDL/Library) goes at the next faceplate version | done: gone from the source and from the running house's machine (**checked today**) |
| Cartoon ink goes on after the lens blur | merged (nodus `7a26a9e`, spectral-analyzer `efd7109`); its shader is in the running package. Not looked at in the game |
| Automatic switch: 30-frame median over 33 ms goes to Base, under 12 ms for 3 s comes back, numbers adjustable, a row on a cable and no shell code | merged and in the house; rule test passes. Never turned on in a house |
| The web page may stop redrawing the sun shadow at every packet | done (turing `149991bfd`) |
| The geometry wire keeps the newest 64 packets instead of refusing | merged (nodus `52e8c7a`) |
| The walking lens comes back when the finder closes | merged (nodus `872a5ba`) |

The main session added: per lane; every lane starts on Studio; a hold after each turn; at least 10 s on Base.

### What done looks like

1. In the running house, the same views drawn by Studio, Base and Cartoon, with frame times that show Base clearly faster.
   If it is not, the slow part is found and removed, or the owner is told so plainly.
2. With SHADER on Auto the player's picture goes to Base under load and comes back, seen by a person and in the log.
3. The owner has seen each shader in play and picked the values that are a matter of taste.

---

## 2. State, part by part

"In the house" = in the running package or program. It does not mean seen working.

| Part | State |
|---|---|
| Base shader | Merged, in the house. Drawn in test pictures. **Never seen in live play.** Used daily by the house for the path map's 389 panoramas |
| Is Base faster | **Yes in a test program with the house's package (measured today, section 5). Not measured in the running house** |
| Cartoon, ink, 11 shade-mark choices | Merged, in the house. Drawn in test pictures. Never seen in live play |
| SHADER, LAYERS, MARKS, LAMP BOUNCE | Merged, on the machine in the house, clickable (10 front controls in the live package and photograph, **checked today**). No recorded click |
| Auto | Merged, in the house. `phong_auto_shader_test`: 9 cases passed (**run today**). Never switched on in a house |
| Lamp shadows for Base and Cartoon (SHADOWS on FULL) | Merged, in the house. Seen in test pictures only. Cost in the test: none when nothing moves; after something moved, frames of up to 26 ms while they refill |
| Studio's lamp shadows not drawn while Base or Cartoon draws | Merged (nodus `9cbb126`), no measurement |
| Live-shadow speed-up shared with the modal-worker lane | Merged: nodus `413e4dd`, by `9aa4544`. Compiled in scratch, all checks passed. Not in the running house yet, never looked at in the game |
| Ink after the lens; cartoon sky | Merged, in the house; seen right on the web page, never in the game |
| Screens on the cheapest shader | Half done. `live_screen_linear` draws them all; the one-fetch `live_screen_copy.frag.glsl` is packaged and never loaded; no hand-made faster one exists |
| Key-lamp glow, map monitor and roster, wall projector's picture, screens under a lens | Written and merged; **never seen**, not even in a test picture |
| Depth of field | It was real, not a fixed f/22, and showed only with the finder open. The finder now has 24/35/50/85/135 mm, open to f/1.4 at 35 and 85 mm and to f/2.8 at the others, and down to f/11 |
| Finder: V opens and leaves; wheel lens; `[ ]` focus; `, .` iris | Merged, in the house. `camera_guidance_test` and `house_use_test` exit 0 (**run today**). Not played by me |
| Focus stops 2.7 and 3.5 m | Merged (workspace `e8bf968`), in the running package's table: 5 x 7 x 7 x 4 (**checked today**) |
| Web live page: three shaders, follows the house's switch, sky, screens, lamp shadows, finder with blur | Merged and served. I checked it against a scratch server, not the public page. The main session has since played the camera part in a browser |
| Fill-and-sun-only mode with flat emissive colours | Not done as one setting. LAYERS turns off one thing at a time. It was "just a thought" |
| GL on machines with no graphics card | Not started by anyone. Facts in section 5 |
| Tuning with the owner | Not done. They were sent still pictures and nothing was changed in answer |
| Weak graphics cards, phones | Not measured |
| Slime and the lamp's wobbling hull under Base/Cartoon | Not drawn, or not checked |
| Studio unchanged by my work | By reading only. No picture was compared with one from a build before it |
| Anti-aliasing on the cartoon | Answered from a browser bench only: 8x adds 1 to 2 ms, and no level tried was as slow as Studio |

---

## 3. Where things are

**Everything is on the default branches of four repositories. No other branch, checkout or patch is needed.** To work,
open `codex/fast-base-shader` in the repository you change, as the coordinator's page says; it starts from the default
branch.

| Repository | Main folder | The lane's last commits, all on the default branch |
|---|---|---|
| nodus | `F:\nogodsnomasters\nodus` | `872a5ba` finder, `413e4dd` live lamp shadows |
| turing | `F:\nogodsnomasters\turing` | `149991bfd`, `0c6c8e1` the web live page |
| workspace | `F:\nogodsnomasters` | `f1bdfb5` faceplate, `dbf2267` and `e8bf968` camera |
| spectral-analyzer | `F:\nogodsnomasters\spectral-analyzer` | `cbac23c`, `efd7109` the shaders |

`413e4dd` needs a build and a restart to reach the house, no lay and no Turing compile.

**The files that matter**

| File | What |
|---|---|
| `spectral-analyzer/csrc/shaders/live_*.glsl` (ten) | the shaders themselves. Edit here only |
| `turing/src/compiler/studio_phong_shaders.py` (`live_sources`) and `machine_studio_property_target.py` | copy them into the package, and their WebGL form. Copies in a package are generated: never edit them |
| `nodus/module_library/source/tools/house/phong_raster.cpp` | the renderer: `draw_live`, `live_fill_lamps`, `live_lamp_shadows`, `prepare_live_shadows`, `LiveShaders` |
| `nodus/module_library/source/tools/house/phong_board.h`, `.cpp` | the machine's panel chip: switch positions, Auto (`phong_auto_rule`) |
| `nodus/tools/house_build/build_compute.cpp`, `build_objects.cpp` | the board's table columns, and where a click goes |
| `engine_toy/house_compute.py` (`phong_renderer`) | the faceplate and its circuit |
| `engine_toy/house_resident.py` (about line 440) | the Player Camera's lenses, apertures and focus stops |
| `nodus/module_library/source/tools/house/camera_rack.cpp` | finder and lens |
| `turing/examples/meowdoku/web/studio_live_shaders.js`, `studio_phong_preview_worker.js`; `nodus/tools/house_remote.py`, `.html` | the web live page |

**In `saved-scratch/fast-base-shader`, beside this page**

| File | What |
|---|---|
| `running-house-checklist.md` | what to look at in the house, how to read the numbers, what passes. **Use it** |
| `view.py`, `sheet.py` | draw one view of the house to a PNG; put several side by side |
| `build-raster-test.cmd` | builds the raster test alone in `F:\scratch\raster-test`, about 30 seconds |
| `check_faceplate.py` | makes the Phong machine and lists its controls, wiring and overlaps |
| `check_lens_table.py` | the Player Camera's lens table as a package would get it |
| `pictures/` | the three shaders, animal marks, lamp shadows, and the machine's front from the live house |
| `findings-history.md` | the lane's notes, round by round. History: where it differs from this page, this page is right |
| `fragment-to-compute-later.md` | the owner's idea for later. Not to be started unasked |

All five scripts were run today from this folder against the main folders and worked. They write to `F:\scratch` only.

Elsewhere in the workspace repository: `engine_toy/bulletin/continuations-2026-12-24/fast-base-shader.md`, an earlier
report with 42 numbered items. Its "not done" list is out of date; section 2 above replaces it. On the SpeakToMe site
(remembered): ticket `c17cbd2635054fef88ec9ed9af7b7962`, research case `b798af859d8d4673bea4524245912e78`.

---

## 4. How to work here

**Tests that are already built** (Git Bash; seconds each; exit code 0 is good):

```bash
cd /f/nogodsnomasters/studio-game/build-next/Release
./phong_auto_shader_test.exe      # "9 cases passed"
./phong_stuck_reader_test.exe     # ends "PASS a geometry wire that refuses packets ..."
./video_routing_test.exe
./camera_guidance_test.exe        # prints nothing when good
./house_use_test.exe              # prints nothing when good
```

**Gateway tests**, from `F:\nogodsnomasters\nodus`: `python -m pytest -q tests/test_house_remote_transport.py`
(all passed today).

**Draw one picture from the house's real package without a house.** It opens its own GL context and loads the card for a
few seconds, so not while people play:

```bash
./phong_raster_test.exe F:/nogodsnomasters/studio-game/lit-full-house/game out.f32 --view 16.54 4.5 -3.94 -1 0 0 60 1 0 1280 720 0
#                       package                                   output          eye            direction fov shader marks w h full-shadows
```

Shader 0 Studio, 1 Base, 2 Cartoon. The printed time **includes loading the house**, so it is not a frame time.
Studio's file holds light and needs a tone curve to be looked at; Base and Cartoon hold finished colours.
`saved-scratch/fast-base-shader/view.py` does both.

**Try a shader edit with no build:** copy the package folder to `F:\scratch`, edit the copy's `live_*.glsl`, run the test
on the copy. If it is right, make the edit in `spectral-analyzer/csrc/shaders/`.

**Building.** The coordinator builds `build-next`. To try a renderer change yourself, build the raster test alone:
`saved-scratch\fast-base-shader\build-raster-test.cmd <your nodus checkout>`, from a command prompt (without a folder it
takes the main one). About 30 seconds, prints `built`, reads `build-next\Release` and never writes there. Run
`F:\scratch\raster-test\phong_raster_test.exe` with `studio-game\build-next\Release` on the PATH.

**Time the shaders and check the live shadows** (new in `413e4dd`; 45 s with the card at 100%, which the house shares):

```bash
phong_raster_test.exe F:/nogodsnomasters/studio-game/lit-full-house/game none --live 1280 720 16.54 4.5 -3.94 -1 0 0
#                                                                                  w    h   eye            direction
```

Good: eight `ok` lines, six lines of times, exit code 0.

**Checking the faceplate** without a lay, in PowerShell:

```powershell
$env:PYTHONPATH="C:/dev/Powershell/engine_toy;C:/dev/Powershell/turing"; python -B check_faceplate.py
```

Good (today): 11 controls with the power switch, 10 connectors, 10 traces, version 2, and only `front_panel` and `wrapper`
overlapping a control. For your own checkouts put their folders in PYTHONPATH instead.

**What needs what**

| Change | Needs |
|---|---|
| `live_*.glsl` | a new package, then a lay or restart |
| `phong_raster.cpp`, `phong_board.cpp`, `camera_rack.cpp` | a build and a restart with the new rows; a new board column or port needs a lay |
| faceplate, lenses | the property export, then a lay |
| web page | merge in turing `main` and a gateway restart |

**Frame times from the running house:** start it with `NODUS_VIDEO_PROFILE=1`. `up.ps1` and `start-house.ps1` do not
set it. The log then has `[video profile]`, `[shader profile]`, `[light profile]` and, for Auto, `[video path] ... auto_base`.

---

## 5. What was learned

### Studio against Base, measured today

Test program, the running house's package, RTX 3060 (seen working at 100%), 4x anti-aliasing, 60 frames each, median
milliseconds, waiting for the card, the house running beside it.

| View | Studio, SHADOWS fast / full | Base, fast / full | Cartoon, fast / full |
|---|---|---|---|
| 1280x720, in front of the racks | 38 / 66 | 4.8 / 4.9 | 5.2 / 5.0 |
| 1920x1080, another place | 77 / 141 | 4.7 / 4.5 | 5.2 / 5.2 |

- Limits of this: no lens, no lamp list from the Camera board (so Studio may light more lamps than in the house), no
  other feed, two views only.
- Base costs the same at both sizes, so its time is not in filling the picture. More pixels or more anti-aliasing should
  cost little. That is a conclusion, not a test.

### The only frame times from a running house, all Studio (worked out today)

From two old logs in `studio-game/logs`, player's feed, Studio, 4x anti-aliasing, SHADOWS on FAST, RTX 3060. I do not
know the picture's size, where the player stood, or what else used the card.

| Log (12-25 morning) | Frames | Median | 10% / 90% | Lamps | Surfaces, median | Shadows, median |
|---|---|---|---|---|---|---|
| `full6-headless-err.log` | 1,665 | 26 ms | 16 / 67 ms | 11 | 10.8 ms | 8.5 ms |
| `full7-headless-err.log` | 3,923 | **50 ms** | 34 / 106 ms | 75 | 37.9 ms | 6.0 ms |

- In `full7` the median is far over the 33 ms line, so Auto would have gone to Base for most of that session.
- **None of these frames was drawn by Base.** No later log has timings.
- The surfaces are the large part, and they grow with the number of lamps. That is the part Base replaces by reading a
  ready-made block of lamp light.

### Other numbers (remembered unless marked)

- One picture *with loading*, GTX 1660 SUPER, 640x360: Base without lamp shadows 2267 ms, Base with 3653 ms, Studio with
  3043 ms. Not comparable as frame times.
- modal-worker, RTX 3060: a 2048x1024 Base panorama (six views and stitching) 0.31 s, a 4096x2048 one 1.17 s. Studio at
  4096x2048 2.2 to 2.9 s with kept shadows, 7.2 to 7.7 s without.
- Lamp shadows: 39 of 296 lamps, 234 small pictures, 6 to 10 ms each on the 1660. Live, three a frame.
- Web page, GTX 1660, 1280x720, with the picture read back: racks view, Base 84 ms, Cartoon 122 ms. Web numbers say
  nothing about the game.
- Which card draws: since nodus `c354de5` the house uses the RTX 3060. Older notes say GTX 1660 or the AMD chip.

### Dead ends

- Tuning the original shader, and any web-first plan: both refused by the owner.
- Running AUTO in the shell, or stepping the graph to ask for a time: forbidden. The frame time travels on a cable from
  the renderer's port 48 ("profile") to the panel chip.
- Auto without a least stay on Base: a heavy view cycled every 3 seconds. Hence the fifth number, 10 s.
- The time on port 48 waits for the card (`gl_.Finish()`), so it also counts waiting for other programs on the card.
- A copy of the whole live page's geometry twice in one browser tab closes the tab.

### Faults found and not fixed

1. **Faceplate legends are half hidden.** In the live house's photograph the bottoms of GPU MS, SHADOW MS, KTRI, HDR SEC,
   LIGHTS and FPS are covered by the display frames. Cause: `phong_renderer()` prints them at `y+.015`, 5 mm high; the
   frame reaches to `y+.013`. Also SHADOWS' "FULL" and SHADOW FILTER's "HARD" run together as "FULL HARD". (**checked today**)
2. In the same photograph five of the six displays are dark and FPS reads 0.00. I do not know whether that is the photo
   taking (it draws a second copy of the machine) or a dead display. Look at the real machine.
3. A click on the faceplate carries no direction, so PREVIEW EV and SHADOW FILTER, which do not wrap round, go up and
   stay at the top. By reading, 12-24; not checked again.
4. The video matrix's source knobs: a press sends 0 steps, which `video_switch.cpp` reads as no change. By reading.
5. Curved parts show a seam in the animal marks. Glass gets no ink lines. The pen's `uBoil` (redrawing the line a few
   times a second) is always 0. The cartoon's haze and sky are fixed daytime colours (`phong_raster.cpp:3577`, `:3686`).
6. Weak LEDs cast no shadow and tint what is near them. Base's ceilings stay lighter than Studio's; LAMP BOUNCE at 0
   should lower that.
7. `uShadowBias` .0005 for the live shaders is a guess (Studio .0015).
8. `texstack` colour layers were never traced; some surfaces may take their colour from a table Base does not read.

### GL without a graphics card

The main session found on Oracle: Mesa 25.2 with llvmpipe (GL on the processor), and Nodus has
`include/opengl_egl_context_owner.h`. No GL row was run there. Keep to core GL 4.30 and do not add Vulkan cables.
Turning the drawing into compute kernels is noted for later by the owner, "do not start unasked"
(`saved-scratch/fast-base-shader/fragment-to-compute-later.md`).

---

## 6. Next steps, in order

1. **See nodus `413e4dd` in the running house.** It is merged; ask the coordinator whether the house runs a build with it.
   Never looked at in the game: that the freeze is gone when the sun moves with Studio and SHADOWS on FULL; that Base's
   and Cartoon's lamp shadows are right after a door or furniture moves; that a photograph taken while someone plays no
   longer makes the picture stop; that the photographed thing casts its shadow in a photograph. The fault it ends: with SHADOWS on FULL,
   each time the sun moved, or a photograph was taken between two frames, Studio drew all 588 lamp shadow pictures again
   in one frame. Measured on the old code: 1.65 s for that frame. New code: none drawn, 67 ms, and the picture is
   byte for byte a fresh one. When a door or furniture moves they are still drawn, 150 ms after it stops, so **that
   freeze of 1.7 s remains with Studio and SHADOWS on FULL**. A changed mesh now also waits those 150 ms. A photo's
   subject now also counts as something that casts, which the kept photograph shadows did not notice before; that last
   point has no test of its own.
2. **Measure and look in the running house.** Ask the coordinator for a start with `NODUS_VIDEO_PROFILE=1` when nobody
   plays. Follow `saved-scratch/fast-base-shader/running-house-checklist.md`.
   Order of value: SHADER through its four positions; Auto tripping and returning; SHADOWS FULL under Base; LAMP BOUNCE;
   the cartoon outdoors with the finder open at 85 mm f/1.4; screens; wall projector; key lamps.
3. **Spread Studio's lamp shadows over several frames** after something moved, as Base already does (`live_lamp_shadows`,
   three pictures a frame), to end the freeze that remains. In `prepare_live_shadows` and the loop that sets
   `live_casting_`. Not asked for by the owner: propose it, do not just do it.
4. **Fix the faceplate legends** (fault 1): print the six labels at `y+.019`, and bring the end marks of the lower row
   closer to their knobs. Check that nothing overlaps, then it waits for the next property export and lay. Ask the
   coordinator whether a moved print is a new product version; the owner only decided that for the changed controls.
5. **The view the owner should tune.** After step 2, one sheet of the same view in the three shaders from the running
   house, and at most three questions.
6. **Screens on the cheapest shader:** in `live_screens`, use `live_screen_copy` for pictures that are ready to show and not
   under a lens, or remove that file from the lists in `studio_phong_shaders.py` and `render_package_archive.h`.
7. The small cartoon faults (5 above), then faults 3 and 4, which belong to the machines' click path.
8. Only if the owner asks: fill-and-sun as one setting; GL on the processor; a weak card.

**Ray tracing from the camera** is for later, in the owner's words. It would attach where the finder is open,
`looking()` in `camera_rack.cpp`. Nothing is built for it.

---

## 7. Waiting on the owner

| Question | My recommendation |
|---|---|
| May the house be restarted once with timing switched on, and the shaders switched while nobody plays? | Yes. Restarts are fine by the owner in general, but this changes what players see for some minutes |
| Should the ordinary walking view have lens blur all the time ("full time studio")? | Not yet: measure first. It costs time in every frame |
| Should a small aperture darken the finder's picture? Today brightness is held | Keep it held |
| Add the 500 mm f/8 mirror lens to the finder? | Yes at the next lens change; the product already exists |
| Is Auto to be the starting position one day? | Only after step 2 shows it works. Today every lane starts on Studio, by the main session's condition |

**Approved for this lane already:** the table in section 1; editing the web live page to stop the sun-shadow redraw; the
finder work. **Must be asked again:** any push, any merge, any lay, any Turing compile, any restart, deleting anything,
any other change to the public page.

## 8. Still running

Nothing from this lane: no process, test, remote job, browser tab or preview server. On disk, to be deleted with the
owner's OK: `F:\scratch\fast-base-shader`, `F:\scratch\raster-test` and `F:\scratch\shader-views` (test builds and one
picture, all made again by the scripts above). The house and its gateway are the coordinator's.

## 9. First message

> You take over the lane "fast-base-shader" from a Claude session. The project folder is `C:\dev\Powershell`. Read, in
> this order: `AGENTS.md`; `engine_toy/bulletin/crossover-to-codex-2026-12-25/00-coordinator.md`; and
> `engine_toy/bulletin/crossover-to-codex-2026-12-25/fast-base-shader.md`, which is your document.
>
> Your task: the game's fast shader ("Base"), its cartoon sister, and the switch that goes to Base when a live player's
> frames get slow. It is all merged; ask whether the running house has nodus commit `413e4dd` yet. In a test program
> Base takes about 5 ms a frame where Studio takes 38 to 141. Nobody has used the switch in the running house.
>
> Start with section 6: steps 1 and 2, the look in the running house, which needs the
> owner's yes to a restart with timing on. Before you change code, open the branch `codex/fast-base-shader` as the
> coordinator's page says; it starts from the default branch, which holds everything. Do not build in `build-next`, push,
> merge into a default branch, lay, restart the house or delete anything without asking. The game's own shader is what
> counts, not the web page. Report in plain words what is measured, built, or only proposed.
