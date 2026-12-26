# modal-worker: crossover to Codex (2026-12-25, last edit 21:35)

Read `00-coordinator.md` first. This lane holds two things: **Nodus on Modal** (a rented Linux container that joins the
house as a worker) and **the path maps and panoramas** (where people walk in the house, and a picture from each place).

**In short.** All code of this lane is on the default branch of nodus. The lane is yours: nobody else works on it any more. The Modal
worker has been built, joined and tested, and nothing of it runs now. The house makes its own path map and takes its own panoramas, but **nothing shows those panoramas to anyone yet**.
The next piece is the viewer, and the owner asked to talk through its data structure and its tween before it is built:
section 7 is written for that talk.

Marks used below: **[today]** checked on 2026-12-25 between 19:25 and 20:00, while the house
still ran; it has been switched off since. **[24th]** ran on 2026-12-24, from notes
and logs, not repeated. **[estimate]** worked out, not measured.

Words: a *link* joins two Nodus instances. The *broker* is the meeting place on UDP 47710 where two ends find each other.
A *rendezvous* is a one-meeting pass the broker's key can issue, good for at most five minutes. A *law* is a compiled piece
of maths; a *law order* asks a worker to run one. A *place* is a point on the floor from which a panorama is taken.

---

## 1. The task

### The brief (main session, 2026-12-24 10:50 local)

> Bring Modal in as a third Nodus instance, the way Oracle was brought in: a Linux container on Modal that builds Nodus,
> runs a Nodus worker (`frontend_shell`), and joins the home house over a Nodus link, so it shows as its own sphere on the
> graph page and can take work. CPU first, then a GPU container.

> Done looks like: the Modal app file committed on your branch; a statement, with the command and its output, of each thing
> that actually ran on Modal [...]; what did not work and why; what the main session must change on the house side, if
> anything; and what was spent.

The whole brief and every later message, word for word and dated in UTC: `saved-scratch/modal-worker/notes/brief-and-messages.txt`.

### The owner's words about Modal

- "while you keep working on evening let's start bringing in modal" (24th)
- "for an end goal let's get modal, oracle, and my computer running the tensor library and workers, where we'll examine our
  rendering stack and identify steps we can reproduce in cpu kernels to run as gpu support" (24th)
- "modal will get gpu and cpu workers oracle cpu only" (24th). *GPU half stopped later, see below.*
- "once we get to using modal we can get to remote GPU systems as building on the system we're building now" (24th)
- "be sure we get the mutual observation permissions so i can see modal when it's connected" (24th, 11:07)
- "i do not in any way want the link tailored to the game, linking is strictly to be clean base level nodus" (24th)
- "let's tell the modal to maybe benchmark some graphics work there if it can get the tensor library gpu worker exploring
  what modal has to offer, ideally by doing what I have asked for a few times, which is cranking the pather out on the map
  until it has a full diffused image of node intermediaries, so it can quantize locations for fast travel through an index of
  panoramic images" (24th, 20:51). *The Modal half is replaced: Modal has no graphics, and the main session then said "spend
  nothing more on Modal GPUs" (21:46).*
- Passed on by the main session, 25th 12:36: the owner does not want Modal spent on panoramas each time the house changes.
  **No panorama or path run on Modal unless the owner asks.**

### The owner's words about the maps and panoramas (24th, local time)

- 21:00 "I think this is fine if we can just.... can you make a shader chain into fragment shaders that dump to a buffer?"
- 21:02 "time the existing chain on this PC's GPU, make a note to make a fragment to compute conversion means later"
- 21:04 "can you show me the pather's points before you run panoramas"
- 21:10 "okay looks like the pather is a point by point we need to convert it into a natural movement pline"
- 21:12 "also the pather uh can sometimes be asked to go in front of or behind objects I think, so, we may want to make sure
  the pather exhaustion because it was so cheap runs on all objects too so they can be examined, and uh, so then we'll also be
  making these splines we'll have to splat and then we'll want to smooth and look at it I think"
