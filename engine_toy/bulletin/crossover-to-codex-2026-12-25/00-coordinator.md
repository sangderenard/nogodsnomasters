# Coordinator's report: Codex takes over every lane (2026-12-25)

Written by the main Claude session ("operator-claude") for the Codex conversation that takes its place. Read this whole
page first. Then read your lane's document beside it. It is kept current until the changeover; section 9 says what was
true at the last edit.

The owner's order, word for word (2026-12-25): "codex is going to take over all lanes with continuation documents from
all sub agents and a coordinator's report from you with instructions to create a conversation tree matching this one and
carrying on where it left off."

---

## 1. What this project is, in one minute

- `C:\dev\Powershell` is a link to `F:\nogodsnomasters`; they are the same files. Use `C:\dev\Powershell` as the project
  folder: Codex already trusts it, and the build tree and the saved house name it. No scratch files and no checkouts on
  the real C: drive; scratch goes to `F:\scratch`.
- **Nodus** (`nodus/`, C++) is a program that runs graphs. A graph is a *canvas* of *tables*; a table is a stack of
  *rows* (small compiled tools); *cables* are queues between them.
- **The house** is a live game world that is itself one Nodus graph of about 1,060 tables. It runs on this PC and is
  public at https://stichka.duckdns.org:8766/marble-studio/ (play) and `/marble-studio/graph` (its own graph, drawn live).
  **People may be playing on it.**
- **Turing** (`turing/`, Python) is the compiler that turns Python laws into native code, and also holds the SpeakToMe
  web service (`examples/meowdoku`).
- **engine_toy/** holds the machines, rooms and physics the house is made from. **studio-game/** holds packages, saved
  houses, logs and start scripts, and is not in Git.
- The rules of the workspace are `AGENTS.md` at its root and `speaktome/AGENTS.md`. Read the root one in full; its first
  section (never drive the graph as a subroutine) is absolute.

## 2. The conversation tree to make

This is the tree as it stands. Make the same one, with the same names, one conversation per line:

```text
coordinator                    (this page; replaces the main session)
├── grounds-power-dyno         House: rooms, soil, power, dyno, inventory, studio stands
├── gnn-timing                 Timing tuner from first principles
│   └── eigen-base-math        Nodus's base math on Eigen
├── compiler-row-gaps          Turing compiler: objects, bytes, dicts for rows
├── chip-rows-turing           Python rows as cached native builds (waits on compiler-row-gaps)
├── modal-worker               Nodus on Modal; path maps and panoramas
├── tensor-levels              Quality levels workers can strip under stress
├── fast-base-shader           The fast live shader, cartoon ink, faceplate
├── python-callout-link        Static linking study (finished; one measurement left)
└── chicken-coop               Coop, flock and food chain (already a Codex conversation; `chicken-coop-guidance.md`)
```

How to make it:

1. The owner opens the coordinator conversation in the Codex app, in the project `C:\dev\Powershell`, with the opening
   message in section 11.
2. The coordinator makes the others. This PC's Codex app carries the tools `create_thread`, `send_message_to_thread`,
   `fork_thread` and `handoff_thread` (seen in its `codex-app-tools` plugin, not tried by me). For each lane:
   `create_thread` in the same project, named as above, with the text under "First message" at the end of that lane's
   document. If the tools are not offered in your conversation, ask the owner to open the conversations by hand and give
   them the nine messages (the coop has its own guidance page).
3. `eigen-base-math` belongs under `gnn-timing`: let gnn-timing's conversation open it, or note in both who the parent is.
4. Start in this order, because of who waits for whom: compiler-row-gaps, grounds-power-dyno, tensor-levels, gnn-timing
   (and its child), then fast-base-shader and modal-worker. chip-rows-turing starts when compiler-row-gaps has something
   for it. python-callout-link needs a conversation only for its one measurement.
5. Lanes report to the coordinator. Only the coordinator merges, builds the shared core, lays and restarts the house.

**No Claude session comes back to any of this.** The owner: "you don't have a branch anymore, nobody has a branch ... YOU ARE TO LEAVE A JOB
THAT IS READY TO OCCUPY". Every lane starts from the default branches. Where an old quotation or table in a lane's document names a
`claude/...` branch, that is history.

## 3. Working folders: the checkout system

Working folders for branches are made by the SpeakToMe checkout system, never by hand and never with `git worktree add`.
This rule is the owner's and has no exceptions. Codex has the tools already: the `speaktome` MCP server in
`~/.codex/config.toml`, signed in as **operator-codex** (account 18).

Per repository a lane uses:

1. `checkout_open` with the repository and a new branch `codex/<lane>`. It starts from the default branch on GitHub, which holds everything.
   There is nothing to merge first;
2. work, `checkout_commit`; the folder is `F:\nogodsnomasters\srv\state\content\checkouts\18\<repository>\codex__<lane>`;
3. finished work goes back to the default branch through the coordinator, so that no branch grows old again.

If a Git author identity is asked for, declare operator-codex's own with `reviews_identity_set`. Never call `reviews_submit` unless the
owner asks for a review.

The coordinator's own three folders are the main working copies, not checkouts:

| Folder | Branch | On GitHub as |
|---|---|---|
| `F:\nogodsnomasters` | `nogodsnomasters` | the same |
| `F:\nogodsnomasters\nodus` | `nogodsnomasters` | the same |
| `F:\nogodsnomasters\turing` | `main` | `main` |

Carry on in them. The one build tree is tied to them.

## 4. Rules that are not in AGENTS.md, or that cost the most when forgotten

**What needs the owner's yes each time.** The owner said when this work began: "Approvals I gave the last agent don't
carry over. Ask before you ... delete anything, edit or reload Apache, do a full lay, or push." Hold to the same: what
was approved for Claude is not approved for Codex. Also ask before: a Turing compile (one at a time, never two), merging
a lane's branch, anything on Modal over about a dollar or left running, storing any key of this PC on Modal.

**Restarts.** The owner has said restarting the house and gateway is fine ("I don't fucking care about restarts and I do
not want hack workarounds"). Meowdoku, Apache and the SpeakToMe service are the owner's to restart: `~\stm.ps1 restart`
in an elevated shell.

**Never:**

- terminate, stop or resize the Oracle instance ("do not under any circumstances give up our vps"), or touch its
  `/srv/powershell` or that service. It also serves the live speaktome.dev site;
- run GPU work on Oracle (it has none), or move work *to* the GPU. The direction is GPU work becoming CPU kernels;
- print, copy into a document or commit a key, token or password. Places: `C:\Users\alber\.nodus\links\`,
  `srv\state\secrets\`, `C:\Users\alber\.modal.toml`, `C:\Users\alber\.nodus\graph-solver-players.json`;
- edit generated files, saved canvases or compiled products by hand;
- put game names into link, kit or work-sharing code: "linking is strictly to be clean base level nodus";
- let the public page change anything: it reads everything and edits nothing;
- start the timing tuner on the house in a form that tries settings on the running house itself. Trying them on a copy is its normal
  round and needs no permission (the owner, 2026-12-25); `gnn-timing.md` says which form can do that.

**How the owner wants to be answered.** Plain words, short, no invented jargon. Say exactly how far each thing got:
committed, test passed, running on the public site, or actually played. A thing not done is reported as not done, with
what stopped it. Do not add means nobody asked for ("no gimmick no not asked for means of doing it"). A remark is not a
work order. Do not ask again what is already answered. Keep a visible plan and never drop items from it silently.

**My memory folder** holds 300 short notes of rules and facts, one per file:
`C:\Users\alber\.claude\projects\F--nogodsnomasters\memory\`, index in `MEMORY.md`. Read the index; open what touches
your lane. The full records of all conversations are the `.jsonl` files one folder up (search them, do not read them
whole: the main one is 384 MB). Section 10 has the file of each.

## 5. The coordinator's hands: build, lay, start, look

Scripts I used are in `tools/` here, cleaned of my scratch paths. Run them in Git Bash. They write to `F:\scratch`.

| To do | Run | Takes |
|---|---|---|
| Build the core and tests | `tools/build-core.sh [targets]` (default: core, host, house tools) | 1 to 4 min |
| Full lay and start | `tools/next-lay.sh <label> [export or same]` | about 6 min; `export` about 10 more; `same` 2 min |
| Save and restart as is | `pwsh -File tools/up.ps1 -Label <label>`, output to a file, never piped | 1 to 2 min |
| Stop the house | `tools/stop.sh` (it saves itself) | under 1 min |
| Who sees whom | `python tools/peers.py` | 10 s |
| What costs time | `python tools/busy.py`, `python tools/kept.py` | 12 s each |
| Is the game answering | `python tools/go.py 1 45` (walks one journey) | up to 45 s |
| Fusing tests | `tools/ft.sh line loop own` | about 1 min |
| Walk my own Play window | `tools/goto.ps1 <heading> "x,z" ...`, `tools/hands.ps1`, `tools/where.py` | seconds |
| A table's cables and counts | `python tools/near.py <words>` | 5 s |
| UDP meeting place | `tools/link-broker.sh` in the background | until stopped |

- `export` is needed when `engine_toy`'s rooms, machines or studio changed. Without it, only the package is made again.
- `same` lays the package that is there. A stage of the lay is taken from the last lay only while the sources of every row it
  names are the same (`7df7e6b`).
- Building a Python row by hand (`nodus_row_build <row>.pyabi`) needs the `PYTHONPATH` of `tools/export-env.sh`. Without it the row's helper
  modules are not found, the compiler refuses with "a Ret in block entry returns none", and the builder **keeps** that answer: later runs say
  "stays Python" without trying. Remove the newest `...-python` folder of that row under `module_library/products/python_rows/products`.
- **The running house holds `nodus_headless.dll` open**, so the core and every test linked to it can only be built while the
  house is stopped. A build that fails with LNK1104 leaves the *old* test programs behind, and those then "pass".
- After the house has fused itself, the original tables sleep and the counts on their cables stand still. Take the unit apart
  before you read them (`{"do":"unfuse"}`), and turn self-fusing on again afterwards.
- `hands.ps1` uses the real mouse and keyboard. It refuses while somebody is using the PC.
- A new package loses the Room Edit chip, and the lay only says so in one line ("has no chip in its socket: the Room editor moves no wall").
  `next-lay.sh` puts it back from `studio-game/inputs/room-edit-chip`.
- After a Turing compiler change the first package run rebuilds the avatar law: about 16 minutes instead of 2.
- After a new package the house works out its path map and places again for about 4 minutes; measure after that.
- Do not edit Nodus row sources while a lay or a fuse is compiling.
- A start prints `Gateway <pid>, house <pid> up, page 200`. If a save will not load, the start falls back to the last
  good one by itself and says so.
- Logs: `studio-game/logs/<label>-headless-err.log` (house) and `<label>-gateway-err.log`. Most lines are `DEBUG`: use
  `grep -av DEBUG`.
- Python: `C:\Users\alber\AppData\Local\Programs\Python\Python311\python.exe -B`. Tests of the web service need
  `F:\nogodsnomasters\srv\python\python.exe`.

**The pieces that run.** The house (`frontend_shell.exe --canvas ...actor-house...`), its gateway
(`house_remote.py --port 8767`), Meowdoku's Nodus (listens on 47642, serves the public graph page on 47650), Apache on
8766, Oracle's worker (`nodus-worker` on `ubuntu@170.9.251.90`, key `~/.ssh/oracle_nodus`), and the link broker on UDP
47710. **The broker dies with every `stm restart` and has to be started again by hand**; without it Oracle drops off.
It is off now: start `tools/link-broker.sh` at the changeover.
Its lasting state is `C:\Users\alber\.nodus\link-broker`.

**Everything of ours is switched off** at the changeover, by the owner's order: "it's important when all the workers are done we shut
down all instances". Still running, because they are not ours to stop: Meowdoku with its own Nodus, Apache, the Oracle machine and
its web service. Until the gateway is up again the public game page `/marble-studio/` answers 503; `/marble-studio/graph` still works, served by
Meowdoku. `link-test` on Oracle also still runs: it belongs to the web service there, has run for a month, and is not ours to stop. To start again, in
this order, when the owner wants it:

1. `tools/link-broker.sh` in the background (UDP 47710).
2. Oracle's worker. It is a temporary unit: stopping it removed it, so `systemctl start` does not know it. On Oracle:

   ```bash
   cd /srv/nodus-worker && sudo SHARE_GRAPH=1 WORKER_MEMORY=12G nodus/tools/linux/worker_host.sh start \
     /srv/nodus-worker/nodus/build-linux/frontend_shell /srv/nodus-worker nodus stichka.duckdns.org 47710 nodus-work \
     /srv/nodus-worker/work.key work /srv/nodus-worker/laws/light_sum.program.json rowwork
   ```
3. The house and gateway: `pwsh -File tools/up.ps1 -Label <label>`. It loads the saved house `studio-house-vine-native.canvas` with the
   package `lit-plant-house` (section 9). `restart-all.ps1` without arguments still names the older full house: give it the names, as `up.ps1` does.
4. `tools/peers.py`: House, Meowdoku and Oracle should each see the others.
5. The game window: `studio-game/Play.ps1 -ConnectOnly`.

**If the house hangs**: `tools/thread_stacks.cpp` prints a thread's stack; `thread_names.py` and `thread_map.bat` name
the functions (they expect `F:\scratch\stacks`). The method is in the handoff, 2026-12-25 18:20.

**Tests that already fail, not by our doing**: `thread_manager_affinity_test` ("failure suppresses later plugin rows"),
two in `test_meowdoku_route_switch.py`. `python_row_workflow_test` has no result: it contains a Turing compile longer
than the 90 s I gave it.

## 6. The lanes at a glance

Everything is merged; no lane has a branch of its own. Each lane's document is newer where they differ.

| Lane | State | Next |
|---|---|---|
| grounds-power-dyno | merged and laid: stands and tripods, hotbar, browser belt, ten rear rockers | look at them; then the rest of its document |
| gnn-timing | finished and merged; the house now calls it in when a new lay starts, before anything is fused (section 9) | what its document says |
| eigen-base-math | merged; screen brightness on Eigen too | its list of loops from entry 3; the ARM check `tools/linux/check_tensor_math.sh` before Oracle gets the new Nodus |
| compiler-row-gaps | merged, two repairs unfinished | find out what `main` does now with all of the merges; the dtype of `np.frombuffer` on a bytes port (`turing/tools/python_rows/ROWS.md`, "The coop's controller") |
| chip-rows-turing | merged | 12 rows still Python, waiting on the compiler |
| modal-worker | merged | path map viewer: talk with the owner first |
| tensor-levels | merged | see it under real stress in the house; the owner's choice of resolution or shadows first |
| fast-base-shader | merged | look at the live lamps' shadows in the house; faceplate |
| python-callout-link | merged | Oracle ARM call-out timing |
| chicken-coop | committed as it stood; since then eyes, bodies, plant objects, a feed (section 9) | plants that insects bite segment by segment; `chicken-coop-guidance.md` |

**The tuner**, in the owner's words: first "i want it quarantined until it proves something", then, 2026-12-25 evening, "I do want the tuner material
folded in now it's doing very well and has eigen work that we also need everything using for speed when it would otherwise have used a basic math
operator row, you know, as it is apropriate where it's apropriate". The order for running it still stands: mock networks, a clone, then the
house. A copy is part of the tuner's own round (the owner). With it `include/graph_policy.h` is version 6: the house core and the gateway must go up together.

**What is not on a default branch** is in `leftover-work.md`: older branches, and uncommitted files in old checkouts.

## 7. The coordinator's own plan

1. **Look at what the lay brought and nobody has looked at yet**: the studio's stands, brackets, tripods, geared heads
   and panoramic mounts, and the number keys, hotbar and pick-up for browser players (tested in programs, not played).
2. **Room editor.** A wall was moved in with E and out with a click in the live house (played, 2026-12-25 20:20). Open: on its
   way back it runs past its built place, up to 1.6 m. I recommend that it stops at the built place first; the owner has not
   decided. Moving a wall while the house is fused was not tried.
3. **Python rows**: 3 of 15 native, built and compared again with tonight's compiler at 22:11 (0 turns apart, 2 to 6 times as fast as
   Python). The rest wait on compiler-row-gaps.
4. **Dungeon Master on the live map.** The owner: "the text adventure thing is supposed to tie onto work on the dungeon
   master in the meowdoku work in the map graph system". Not started. Open question for the owner: does the house get a
   SpeakToMe account of its own for this? I recommend yes, so that its actions are its own.
5. **The rest of the owner's chain**, word for word, not finished: "after all that we can talk about text to player boxes
   to replace that hal duty, simple rest ethernet machines that have the text adventure script in them compiled into a
   chip". HAL stays until those boxes exist.
6. **Boot**: "on boot i guess we should have the pather saturate the map and quantize by density then make the fast but
   hq versions". Saturating and quantizing run at start; the fast high-quality panoramas and their viewer do not exist.
7. **Whoever is free serves**: "if meowdoku's server acts as a proxy we could make ourselves indifferent to who serves,
   going to whatever node on whatever instance is free, technically". Today Apache prefers Meowdoku and falls back to the
   house. Nothing more is built.
8. **Quiet tables on Oracle**: "end goal actually will be shutting off all quiet tables on the local and letting them
   'run' in their relative silence on oracle". The parts exist (kits, twins, turning tables off by agreement); the
   coordinator that decides does not.
9. **A bud that can let go** (the owner's idea, 2026-12-25, not built): a kit installed whole in a protected Nodus works on for home
   while home is away, and its bud hooks in again afterwards; the text game first. A kit is what is delivered from the root; a bud
   is the personal connection to it. `grounds-power-dyno.md` has the note.
10. **Play as a server of its own picture** (the head taking over its own rendering). Idea accepted, not started.
11. Older open work: `../unfinished-2026-12-24.md` (246 items by area) and `../sessions-parked-2026-12-24.md` (152 items).
    Some are done since; check before starting one.

Small known faults, none started: a fused group with no cables never runs; no way to end a copy of the house from the
page; monitors on machines are blank in the browser's live view; the log line "Archive GL replay did not produce an exact
resident source"; "cannot update browser-live-native-run.html"; the fusing notice says "none of the tables can be in one
row" when it means nothing further can; rows running in their own process are not told about stress; the PDU's button
lamps do not show their state.

**Disk, for the owner's yes**: old houses and packages in `studio-game` (keep `lit-full-house` with `studio-house-full-native.canvas` as the
rollback), my scratch under `F:\scratch`, what closing left of nodus's `claude__timing-withdraws` folder (41 MB, its branch is merged), `*.running-*` files in the build tree, old `fused_*` rows, `srv/state/products/nodus-native/4fd8c84` and
`be184564` (unused; `e8589350` is in use), and `C:\dev\Powershell-old-20261224` (the old drive's copy). Bring sizes and
who still names each.

## 8. What the owner has decided (do not ask again)

- Python rows: "cached builds that leave the python as the informational authority". Try to compile; then try with
  call-outs to Python; keep Python if neither is smaller or faster. No static CPython, NumPy or torch builds.
- The house fuses itself at start and shows it on the status page. The original stays editable.
- Under stress: passes and samples drop first, resolution second.
- Soil: clay loam between topsoil and stone, loose fill along basement walls, dug soil lands loose, one "how packed"
  number a cell; walls pack it first, then wheels. The old wall dig banks stay until packing works **and** the owner has
  seen it.
- Lab: service pit with a 4WD dyno, one drum under each axle, concrete floor on steel; dyno desk in the small office.
- Every machine gets a power switch that really switches it off, the 19 that make the picture and carry the players too: "items
  should not be made to not have power switches just because it would interrupt, part of the entire game is to have the ability to
  break it". Ten more were done tonight; those 19 are next in grounds-power-dyno.
- One neural player on by default, the others off at the power board's rocker, their bodies left standing.
- Studio: softboxes parallel to the table; cameras on real tripods with geared heads, panoramic mount, lens clamp and
  wedge plate; lights on 5/8 inch studs with 1/4 and 3/8 threads and angle brackets; a larger stud only where the load
  needs it. Machine photographs are made in the house's Bright Studio, full size, not on the web.
- Viewfinder: a way out, conscious choice of settings, bigger apertures, longer lenses.
- Lamp bounce is the only new shader control; cartoon ink comes after lens blur; the RENDERER switch goes at the next
  faceplate, which is a new product version of the compute rack.
- The house dials Meowdoku with its own key, and it does not matter who connects first.
- Number keys and hotbar: "Write both".
- Branches: everything belongs on the default branches, "as incomplete as any of it is"; the workers' branches are deleted once their content is in.

## 9. State at the changeover

*2026-12-26, 04:40 local.*

- **Everything is on GitHub's default branches**: nodus `fd45c183`, turing `3b43c0be8`, spectral-analyzer `24ffa31`, speaktome `6123fd4`, this
  workspace, and unchanged pcb `30c8eb6`, fftfree `9f182dd`, geometry `9712872`, amp `3b30c0c`. The working folders are on those branches too;
  `claude/next-lay-together` no longer exists anywhere.
- **The saved house** is `studio-house-vine-native.canvas`, package `lit-plant-house`, head `studio-house-vine-native.head.canvas`, laid
  2026-12-26. It holds everything merged on the 25th, and pothos on the lab's arbor. Played: a walk to the arbor. **Not looked at yet:** stands, brackets,
  tripods and panoramic mounts, the hotbar and pick-up for browser players, the ten new rear rockers.
- **How it starts.** On a new lay the house calls the tuner in first (`--tune-first`), then fuses itself. A graph that was saved fused has been
  through this and skips the tuner. Seen whole on 2026-12-26: called in; looked until the house had shown its range; took its full copy;
  the copy was accepted after settling for 512 ticks; searched; ended by itself after 623 s; the house then fused itself.
  **It did not really search.** Its 3 settings were one knob, how many threads share the canvas in `woodshop/shell` (4, 2, 8): the tries that
  always come first. No run mode, delay, batch or skip was tried on any of the 1,081 tables. A window is 36 ticks (0.6 s), and the untouched
  copy alone read from 13.6 to 18.4 ms, so a small gain could not have been seen either. So "nothing better" says nothing about the house.
  The same tuner did find a gain on the demixer: 11.9 %, with 84 bursts in 454 s (`gnn-timing.md`). Here every burst loads the copy
  afresh and settles it for 512 ticks, some 30 to 40 s each. First thing to do there: keep the settled copy's state once and start every burst from
  it, so the same minutes try far more. The house also stands still during most of the search (its own limit, a few seconds between holds).
  Record: `studio-game/tuner/start/record.jsonl`.
- **A hang in the Nodus core is fixed** (`d486e62b`): the map of row ids was filled by several workers at once. Test `ids_from_many_workers`.
- **Never pipe the output of a start script** (`up.ps1 | grep`): the house inherits the pipe and the command hangs until the house stops. Send it to a file.
- **Coop memory** creeps by about 5 MB in 80 s while watched and levelled at 2.1 GB; Codex's own coop stood at 3.2 GB. Cause not looked for.
- **Fused**: 844 tables ran as one row, 14.1 ms of processor time a tick against 25.9 apart, 55.3 ticks a second against 54.5 (nobody playing).
- **Merged unfinished, on the owner's word** ("all of it as incomplete as any of it is"). Treat these as suspects first when something breaks:
  - turing: reading a returned dict by key; two views of one class field; the function splitter for long programs; compiled exp and log for the
    eager backends (off by default); the tile cache edits; the Legacy surface engine is gone from Marble Studio's menus.
  - spectral-analyzer: static light, bare and mesh sensors, exposure loops, the wave route, ray differentials. **Its native library has not been
    rebuilt** since; the C++ passes a syntax check only. First job there: rebuild `_spectral_kernels`, run `test_ray_differentials`,
    `test_t2_parametric_context`, `test_t2_t4_forward_aperture`, `test_wave_t4_pipeline`, then take one ordinary studio photograph and compare it with an old one.
  - workspace: the gimbal joints' actuator canvas. `test_gimbal_actuator_canvas.py` fails: C output lacks `llvm.copysign.f64`.
- **Known failing, not by the last night's work:** turing `test_tensor_element_read` (its `_int` test), `test_aggregate_call_identity` 2, `test_live_tiles` 1,
  precision pipeline 6, `test_ssa_glsl_compute_backend` 6 errors, `test_fused_program_python_backend` 1, several in `test_dual_ir_math`.
- **Files in the main folders that belong to someone else's unfinished work** and were left alone: in turing `examples/meowdoku/marble_photo.py`,
  `web/marble_lens_controls.js`, `web/marble_photo.js` and their two tests; in spectral-analyzer
  `camera_designer/marble_preview_worker.py`, `studio_t5_scene.py` and `tests/test_studio_native_emitters.py` (edited 2026-12-26, 01:43 to 01:55, not by me); in the workspace `engine_toy/camera_exposure_card.py` and `engine_toy/artifacts/`;
  in nodus the untracked `_nodus_*`, `dyno_cell_chip.py`, `artifacts/`, `repo-cache/`.
- **Branches.** The workers' branches are deleted, here and on GitHub, except four that a rule of the Turing repository on GitHub protects:
  `claude/class-field-two-views`, `claude/house-next-lay`, `claude/row-compiler-gaps`, `codex/browser-live-shader`. Their content is in `main`; only the
  owner can lift the rule. nodus `claude/recover-chicken-flock-rows` is merged and still has its folder: I was not sure who opened it. Older branches: `leftover-work.md`.
- **Nothing of ours runs** (section 5 says how to start it). The Claude sessions have stopped.
- `engine_toy/bulletin/continuations-2026-12-24/saved-scratch/` (92 MB, mostly Python's own programs) is on this PC only, on purpose.

### Feeds: small graphs that show themselves on the graph page

Three programs beside the house. Each serves its own page on this PC and dials Meowdoku's Nodus, which shows it on the public graph page. Each rests
until somebody looks (`-Always` turns that off), and stops with `-Stop`.

| Feed | Start | Own page | Meowdoku listens on |
|---|---|---|---|
| Signal graph | `pwsh nodus/tools/tensor_program/run-signal-graph.ps1` | 47656 | 47659 |
| Chicken coop | `pwsh engine_toy/run-coop-feed.ps1` | 47664 | 47665 |
| Oscilloscope | `pwsh engine_toy/run-signal-cabinet.ps1` (`-Build`, `-Lay` make it again) | 47668 | 47669 |

- **The latch** (row `graph_rest`, host options `--rest-unwatched`, `--watched-by`, `--watched-display`): the named tables stand still and the host's clock slows
  while nobody has asked for the graph, and go on when somebody does. The host does it to its own graph; no row steps anything.
- **An address opens one feed**: `/marble-studio/graph#<feed name>`, in the gradient colours.
- **Pace**: about 3.6 pictures of the data a second, the newest packet of a cable only, 256 columns of it; rates and colours every 2 s.
- **On the page**: real data runs along a cable as one stitched, scrolling signal, with a switch; a canvas's roots sit in its middle like a nucleus (a
  blue one whose edge comes back to itself only hands what comes in straight out). The head's own graph view (F9) has none of this yet.
- **The public page** gets the Oscilloscope feed, the scrolling lines and the nucleus with the owner's next `stm restart`. Program version in
  `turing/examples/meowdoku/deploy/instances.json`: `d486e62b-graph-88d1ad190f71`.
- Codex's own coop (page 47654) and blank map (47931) ran from its conversation while this was written. The feed is a second copy of the same canvas on
  other ports, so it can run beside them.

### The coop since the changeover began

- **Creature view**: a real door, and behind it a rack made by the fabricator with a camera machine and a menu to pick any living thing. Without a player at
  the menu it picks one itself and moves on at random times. The coop's own wireless bridge carries it. It is in the saved coop only, not in the blank level.
  Not tried by hand: the AUTO and POWER buttons.
- **Bodies**: plants, insects and worms have a place, a body, and eyes to look through.
- **Plants are objects**: `engine_toy/plant_law.py` is one law with a lane a segment (light, water, age, bites, regrowth); `plant_objects.py` plants them
  (`map_plants` in a scene); rows `plant_in` and `plant_out`; `studio_property.py --plant-law` puts the compiled law in the package. Used by the coop's
  clovers and by two pothos vines on the lab's arbor. The owner's next step: "more advanced plants for insects and hens".
- **The hens' controller is Python** (`chicken_flock.py`, 4.7 ms a window, ten windows a second; most of that is one call of the dt system). Tried in
  Turing three ways, each stops on the ports: `turing/tools/python_rows/ROWS.md`. The owner: "the compiler doesn't have problems such lists".

### Machines as benches

`map_bench` and `map_phosphor` lines lay a fabricator's machines as Nodus tables, inside the house or alone
(`nodus_house_build <scene> <package> <module_library> <out> --bench`). First user: the signal cabinet of `engine_toy/crt_bench.py`, two tone generators into
the oscilloscope. Its tube's phosphor is a shader written from the law itself (`engine_toy/phosphor_shader.py`, row `phosphor_screen`). It is not placed in the
house yet. Every outlet needs a cable: an Output row without one takes nothing, and the next outlet then sends the wrong signal.

### The signal graph (added last, 2026-12-25 night)

The owner asked for "a little toy": Spectral's complex signal solver as Nodus rows, recorded by Turing as dual IR and run by Eigen
products, seen as a feed, with its real data on the page. `nodus/tools/tensor_program/README.md` says how it is made.

- **Start and stop:** `pwsh nodus/tools/tensor_program/run-signal-graph.ps1` (`-Lay` writes it again, `-Stop`). Page on this machine:
  http://127.0.0.1:47656/graph; "Real data..." turns the waveforms and byte ribbons on, a click on a cable opens its little window.
- **Checked:** the laid rows against the solver, 500 and 2000 ticks, 0 wrong. About 0.86 to 1 ms a tick of 512 samples, twelve times
  real time at 48 kHz. `graph_peer_test` 0 failures: a peer's packets are seen only while it allows it, never through a front.
- **On the public site:** as the feed "Signal graph".
- **The tuner on it:** linked, held it still, took its kit, built the child, tried 168 settings on the copy, found none better and
  left it alone. A graph must run at a fixed rate for this and the tuner must be told it (`--rate`): flat out, its copy carries fewer
  packets a second and is refused. Its first words can take a minute and a half.
- **Not done:** a source that is real sound; the pictures of the head (F9) do not draw real data yet, only the page does.
- **Failing before this work, not looked into:** `turing/tests/test_fused_program_python_backend.py::test_abstract_tensor_ops_actually_reach_the_nodus_arena`
  and at least five in `test_dual_ir_math.py`, a slow file (over five minutes).

### Questions the owner has not answered

1. Travel through the panoramas: should players hop, move smoothly, or watch finished films? I recommend smooth, with hopping first.
2. Does the house get a SpeakToMe account of its own for the Dungeon Master? I recommend yes.
3. Should a wall on its way back in stop at its built place first? I recommend yes.
4. Pushed soil: a heap, or only a count? I recommend a heap. A raised platform in the service bay? I recommend yes.
5. Picture levels under stress: the owner's standing choice is "passes and samples drop first, resolution second". After measuring, the
   tensor-levels session suggests lowering the resolution before dropping shadows. Keep the owner's order until they change it.
6. May the scratch folders and the old houses of section 7 be deleted?
7. `claude/agent-box` in Turing: the owner held its sandbox step on 2026-11-14. Still on hold?
8. Should the graph page refresh its data faster than 3.6 times a second? It can.
9. The lawn is blue because the material list declares it blue velvet (`studio_materials.py`, `yard-turf`). Grass instead?

## 10. Where each conversation's record is

`C:\Users\alber\.claude\projects\F--nogodsnomasters\<id>.jsonl`

| Lane | Id |
|---|---|
| coordinator | `f32c310d-1296-4b01-b271-fbf30a9db23a` |
| grounds-power-dyno | `31deae9b-1698-4813-b99d-a4c590114287` |
| gnn-timing | `6b400563-f535-4cfa-ae32-eb4aff2797ed` |
| eigen-base-math | `5d089155-e36a-4f9d-8cca-4d733a61fdf9` |
| compiler-row-gaps | `d5be81d0-8450-46b5-ac58-55897a6206d4` |
| chip-rows-turing | `5d28d3e3-6315-4350-90ee-0efefe7280ef` |
| modal-worker | `cc348284-45cd-4d36-a343-447b5ce59414` |
| tensor-levels | `009f677d-4b38-4a76-8fdd-d7ed5e63fa52` |
| fast-base-shader | `575b21d8-0a9c-48da-a05e-d7896bc7e569` |
| python-callout-link | `43cccebe-72b9-46a8-9a31-a2d5277fb4e5` |

The running handoff of the main work, newest sections last: `../handoff-2026-12-22-evening.md`.

## 11. Opening message for the coordinator

> You take over as coordinator of this project from a Claude session. Read
> `engine_toy/bulletin/crossover-to-codex-2026-12-25/00-coordinator.md` in full, then `AGENTS.md`, then the other lane
> documents in that folder. Change nothing while you read. Then tell me in a few lines: what is running, what is
> not on the default branches yet (`leftover-work.md`), whose uncommitted files are in the main folders, and which lanes you will open first. When I
> say go, make the conversation tree from section 2, each conversation starting with the first message at the end of its
> document, and carry on with section 7. Ask me before you delete, push, merge, compile with Turing, do a full lay, touch
> Apache or spend money.