- 21:18 "legitimately beautiful, you could unironically call that the fung sue"
- 21:21 "let's approach the question this way. , we use nonlinear spacing from density to give rougher position in more
  esoteric places, and then, we ask how much space will be needed to encode 4k video that many frames long, you see, then we
  make the viewer get to nearest key and then frame or otherwise quickly assemble the video frames for replay at live speed"
- 21:29 **"when we have a patch to try we should discuss the best data structure and whether we're going to tween"**
- 21:31 **"we are trying to make this a shader free mode, the panoramic presentation, so the tweening would be best done in
  abstract tensor maybe so we can compile it to web assembly and llvm"**
- 21:55 "is there a size we can make the complete collection of points for in under an hour"
- 21:59 "Yes, add and build"
- 22:00 "try to work in nodus, you know, it would be ideal if this wasn't a python program you're making"
- 22:02 "was this a general fault in our phong code that can be fixed and make the live runs faster too?"
- 22:15 "how long would base mode low res take", then 22:19 "yes, base, what machine work needs to be done to get it in house?
  can you get that done?" *This settled 2048x1024 in base mode, replacing 4K for the first set.*
- 23:30 "we need in the house to have all our ducks in a row to issue a saturating pather job, and if i could ask you could you
  make another but fully canvas every destination possible outside, i noticed there were some space filling fanning patterns or
  grid sampling, i want to have the pather able to be fed a laundry list of locations and make the images we made before, i liked
  how they looked and would love to see a full set with greater density, with the range normalized, i want us to just have fun for
  a second before i even finish my thought and run the pather to all map nodes, object fronts and backs, and all points in a dense
  grid"
- 23:35 "try not to make something that will be out of date if the other code changes, i mean i guess unless it's the only way to
  run it fast enough but i thought maybe we could do it as nodus writing work then fuse"

The owner said at 23:30 that their thought was not finished. It still is not.

### Done looks like

- Modal: a worker that can be started by one command, comes back by itself after a house restart, and has run an order the
  house itself sent. The first is done, the other two are not.
- Maps: every house start leaves a current map, its places and their panoramas (done), and a person can move through them in
  the browser without a shader (not started).

---

## 2. State

| Part | State | How far | Where |
|---|---|---|---|
| Modal app: image, tests, join, one-row build | done | merged; ran on Modal [24th] | nodus `tools/modal/nodus_worker.py` |
| Nodus builds on x86-64 Linux; link and kit tests there | done | `link_udp_test`, `link_canvas_test`, `link_hub_test`, `kit_test`: 0 failures on Modal [24th], at `2bf3a9e`. Not repeated on anything newer | same |
| CPU worker joined to the house, seen on both graph pages | done | 20:01 to 20:55 [24th] | |
| House and worker see each other | done | worker held "Home" with 101 canvases, 1,009 tables; house listed Modal [24th] | |
| Two workers at once | done | `Modal2` beside `Modal` and Oracle for 50 s [24th] | |
| GPU worker | stopped by decision | joined once, computed nothing. Modal gives CUDA only: no Vulkan, no OpenGL on this plan | section 5 |
| Compiled law on Modal | done outside the house | `light_sum` (id 1001): 660 orders, every answer compared with this PC, 0 wrong [24th] | |
| Redial after the home end goes away | half | proven against a stand-in home end (linked again in 9.8 s) and in `link_hub_test`. **Never across a real house restart** | 6.1 |
| An order sent by the house itself | **not done** | nothing in the house is cabled to a Modal cable [today] | 6.2 |
| A row or kit sent to Modal | **not done** | the rows cable linked; nothing was sent | 6.2 |
| Tensor library rows on Modal | half | the six rows build there, none was run. A Python row does not build there | notes, evening |
| Renewing a UDP link with a fresh rendezvous | done | merged; base link code, tested | nodus `c5d19ce` |
| Rendering steps moved from GPU to CPU kernels | **not started** in this lane | the end goal; `light_sum` is the only one compiled | |
| Path maps, everywhere to everywhere | done | runs in the live house [today] | nodus `fd3f7ae`, then `fcdefc9` |
| Places spaced by how much is walked | done | runs in the live house [today] | nodus `fcdefc9` (`path_places`) |
| Panoramas at 2048x1024, base mode, by the house | done | 340 of 340 kept [today] | nodus `431b9af`, `fcdefc9`, `20d56b8` |
| Kept lamp shadows for full-quality panoramas | done | merged; 4096x2048 from 7.2-7.7 s to 2.2-2.9 s, byte-identical [24th] | nodus `4abd546`, `bfd4c12` |
| Feeding the pather a list of places | half | works in tests; never used in a live house | 4.3 |
| Places joined into video; viewer; tween | **not started** | held for the talk with the owner | 7 |
| Natural movement lines in the house's own map | done | the flood row bends each route before it is added | `house/path_work.h` |
| Fragment to compute conversion | later, by the owner's word | noted only | `notes/fragment-to-compute-later.md` |
| Live view redraws all lamp shadows when only the sun moves | **not done** | read in the code on the 24th, not measured; others have changed the file since | belongs with fast-base-shader |

Commits `fcdefc9`, `aa0ccf9`, `20d56b8` and `03da3ed` are the main session's, built on mine.

---

## 3. Where things are

- **Repository** nodus. Everything is on its default branch, `nogodsnomasters`, on GitHub (`2ae06be` at 21:25 and later).
- **Your own branch:** `checkout_open` nodus `codex/modal-worker`. It fetches GitHub's default branch and starts there, so there is
  nothing to merge. To be sure: `git merge-base --is-ancestor fd3f7ae HEAD && echo ok` in the new folder must print `ok`.
- Do not start from the *local* branch `nogodsnomasters` in `F:\nogodsnomasters\nodus`: at 21:25 it was still at `d50c749` of the 24th,
  without this work.
- **Modal app:** `nodus/tools/modal/nodus_worker.py`. Its opening comment is the manual.
- **Path rows** (`nodus/module_library/source/tools/`): `path_orders.cpp`, `path_flood.cpp`, `path_sum.cpp`, `path_places.cpp`,
  `path_picture.cpp`; shared code `house/path_work.h`, settings `house/path_job.h`, a place's record `house/map_places.h`.
  Panoramas: `panorama_places.cpp`, `house/panorama_places.h`; drawing `house/phong_raster.cpp` (`capture_base_panorama`);
  saving `vcr_capture.cpp`. Laid by `tools/house_build/build_walk.cpp` (about line 654) and `build_compute.cpp` (about 1472).
- **What the house made** (`F:\nogodsnomasters\studio-game\actor-house\`):
  - `paths\walks-<job>-<floor height in cm>.bmp`: the drawn maps, five a job.
  - `vcr\places\place-<number>\`: `panorama.webp` (the picture), `panorama.json` (room, eye, size, sky), `panorama.pose`.
- **Saved beside this file**, all in `saved-scratch\modal-worker\` (start with its `README.md`):
  - `scripts\join-modal-worker.sh`: the join command. **Syntax checked only.** `scripts\watch.py`: prints each change in which
    instances the house lists. The other scripts there are a record of what ran on the 24th.
  - `notes\`: the notes of the 24th, and the brief. `laws\`: the compiled law for x86-64 Linux.
  - `pather-map\`: `README.md` with all measurements of the trial, its scripts and place lists, and the pictures. **The full set the
    owner liked** is `saturated\*.webp` with `full-house.webp` and `full-site.webp`.
  - `measurements\`: today's checks and the 24 trial panoramas they use. `compiling\`: compiling single tests outside the build tree.

---

## 4. How to work here

### 4.1 The Modal worker, end to end

**What it is.** `modal run` builds an image if the commit is new, runs one function, and stops. Nothing is deployed.

- *Image:* Ubuntu 24.04, the packages of `tools/build_service/provision_linux.sh`, the vcpkg libraries, a clone of the
  checkout's **HEAD** (never uncommitted files), then the Nodus build without Torch. The first image took about 25 minutes. A new
  Nodus commit repeats only the last step, about 4 minutes. `vcpkg.json`, the provision script and the app are unchanged since the
  last image I made (`cf54ba8`) [today], so the next one should be of the short kind if Modal still keeps the layers.
- *Volumes:* none. *Queues:* one that exists only while `join` runs. *Secrets:* none of ours. The one secret on the account,
  `speaktome-front`, belongs to the older web front.
- *What of ours is on Modal:* the image layers hold the Nodus source, the built libraries, and `light_sum.so`. The house package
  was never uploaded, and must not be.
- *Tunnels:* none needed. The container and the house meet at the broker, `stichka.duckdns.org:47710`, and then talk directly over
  UDP. That works from Modal [24th].
- *Keys, by place only:* the Modal login is `C:\Users\alber\.modal.toml`. The broker's key is
  `C:\Users\alber\.nodus\links\work.key`. **That key opens links under every name, Oracle's included, and never leaves this PC.**
  `join` reads it here and sends the container one rendezvous at a time.
- *How it comes back:* when its link closes, the worker asks for the next rendezvous through the queue, and `join` issues it. So
  **a worker lives only as long as its `join` command runs on this PC**, and at most an hour (the function's own limit).
- *The house's side* is already in `studio-game/tools-2026-12-22/start-house.ps1`: links `modal` and `modal2`, each with a rows
  cable and a law cable. Both ends share their graphs.

**Start one (costs money: ask the owner first).** The house must be running. No Modal client is installed in a lasting place, so the
first two lines make one. Git Bash:

```bash
python -m venv F:/scratch/modal/venv                                        # once
F:/scratch/modal/venv/Scripts/python.exe -m pip install modal==1.7.1        # once; a download, so ask
bash F:/nogodsnomasters/engine_toy/bulletin/crossover-to-codex-2026-12-25/saved-scratch/modal-worker/scripts/join-modal-worker.sh 900 --jobs-cable modalwork
```

Good output: `join exit 0`, and in the log `cables: {"home": true, "rows": true, ...}` and
`sees: [{"name": "Home", ... "tables": <about 1000>}]`. Meanwhile the house lists `Modal` under `peers` in
`http://127.0.0.1:8767/api/graph` (`python watch.py listed 600`). Before starting, make sure of two things:

1. The broker runs: `netstat -ano -p udp | grep 47710`. It was off at 21:25. Start it as `00-coordinator.md`, section 5, says.
2. The worker is built from the same Nodus commit as the house (`NODUS=<checkout folder>` before the command picks the checkout), or one whose link records are the same. The batch slot changed
   width on the 24th, and the two sides must agree.

**Tests there:** `modal run F:/nogodsnomasters/nodus/tools/modal/nodus_worker.py::tests --turing-root F:/nogodsnomasters/turing`.
About 2.5 minutes after the image is built.

**Cost.** The worker takes 2 cores and 4 GiB: about 13 cents an hour [estimate, from prices read on the 24th]. An image for a new
commit is about 4 cents more [estimate].

**Spent in all:** $0.77 over 27 `nodus-worker` runs, all on the 24th: $0.46 in the morning, $0.04 in the afternoon, $0.27 in the
evening. That is Modal's own report [today]. Nothing on the 25th.

**Be sure nothing is running:**

```bash
F:/scratch/modal/venv/Scripts/modal.exe container list --json      # must print []
F:/scratch/modal/venv/Scripts/modal.exe app list --json            # only the two older apps, "tasks": "0"
F:/scratch/modal/venv/Scripts/modal.exe billing report --for today
```

At 19:26 today: no containers, no volumes, no queues. The two deployed apps are older and not this lane's:
`speaktome-modal-front` ($0.14 this month) and `nodus-subordinate-test` ($0). The main session decided to leave them.

### 4.2 Building and testing the rows

The coordinator owns the build tree (`tools/build-core.sh`). Built tests are in `F:\nogodsnomasters\studio-game\build-next\Release`:

| Test | Good output | Takes | Last run |
|---|---|---|---|
| `path_work_test.exe` | `path work ok`, exit 0 | 1 s | [today], built 13:22 |
| `pather_test.exe` | exit 0 | under 1 s | [today], built 13:23 |
| `panorama_places_test.exe`, `remote_session_test.exe`, `vcr_capture_test.exe` | exit 0 | seconds | [24th] |
| `phong_raster_test.exe F:/nogodsnomasters/studio-game/lit-lab-house/game x --panoramas 1024` | exit 0; needs the graphics card | 1 min | [24th] |

Set `TEMP` and `TMP` to a folder on F: first. The programs need the DLLs beside them, so run them from where they are.

### 4.3 The path map in the house

- **It runs by itself.** At start, if the kept result is not of this map, everywhere is walked once. No command.
- **To walk your own list**, put `paths.txt` in `actor-house\paths\` and restart the house. A `job` line, then places. The number
  must be new, because a job whose pictures exist is not walked again:

  ```text
  job 1 0.25 nodes objects grid
  place 12.5 3.0 -4.2
  ```

  `place` is x, floor height, z in metres. Leave off `nodes objects grid` to walk only your places. `0.25` is the grid in metres.
  Never tried in a live house.
- **What it says** in `studio-game\logs\<label>-headless-err.log`:
  `grep -a "^\[path\|^\[panorama places" <log>`

---

## 5. What was learned

*"I" in this section is the Claude session that did the work.*

### 5.1 The maps, and the owner's method

1. **Exhaust the pather.** Walk from every map node, the front and back of every object, and every point of a 25 cm grid.
2. **Make each route a natural line.** The pather answers point by point; the route is bent as smoothly as the walls allow and
   kept 15 cm off them.
3. **Splat and smooth.** Add up metres walked in each cell. Every start counts the same. Brightness is evened out floor by floor,
   mostly by rank.
4. **Look at it** before rendering anything.
5. **Quantize by density.** Places stand close together where the walking is dense and further apart where it is not.
6. **Take a panorama at each place**, by the house itself.

| Map | Walks | Starts | Length | Places | Time |
|---|---|---|---|---|---|
| Stand-alone program, garage house, 25 cm [24th] | 2,551,076 | 1,426 | 45,226 km | | 216 s, 14 threads |
| The rows, same house, outside it [24th] | 2,342,114 | 1,285 | 41,788 km | | 196 s, 12 threads |
| The house itself, first time (main session) | 2,450,478 | | | 389 | 209 s, 6 threads |
| **The house now, `lit-full-house`** [today] | **2,719,153** | **1,500** | **49,323 km** | **340** in 41 rooms | not read |

In the map of today 66,199 pairs have no way between them and no order failed. Before the rows, a Python trial gave 1,051 places
at 0.5 to 4 m. The house's row uses 1 to 3 m and widens both until no more than 400 places are left.

### 5.2 What the live house used, and what was laid but idle [today]

Measured at about 19:45 in the running house: label `full19`, canvas `studio-house-full-native.canvas`, up since 18:12. The house was laid
again at 20:13 (`full22`) and is switched off now. That last run is complete too, by its log: job
`15529132903769174077`, 339 places in 41 rooms, 339 pictures taken, the 339 of the map before it gone. Nothing shows them either.

**Working and current**

- The map: job `3044397916104166565`, five floors drawn at 17:50. The next start walked it once more, with the
  same numbers; the one after that (18:12) had it saved and did not walk.
- The places: 340 in 41 rooms. Nearest neighbour in the same room: 2.1 m in the middle case, 1.6 m at least, 6.2 m at most.
- The panoramas: 340 of 340, all 2048x1024, 60.5 MB. 339 of them were taken in 4 minutes 3 seconds (18:05:57 to 18:10:00). A set
  cut short by a restart went on where it was.

**Made, but nothing uses it**

- **The panoramas and the place list.** No page, row or program reads `vcr\places`, except the row that takes them.
- **The drawn maps.** Files only. No page shows them.

**Laid, but idle**

| What | Tables | Load over 3,225 s |
|---|---|---|
| Links `modal`, `modalrows`, `modalwork`, `modal2`, `modal2rows`, `modal2work`: nobody at the other end | 36 | 42.3 s, about 1.3% of one core |
| Path orders, flood, sum, places, picture: finished, but still visited about 200 times a second | 5 | 26.8 s, about 0.8% |
| `Places` in the recorder: finished | 1 | 3.9 s |
| Oracle's law cable `work` and rows cable `rowwork`: only the link's own tables are on them, and the report lists no kit or copy | 12 | not added up |
| The `path_job` and `path_places` inputs, and the list file: never used | | |

### 5.3 Faults and limits found, not fixed

- **It is night in the panoramas.** They are taken at the house's own time and the live view's exposure, so today's outdoor ones are
  nearly black ground under a dark blue sky (I looked at eight; the middle brightness of all 340 is 27 of 255). For the owner.
- **Any change to the map makes everything again.** The job number is a hash of the whole saved map. Three houses today (16:37, 16:57,
  17:50) had the same 2,719,153 walks and 340 places but three numbers, so all 340 pictures were dropped and taken three times.
  Dropping is right if a room looks different, wasteful if not.
- **Old drawn maps are never removed.** Seven jobs, 35 files, 35 MB today; 5 MB more with each new map.
- A place stands where the floor is walked most, not where the view is best. Some look straight at a wall or a closed door.
- A fused group with no cable in or out never runs, and gives no error. The path rows have cables.
- `nodus_headless_close_link` says that a link opened again by the same name starts its stopped tables. `link_table` does not do so.
- A Python row does not build on a worker: CMake "cannot determine link language".
- My stand-alone program found 1,426 starts where the rows found 1,285. The rows join places within 20 cm and use the pather's own
  stair rule. I did not check that this explains every room.

### 5.4 Dead ends

- **Modal GPUs for our rendering.** `vulkaninfo` and `eglinfo` show only a processor renderer; Modal says graphics needs an
  Enterprise plan. CUDA works, but Nodus has no CUDA row, and CUDA has no triangle drawing. Do not write a stand-in.
- **`light_sum` is not worth sending to Modal.** 4.4 ms here, 10 to 20 ms there, and 93 ms for the round trip.
- **A cross-fade between neighbouring panoramas does not work**: see 7.2.
- **Python programs for this.** The owner asked for Nodus. The saved scripts are a record of the trial, not a base.

---

## 6. Next steps, in order

Do 6.3 first if the owner has time to talk: it is what they are waiting for. 6.1 and 6.2 cost money and need a yes.

### 6.1 The redial across a real house restart (about 5 to 10 cents, ask first)

Why it was never made: on the 24th the worker's time ended at 20:55 and the house restarted at 20:58.

1. The house and the broker run. Pick a restart the coordinator is about to make anyway.
2. At least 10 minutes before it (15 if the commit is new), start `join-modal-worker.sh 2400`.
3. Run `python watch.py listed 900`: `Modal` appears. Note the time.
4. The coordinator restarts the house. Run `python watch.py gone 300`, then `python watch.py listed 900`.
5. **Pass:** `Modal` is listed again without anyone touching the worker, and the join log says
   `the link closed; its next rendezvous was issued`. Note the seconds between the house's first page and the listing.
6. **Fail:** read the worker's part of the join log for `link_renew`. Code: `renew` in
   `module_library/source/tools/nodus_link_endpoint.h`, `nodus_headless_renew_link_udp_dialer` in
   `src/headless/nodus_headless_abi.cpp`, and `_work` in the app. If the house comes back as another Nodus version, the worker
   has to be made new; that is not a fault of the redial.
7. End with the three "nothing is running" commands.

### 6.2 An order from the house itself

Today no table of the house sends anything to `modalwork` or `modalrows`, and no house code names law 1001. Two ways:

- **(a) A rows order, which I recommend.** `work_shift.cpp` already hands part of a table's work to a worker as source, checks the
  first answers against its own, and does the work itself if none comes. It needs no law library. Lay one on a quiet table with C++
  rows and cable its `orders` and `results` to `modalrows` with `nodus_headless_cross_cable`. This is a change to the live house, so
  the coordinator lays it. Check: its `state` output, and equal answers.
- **(b) A law order over `modalwork`.** Needs a law the house really runs, compiled for `linux-amd64`. That is a Turing compile and
  so needs the owner's yes. `python examples/nodus_laws/build.py <law> --id <n> --target linux-amd64`, run in `turing`.

Neither makes the house faster at 93 ms a round trip. The point is to prove the road for heavier work. Say so to the owner before
spending on it.

### 6.3 The viewer: the talk, then a small trial

Section 7. Build nothing before the owner has chosen.

### 6.4 Small things that need no decision

- Let the path tables look less often once they are done. They run on a clock of their own, 200 looks a second, on purpose, so that no
  tick of the game waits for them (`build_walk.cpp`, line 663). Slower when idle is enough; do not put them back on the tick.
- Remove the drawn maps of older jobs when a new set is complete (`path_picture.cpp`). `panorama_places.cpp` does the same for its
  pictures; follow it.

### 6.5 Later

Full-quality 4K set (about 45 minutes for 1,051 places, less for 340) if the owner still wants it; fragment to compute; more laws as
CPU kernels.

---

## 7. For the talk with the owner: data structure and tween

### 7.1 What is settled

Without a shader. The tween, if there is one, is one AbstractTensor law compiled for the browser (WebAssembly) and for native code
(LLVM), so both do the same. Places spaced by walking. 2048x1024 for now. The house takes the pictures.

**Already there:** the page's panorama viewer, `nodus/tools/house_panorama.js`, already draws without a shader: plain JavaScript on a
2D canvas, with lenses and looking around. It shows one picture at a time and knows nothing of places. Building on it saves work.
The compile roads exist too: `turing/examples/meowdoku/graph_wasm.py` (browser) and `turing/examples/nodus_laws/build.py` (native).

### 7.2 Numbers

**Size** of the 340 real panoramas, ordered room by room, always the nearest one next [today, on this PC's processor]:

| Form | Whole set | A picture |
|---|---|---|
| As kept now, lossless WebP | 60.5 MB | 178 kB |
| x264, every frame a key | 15.4 MB | 45 kB |
| x265, every frame a key | 9.2 MB | 27 kB |
| x264, a key every 8 | 9.0 MB | 26 kB |
| x265, a key every 8 | 4.7 MB | 14 kB |

Size is not the problem. With every frame a key, any place opens directly, and it costs only a few megabytes more.

**Cross-fade** [today, from the trial's 24 panoramas]. The real middle picture against a blend of its two neighbours: 13.8 dB
indoors with 1.7 m between the neighbours, 13.5 dB in the garden with 4.7 m. Simply showing the nearer neighbour gives 13.2 and
13.7 dB. So fading adds nothing, and looks like two ghosts. Places in the house are about 2.1 m apart, which is no easier.

### 7.3 Three choices

**Choice 1. Stations.** One video file with every frame a key, plus an index: for each place its frame, room, eye and neighbours.
The viewer jumps to the nearest place, perhaps with a very short dissolve.
- For: works with the pictures that exist now. Small. No law, no compile.
- Against: it is hopping, not walking.

**Choice 2. Stations with depth, and a computed tween.** Choice 1, plus for every place a second, smaller picture that says how far
away each point is. The law takes the two nearest places, moves their points to where the eye is, and mixes them, trusting the nearer
one more and filling what one could not see from the other.
- For: smooth movement to any point, also off the lines. One law for browser and native, as the owner described. The set stays small
  and is still taken in about 4 minutes.
- Against: the renderer has to give out its depth, which it has but does not save. Glass, mirrors and edges will show faults. The
  speed in WebAssembly is unknown.

**Choice 3. Walk films.** Render the true pictures along the natural lines between neighbouring places, and play them. No tween.
- For: every frame is right, glass included. The player is simple. Closest to "4k video that many frames long".
- Against: only along the lines. One frame every 25 cm is about 5,700 frames: roughly 70 minutes of rendering and 150 to 260 MB for
  each new map [estimate: 340 places, two lines each, 2.1 m, at today's speed and sizes]. Maps change several times on a working day.

### 7.4 What I recommend

**Choice 2, built so that Choice 1 is its first step.** The file and the index are the same for both, so nothing is thrown away if the
tween disappoints. Choice 3 then remains for a few chosen walks.

- **File:** one all-key video of the panoramas, neighbours next to each other, one of the depths, one index. Not 340 folders: the browser would
  make 340 requests, and the order holds the neighbours together.
- **Index**, one record a place: number, room, eye, frame, and its neighbours with the distance. The neighbours should come from
  the pather, so that the viewer never walks through a wall.
- **Law:** for each pixel of the view, look backwards along the ray a fixed number of times (about 6) until the depth agrees, in each
  of the two pictures, then mix. Fixed counts and look-ups only: nothing is scattered, which suits both compile targets.
- **Watch for:** the law depends on look-ups into a table ("gather"). An older fault is on record where the C lane shaped a gather
  wrongly, so use the LLVM lane and compare with plain Python first.

**First trial, before any compile:**

1. In a test program, not the house: `capture_base_panorama` in `phong_raster.cpp` also reads back depth and turns it into distance
   along the ray.
2. Render 12 neighbouring places in two rooms and the garden, and the true pictures halfway between.
3. Run the law as plain AbstractTensor Python on those.
4. Show the owner true, tweened and cross-faded side by side. In numbers, it must clearly beat 13.8 dB. The owner's eye decides.
5. Only then: ask for the Turing compiles (browser and native), and for the depth to be saved in the house.

### 7.5 Questions for the owner, one at a time

1. Hop between places, move smoothly by a computed tween, or play finished walk films? *I recommend the tween, with hopping first.*
2. Should the set be taken at a chosen hour and exposure rather than whatever time it is in the house? *I recommend a fixed daytime
   set. Tonight's outdoor pictures are nearly black.*
3. Are 340 places about 2 m apart enough? *I recommend keeping them until the tween has been tried; closer places make it easier.*

---

## 8. Waiting on the owner

**Open:** the three questions above; whether to spend on 6.1 and 6.2; and the thought about the maps they had not finished on the
24th, for which I had asked "what did you want to do with them next?".

**Approved, and used up.** Do not carry these over: a CPU worker for up to an hour, no GPU (24th); one Turing compile of `light_sum`
for `linux-amd64` (24th); "Yes, add and build" for the kept shadows (24th); "yes, base" for the first set at 2048x1024 (24th).

**Always ask first:** any GPU run on Modal; anything over about a dollar; leaving anything running; any key of this PC on Modal;
uploading the house package; panorama or path runs on Modal; a Turing compile; a push.

---

## 9. Still running

**Final check, 2026-12-25 20:38 local:** nothing uncommitted; no process of this lane on this PC; on Modal no containers, both older apps
at 0 tasks, and no cost for the current UTC day (the 26th).

At 21:27 the house and the broker on UDP 47710 were off too. Nothing has to be stopped before you start.

---

## 10. First message

> You take over the lane "modal-worker" from a Claude session. It covers Nodus on Modal, and the house's path maps and panoramas.
> Read `engine_toy/bulletin/crossover-to-codex-2026-12-25/00-coordinator.md`, then `modal-worker.md` beside it, then `AGENTS.md`.
> Change nothing and start nothing on Modal while you read. The lane is yours alone, and all its code is on the default branch. When you
> have something to write, `checkout_open` nodus with the new branch `codex/modal-worker`: it starts from the default branch, and
> nothing has to be merged into it.
> The house may be switched off; leave it so. Check, read only, that its last run had a complete set of places (`grep -a "^\[path\|^\[panorama places"` in its
> newest `studio-game/logs/*-headless-err.log`) and that `modal container list` is empty, if a Modal client is installed.
> Report in a few lines. After that, start the talk in section 7 with me: ask me question 1 of section 7.5 first, on its own, and
> build nothing of the viewer or the tween until I have answered. Ask me before anything that costs money, compiles with Turing,
> uploads, or pushes.
