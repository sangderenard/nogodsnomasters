# grounds-power-dyno: soil, rear power switches, dyno, rooms, inventory, studio stands (2026-12-25)

Read `00-coordinator.md` first. All pre-changeover code is on the default branches. The continuation uses the registered
`codex/grounds-power-dyno` checkouts for Nodus and the workspace.

"Saved" means `saved-scratch/grounds-power-dyno/` beside this page:

| Saved | What |
|---|---|
| `orders-word-for-word.txt` | every order, dated |
| `test-graph/` | the test programs, for any checkout (section 4). **Use these** |
| `hotbar-run/`, `visitor-run/`, `rocker-run/`, `wall-run/` | outputs and pictures of my runs, with the programs as they were then. Those old programs name folders that will be gone: do not run them |
| `notes/` | soil packing design, dig banks with their table, floor edges, lay checklist. They name branches as they were then; all of that is merged |
| `notes/kits-cloning-and-buds-owners-decisions.md` | **the owner's decisions on kits, cloning, roots and budding**, in their words; written down nowhere else in the repositories |
| `measuring/` | small scripts behind the studio stand checks and the page without a house |
| `room-edit-chip/` | the Room edit card's compiled chip, 0.4 MB (section 3) |
| `rockers.py`, `rocker_tables.py`, `control_parts.py` | count the rear switches, their tables, the controls in a laid package |

Marks: **[today]** checked on 2026-12-25 by running it. **[read]** seen in source only. **[memory]** taken from my earlier
reports, not looked at again.

Four words used here:
- **the ground**: the row `pond_ground` (`nodus/module_library/source/tools/house/pond_ground.{h,cpp}`), the lot's soil as
  0.6 m cells that can be dug, filled and packed.
- **dig banks**: the nine older heaps of soil cells behind the movable walls (`engine_toy/house_excavation.py`).
- **Room editor**: the hand tool in the garden shed that moves walls. It asks the **Room edit card** how far a wall may go.
- **rear rocker**: the on/off switch on the back of a machine.

## 1. The task

Every order is word for word in `orders-word-for-word.txt`, with dates (UTC). The owner's own words, in short lines:

| When | Owner | Still in force |
|---|---|---|
| 12-24 | "outside the map is supposed to be minecraft style soil regions" | yes |
| 12-24 | "you can jump out the map" at the big generator's stairwell; "dead space for no reason" | yes |
| 12-24 | "llama server we need off by default, just have the hal machine start with the power switch in the back off" | yes |
| 12-24 | the rear switches "should be connected as a circuit on the power board, they should be an integrated part of it with the ground and common" | yes |
| 12-24 | "the fabricator can make the new card for you" | **replaced** by "the power card already exists we're going to have just a switch added, any other materials not on them" |
| 12-24 | "let's have maybe a desk with some complexity so we can do multiple things there and let it be the dyno control and readout room"; "we still want the service pit but I want it back to a 4wd dyno"; "engine sim already has a dyno, just, fyi" | yes |
| 12-24 | the unexplained lab room; "we can just put another door in farther toward the lab from the rumpus room"; the office kept "for focused work of some kind where a user might sit down at a notebook or terminal" | yes |
| 12-24 | "it is technically okay if there is only soil when the area is accessed properly" | yes |
| 12-24 | "the soil system should be universal to ground/earth volume in the map ... every wall should interface with the soil outside it, everything outside the house should be diggable. if our soil system is unable to accommodate voxels to remove or fill it's not finished ... a nicer version of minecraft for our digging, we want to eventually have minerals and have the land volume increase below" | yes |
| 12-24 | "well add the second drum for the garage and if drums get geared together we'll add that too whatever it needs" | yes |
| 12-24 | "so do 3 and don't just not do work", then "i meant the soil do the soil system" | yes |
| 12-24 | shovel: use digs, trigger fills. Dig banks not removed yet: "when banks are removed i think we need to talk about giving the soil at large a notion of compaction/displacement as a continuous material" | yes |
| 12-25 | "check the service pit and wheel bed length and adjustability are real sizes, and that we properly seal the floor it's going through or possibly make it aconcrete garage with corrugated steel on steel beam for the service area?" | yes |
| 12-25 | "all your picks": the floor closings, the lift doors held shut, one packing number a cell (walls first, wheels second, footsteps not for now) | yes |
| 12-25 | light stands with the standard bushing, angle brackets; cameras on real tripods with geared heads, panoramic mount, lens clamp, wedge plate | yes |
| 12-25 | the inventory: "what we would need are the nodus rows and probably a class for a table, right"; then to the proposal: "Write both" (number keys and hotbar) | yes |
| 12-25 | "Yes, tonight" to merges, full lays, short Turing compiles and pushes. Said to the coordinator, for that night only | ends with the night |
| 12-26 | "items should not be made to not have power switches just because it would interrupt, part of the entire game is to have the ability to break it" | yes; it replaces every earlier line here that spared a machine |
| 12-26 | "ultimately we should be able to shut down almost everything and still be capable of text based dungeon master style interaction, if page serving is always kept on the meowdoku nodus" | yes, as the goal; not ordered as work yet |

**The rule for power switches (owner, 12-26):** every machine's power switch really switches that machine off and on. That
switching it off stops the picture, the players, a recording or the controls is part of the game. It is never a reason to leave a
switch unconnected, to lay a board always on, or to put a guard or a question in front of the switch.

**What is left when nearly everything is off (owner's goal, 12-26):** the text game, in the Dungeon Master's manner, on pages that
Meowdoku's Nodus always serves. So the picture, the players and the house itself may all go dark. Today it is **not so** [read in the
code]:
- The text line exists (`look`, `go`, `examine`, `list` in `nodus/tools/house_remote.html`), but the house's own gateway
  (`house_remote.py`, port 8767) serves that page. House off: no text game.
- `go` depends on the baked panoramas: to a machine it replays a recorded walk that has one, or asks the running house to make one.
  Owner, 12-26: "they probably depend on the bake of panoramics, they don't need to". So moving by text goes by the rooms and doors of the map alone, at
  once; a panorama or a photo is shown if there is one, and nothing waits for it. `look`, `list` and `examine` use the object list,
  the current room and the photos already taken.
- Meowdoku's Nodus runs without the house and serves the graph page (47650 answered with the house off), not the game page.
- What can be used: the list of rooms, doors and machines comes from the package on disk, not from the running house, and
  `living_map` in `nodus/tools/house_objects.py` already gives it in the form Meowdoku's Dungeon Master walks and inspects.
- Missing: Meowdoku's Nodus serves the page and that map; the verbs answer from the map and the stored photos while the house
  is off, with no panorama needed, and drive the house when it is on. My recommendation: let the text side press a power switch too, so a player who has
  darkened the picture can bring it back in words.
- **Without any server (owner, 12-26, an idea, not ordered as work):** "there's an entity on the nodus graph system, and we can use it for text navigators even without the server, we could even make nodus able to send over the independent subgraph necessary for this to nodus to deploy as part of their handshake".
  - The entity: `nodus/docs/GRAPH_ENTITY_AND_SPRITE_CONTRACT.md` (and `LLM_ENTITY_ENVIRONMENT.md`): an inhabitant of the graph with a
    lasting identity, a place in it and a controller that can be a person or a model, the same without a picture. **It is a design:
    the document says so itself, and I found no entity in the code.** **Suggestion (owner, 12-26): our actual
    machines may have superseded it.** A machine already has a lasting identity, a place, state of its own and a powered board, and
    it can travel in a kit. A text navigator would then be a small machine, as the "text to player boxes" of point 5 are.
  - Sending the part it needs: kits (`nodus/src/headless/nodus_headless_kits.inl`) already lay a group of tables in another Nodus
    over an open link, **by order, after the link stands**. New would be that the handshake offers this one kit by itself, so any
    Nodus that connects can hold the text game. It must be self-contained: the map, the verbs and the navigators' places.
- Read `notes/kits-cloning-and-buds-owners-decisions.md` (saved) before touching kits, copies or how they are drawn.
- **Kits and buds are two things (owner, 12-26):** "can't a kit get fully installed from the root, while a bud shows a unique personal
  connection, that is already the difference". An earlier version of this note called a bud "a kit"; that was wrong. Read in the code:

  | | Kit: what is delivered | Bud: the personal connection |
  |---|---|---|
  | What it is | a group of tables with its source, its plan and its state | the tie between one group at home and its counterpart there |
  | How it gets there | from the root: over the one shared link, to the other Nodus's row worker, which builds and lays all of it | it grows out of the group itself, with a link of its own for each cable the group has |
  | Where it is | a table in the other Nodus's canvas | between the two; it needs both ends |
  | What it carries | nothing by itself | what goes out to the kit and back, once the kit is handed over |
  | Drawn | it has no drawing of its own; the bud grows as far as the kit has got | the group's own branches closing to one stem, a strand for each cable; gold, with the traffic running along it, once handed over |

  What makes them look like one: in the code each kit is made together with its bud, in one record (`Kit` in `kit_records.h`, with
  the plan and the ports), and a comment in `nodus_graph_buds_page.h` says "A bud is a kit". A copy of a whole Nodus is drawn as a
  bud too: a shell of its own, tied to home by one link.
- **A bud that can let go (owner's idea, not built):** the kit is installed whole, from the root, in a protected Nodus outside the house
  (Meowdoku's); its bud may disconnect, the service works on for home, and the bud hooks back in when home is online again. For small
  vital or backup services that may be lost without harm, over a plain bridge that stays live; the text game first. It works for home,
  not for the Nodus at whose root it is installed (my reading of the owner's words).
  - Today the two halves cannot come apart: when a bud's link is lost, home takes the work back at once, and what was on the way is
    lost. A kit handed over "to stay" (`hand = 3`) is left out there, but home still takes it back when home is loaded again. Hooking in
    again is there in part: home can ask whether a kit still stands and open its links again.
  - To settle first: home must not take it back when it loads; which side's state counts after a time apart. Not checked: what the
    other Nodus does with a kit's table when home is gone, or when that Nodus restarts.
  - Files: `nodus/include/kit_records.h`, `nodus/src/headless/nodus_headless_kits.inl`, `nodus_headless_copy.inl`,
    `nodus/include/nodus_graph_buds_page.h`, `nodus/docs/TWIN_DUTY.md`.
- This joins points 4, 5 and 7 of "next" in `00-coordinator.md` (Dungeon Master on the live map; the text boxes that replace HAL;
  whoever is free serves). The rockers do not wait for it.

**Done looks like:** each part laid in the running house and seen working there, or removed by the owner. Committed code is
not done.

## 2. State

The changeover baseline is Nodus and the workspace on `nogodsnomasters`, and Turing on `main`. The recorder work is on
`codex/grounds-power-dyno` in Nodus.

**2026-12-26 inspection.** The house host and gateway were stopped. The last saved lay is
`studio-house-vine-native.canvas`, using `lit-plant-house`. The coordinator's lay receipt includes the ten additional rear
rockers, visitor inventory, and studio mounts. The saved head has hotbar and carried-view rows, and the game has both
item-icon files beside `data-ports.json`. The package contains the studio tripods. The lay log records the dyno readout
and the Python dyno chip. The operation of the switch, tool, soil and stand changes still needs a live check.

Tests, on this PC:

- **The merge `bf45299`** (Nodus, holds `778e1d0`), by the main session: `power_latch_test`, `house_power_delivery_test`,
  `rear_rocker_rows_test`, `hotbar_test`, `inventory_pickup_test`, `house_use_test`, `carried_view_test`, `pond_ground_dig_test` passed.
- **The default line of 21:28** (Nodus `3f56e00`, the main folder; GitHub's default was `2ae06be`), by me, with the
  saved programs: `rear_rocker_rows_test`, `hotbar_test`, `inventory_pickup_test`, `house_use_test`, `carried_view_test` passed,
  `pond_ground_dig_test` 0 failures; the ten rear switches in a graph with the real power machine and desk, also saved and loaded
  again: 34 checks, 0 wrong, 0 failed ticks. g++ syntax check: 21 of 22 files; `house_build.cpp` stops at `_putenv_s`, a Windows call that has been there
  since 2026-12-18. A browser player at a wall (`visit 1`): 22 checks, 0 wrong. The head with hotbar and
  carried page (`keys 4`): 13 checks, 0 wrong. Outputs: `test-graph/runs-on-default-branch/`.
- `778e1d0` before the merge: the wall press through the card on its rocker: 0 wrong.
- `a434056`: the gateway's `test_house_remote_transport` 21 passed.
- The coordinator's December 26 vine lay includes `a434056` and `778e1d0`. The live checks are open.

Half written code: none. Half done and not started pieces are marked in the table; the next steps are in section 6.

"In the house" in older entries dates to the last running lay. "Played" means a person tried it. **Played so far, by the
main session's report: the hotbar, E and the keys, and the Room editor** (living room's back wall in with E, out with a click, 161
questions to the card and 161 answers). It rightly refuses the brick garden screens and the outside stair tower.

| Part of the brief | State | How far | Commits (W workspace, N nodus, T turing) |
|---|---|---|---|
| Soil over the lot, dig and fill | done, two gaps below | in the house, not played; `pond_ground_dig_test` 0 failures | N `c053967a`, `b8ce7ef`; T `6e3958347` |
| Soil up to the wall's face | **half**: starts up to 0.6 m outside a wall, but the loose backfill beside basement walls is laid | in the house | N `b8ce7ef` |
| Ground over deep rooms (freight hall, vault) | **not started**: the builder keeps the whole column above a floor free of soil | | |
| Packing number per cell | done | in the house; compiled law agrees with Python on 50,673 values | W `6777dfa`, `a0d595a`, `a949159`; N `b8ce7ef`, `d71dd42`; T `7f540ce79` |
| Walls press the soil (Room editor) | done | in the house with its chip; the main session moved a wall with it in the Play window. That the soil outside was pressed there has not been looked at | N `8395083`, `703f7b0` |
| Wheels press the soil | half: the law and the order exist, the house has no vehicle | in the house, nothing sends it | N `b8ce7ef` |
| Minerals, oil, land growing downward | not started; the owner said "eventually". Cells have a material number and strata lines | | |
| Aquarium by shovel, shoring timbers, wheelbarrow soil cards | **not started** (lost when the old shell went) | | |
| Power card | no new card, by the owner | | |
| Rear rockers | Original nine plus ten additional circuits in the saved lay. The 19 machines that make the picture or carry the players and the group without boards still need work. See the recorder below. | The original nine ran in the house. Live checks for the ten additional circuits are open. | W `f6b054d`, `ee345ca`; N `c053967a`, `778e1d0` |
| Rear rocker as a circuit with line, ground, common | done for those boards: a contact in series before the latch; the wires are drawn on the board | in the house; `power_latch_test` passed at the coordinator's | W `f6b054d`; N `c053967a` |
| Ten more rear rockers: TV, Room edit card, Resident's AI board, radio mast, photo desk (2 tables), photo rack, winder (3), programmer (2), etcher, assembler | Each is the contact on its machine's power board, fed from its outlet. **Half for the etcher and assembler:** their marking tables switch off. The Fabricator Server keeps counting their finished boards. | Scratch graph and row tests passed. Laid in the saved vine house per the coordinator. Play pending. | N `778e1d0` |
| Recorder rear rocker | One rocker feeds the DVI, capture, refinement, remote decision, places and decision clock tables. | Builder compiled. Row and isolated circuit tests passed. House lay and play pending. | N `15b2140f` |
| Machine controls in Meowdoku Dungeon Master | A server-installed Machine Sim extension lists authored controls on `look`, `examine` and `inspect`. | Committed and tested against the saved vine package through an isolated gateway. Service rollout pending. | N `469d7607`; T `ad8a7d49` |
| HAL starts off | done | in the house; not looked at there by me | N `c053967a` |
| Dyno desk controls and reads the dyno | half: card, chip, controls and readout are laid; **its screen stays dark**, because the renderer has no port for it | in the house. The chip runs as Python, waiting for the row compiler lane | W `634168a`, `a4e7ce7`; T `6e3958347` |
| 4WD dyno, second drum, gearing | done in Engine Sim; the garage's rollers do not turn in the house | tests pass | W `634168a` |
| Service pit and wheel bed at real sizes, floor sealed | done as a design: 4.46 x 2.34 m, wheelbase 2.235 to 3.302 m; concrete on steel deck and beams | in the house; the bed does not move there | W `f6b054d` |
| Collars where the plant's pipes pass the garage floor | **not started** | | |
| Stairwell to the big generator | closed; the audit finds no step or jump out of it | in the house, not played | W `fa96309` (before me), `634168a` |
| Open floor edges | done: 58 to 1, the roof ladder's gap, left on purpose | in the house | W `027af14`, `22b9182`; N `66bc26e`; T `d9cbb02` |
| Lift garden doors held shut until the car comes | done | in the house, not played | N `66bc26e` |
| Second Rumpus Room door, lab room opened up | done before me | in the house | W `fa96309` |
| Statement what the lab room is for; check for pockets nobody can enter | **not started** | | |
| Office notebook and terminal that work | **not started**: they are boxes | | |
| Rockers, wheel bed, gratings, knobs seen moving when pressed | **not started**: no face control has a pose output | | |
| Number keys and hotbar | done | Committed, merged and present in the saved head. The hotbar, E and number keys were played on an earlier lay. | N `f578c03` |
| Browser players hold and use their own tools; number keys in the page | done | merged and laid, by the main session's report; **not played** | N `502c575` |
| A visitor sees their own belt; key I shows everything carried, in the browser and in the Play window; a click takes a thing in the hand | done | Committed and merged as Nodus `4056047`. Scratch and row tests passed. The saved lay contains the item-icon files and the head's carried view. Live browser play pending. | N `a434056` |
| Studio stands, brackets, tripods | done as a design; joints do not move | Committed, merged and exported in the saved vine house. Play pending. | W `795a619` |
| Room edit card has no crystal and no timing board | not done; it runs on the tick's time | | |

Two known limits: the ground shows at most 3,072 soil boxes, nearest to the walker first [memory]; soil a wall pushes out
goes into a count and is not a heap.

## 3. Where things are

| What | Where |
|---|---|
| Code | the default branches. Soil, walls, inventory, hotbar: `nodus/module_library/source/tools/` and `tools/house/`; the builder: `nodus/tools/house_build/`; designs: `engine_toy/` (`excavation_water`, `soil_packing`, `garage_pit`, `dyno_desk`, `dyno_cell_chip`, `studio_mounts`, `house_floor_edges`) |
| Test programs, notes, outputs | saved, see the top of this page |
| Room edit chip | `studio-game/inputs/room-edit-chip`, which **no repository holds**. `next-lay.sh` puts it into a new package. Saved too, without its 15 MB `repository-ssa.pkl` and the debug file: if the original is lost, copy the saved files to `studio-game/inputs/room-edit-chip/product`. That the saved copy lays was not tried |

Old folders of the finished session, all of it copied or merged, to be deleted when the owner says so: `F:\scratch\hl`,
`F:\scratch\house-next-lay`, `F:\scratch\gpd`, and its three checkouts under `checkouts\17\`. Nothing refers to them.

## 4. How to work here

Windows, PowerShell unless said. Python 3.11 from `C:\Users\alber\AppData\Local\Programs\Python\Python311`.
`turing\.venv` lacks llvmlite and yaml, so do not use it here.

**Design tests**, in `engine_toy`, with `PYTHONPATH` set to a Turing folder. Name the files; never run all of them.

```powershell
$env:PYTHONPATH='F:\nogodsnomasters\turing'; python -B -m pytest tests/test_soil_packing.py tests/test_ground_strata.py -q -p no:cacheprovider
```

| Files | Result | Takes |
|---|---|---|
| `test_soil_packing`, `test_ground_strata` | 23 passed [today] | 16 s |
| `test_garage_pit`, `test_power_switch`, `test_dyno_desk`, `test_cooling_parts` | 50 passed [today] | 22 s |
| `test_dyno_two_drums`, `test_dyno_cell_chip`, `test_wot_dyno_pull`, `test_engine_state_span`, `test_cycle_engine_snapshot` | 34 passed [today] | 34 s |
| `test_house_floor_edges`, `test_house_wall_press` | 5 passed [today] | 90 s |
| `test_studio_mounts` | 48 passed, 2 skipped [today] | not timed |

Do not run `test_hot_lights.py` whole: `test_a_dimmed_fresnel...` hangs in SymPy at `dimmer_law.py:60` (it once held a core
for six hours). `test_studio_parts.py` did not finish either, with or without my change.

**The test programs** (`saved-scratch/grounds-power-dyno/test-graph/`). `<nodus>` is your Nodus checkout, `<work>` an empty folder of
your own under `F:\scratch`. They change nothing in the checkout and need the libraries in `studio-game\build-next\Release` (made by the
coordinator) to fit your code. At most 4 compiles at once.

```powershell
# single Nodus tests, without the shared build tree. Good: "exit 0" after each name
pwsh -NoProfile -Command "& <test-graph>/tests.ps1 -Nodus <nodus> -Work <work> -Names rear_rocker_rows_test,hotbar_test,inventory_pickup_test,house_use_test,carried_view_test,pond_ground_dig_test"
# a graph with the real package, laid by the real house builder: keys, visit or rockers. About half a minute
pwsh -NoProfile -File <test-graph>/build.ps1 -Program rockers -Nodus <nodus> -Work <work>
```

Then in Git Bash `run.sh <work> <program> ...`; its head says what each program takes. Good: only PASS lines, `wrong: 0`.

| Program | What it plays |
|---|---|
| `rockers` | ten machines go off and on at their rear switches; with a file name: again after saving and loading |
| `keys 0..3`, `keys 4 <nodus>` | hotbar, number keys, shovel, pistol; 4: with a head and its carried page |
| `visit 1`, `visit 2`, both with `<nodus>` | a browser player at a wall, and in the garden |

- They use ports 198xx; the house listens on 18810 to 18819, 18830 and 18831. **Run one at a time**: two at once in a work folder
  build the same row into the same file, and one stops with "did not build".
- The first run in an empty `<work>` builds its rows one by one: about 8 minutes, part of the rows copied in. Later runs start at once.
- They run at 60 ticks a second of real time, because many tables have clocks of their own.
- Tried in this form on the default branch: `tests.ps1`, `linux-check.sh`, `rockers`, `visit 1`, `keys 4`. Not again: `keys 0..3`, `visit 2`.
- The program behind `wall-run/` no longer fits the code (the inventory now takes its orders from the Game I/O board); `visit 1` moves the
  same wall. For soil numbers use `pond_ground_dig_test`.
- `power_latch_test <empty folder>` and `house_power_delivery_test` need the coordinator's build tree.

**Linux syntax check** (about a minute), Git Bash: `MSYS_NO_PATHCONV=1 wsl.exe -e bash /mnt/f/.../test-graph/linux-check.sh /mnt/f/<nodus> /mnt/f/<work>/linux`.

**The gateway's tests** need `turing` and `speaktome` beside the Nodus folder, so they do not run inside a checkout. Copy `tools` and
`tests` to a folder that has both beside it, then there: `python -B -m unittest tests.test_house_remote_transport`; 21 pass in 10 s.

**Which rockers work**: `python rockers.py` (saved) reads the package `lit-full-house`.

## 5. What was learned

**Recorder power (2026-12-26).** The switch sits on a mains table without video inputs. This lets the
switch receive a press while recorder queues are stalled. Its load feeds the six recorder tables through the
existing rocker circuit. The saved rocker harness used the vine package, real control desk and power delivery, and
six test loads in place of the recorder work rows. All seven latches went off and came back, the other tested machines
stayed on, and the harness reported zero wrong checks and zero failed ticks. See
`F:/scratch/codex-grounds-power-dyno/press/rockers-verify.log`. The unrelated Python dyno row logged a missing
`engine_state` import in that harness. Active recording through a power interruption still needs a play check.

**Dungeon Master controls (2026-12-26).** The gateway adds the package's authored controls to its Living Data map.
Meowdoku reads the registered map through a modular observation provider. With no render host, the saved Lab VCR
returned POWER, FORMAT, REC and STOP on both `look` and `examine`. Fifteen Static DM tests and 27 gateway and photo
tests passed. Those options describe the controls. The Dungeon Master still has no command that operates a rocker.

**The wall, with the real chip** (`wall-run/run-1.5m.txt`) [today]: out at 0.0350 m/s; stopped by the second pull at
0.3483 m, no movement in the next 3 s; back at 0.0350 m/s and at its built place after about 10 s; then **on into the room**
until 0.34 m before the player (0.66, 1.16, 1.54 m inward from 1.0, 1.5, 2.0 m away) or at most 1.60 m. That limit is
declared (the `inward` field of `wall_press_target`, read by `lay_wall_press`), so it is not a fault. The ground got a press
order for each centimetre; its wall face ended at z 4.9943; 29.3 cells (6.3 m³) went into the count of pushed-out soil and
none came back.

**Number keys and hotbar** (`hotbar-run/run-1..4.txt`, pictures beside them) [today]: Room editor into slot 1 and in the
hand by E; keys 1 and 2 choose between it and the shovel; the shovel digs and fills; the 9 mm pistol fires once, then is
empty; key 0 still answers after 200 presses; a head that connects late gets the bar. Passing a picture through with nothing
changed: 0.013 to 0.020 ms.

**Browser players** (`visitor-run/run-1.txt`, `run-2.txt`) [today]: a visitor enters, takes the Room editor and the shovel with
E, chooses with the keys, moves and stops the wall, digs and fills; the window player's hand and slot are untouched; leaving puts
both tools back and stops the wall they had set moving; coming back they can take them again. 26 checks, 0 wrong. Limits:
- A visitor whose connection drops without the page's leave message keeps the tool. A page refresh does send it.
- Made parts and anything not portable stay with a visitor who leaves. A banned player's tool is not put back.
- A visitor's pull has no check for things in between: the nearest wall within 2.4 m takes it.
- Soil boxes past the 3,072 follow only the window's player.

**The belt in the page and the "I" page** (`visitor-run/run-1.txt`, `run-2.txt`, `run-window.txt`, `carried-page.png`) [today]:
- One newest record of everybody's things leaves the inventory (`belongings`; its layout is in `inventory.h`). It goes to the
  gateway over the data dish and to the head over port 18819. Each reader asks for it when it connects (order 11,
  `inventory_tell`). The gateway sends a page only its own player's things.
- A browser asks for a carried item with 16 + its number (from 0) above the action flags; 1 to 10 are the slots, 11 to 15 refused.
- The lay writes `items.json` and `items.rgba` (11 MB, 409 pictures for 1,368 items) beside `data-ports.json`; the gateway serves
  them as `/api/items` and `/api/items/<n>.png`.
- The head's file holds the pictures twice (hotbar and carried page): 21.6 MB, and drawing them once takes 16 to 30 s in an
  unoptimised builder, 2.4 s in an optimised one.
- **Two streams on one port**: the hotbar and the head's graph link both had 18816. Found and fixed on the main line (`585aab2`);
  the builder now refuses it.

**Soil:** undisturbed ground barely packs (a wall moved 10 cm: 9 % packed, the rest pushed out); loose loam or clay fill
takes 82 to 84 %, sand 70 %. A wheel sinks 10 cm into loose fill and leaves no mark on lawn. Where the numbers come from,
with links, and the measurement against Tang et al. 2009: `notes/soil-packing-design-2026-12-25.md`.

**Traps**
- A cable has to be laid by the later of its two ends. Offices are laid before objects (the inventory), so inventory cables
  belong in `lay_inventory` (`build_objects.cpp`), not in `build_offices.cpp`.
- Letting go of an item (put away, dropped, stored) sets the chosen slot to 0: the hand is empty until a number is pressed.
- The ground runs its dig, fill and press without a clock. **Nothing is cabled to its room clock**, so water movement and
  collapse would not run [read]. `build_timing.cpp` says the House Clock is not laid.
- 109 of the 205 wall parts belong to two walls and follow both.
- A new export loses the Room edit chip (section 3).
- The floor audit sees no hole as small as 0.42 x 0.33 m.
- The packing law exists twice: SymPy in `engine_toy/excavation_water.py` and, for the test, `nodus/tests/soil_laws_reference.h`.
  `engine_toy/soil_laws_reference.py <that file>` writes the second from the first [today: same laws].

**Faults found, not fixed**
- `stb_easy_font` draws an 8 that looks like a 9. The hotbar adds the missing stroke itself; every other Nodus picture that
  writes with that font still has the fault.
- `dimmer_law.py:60`, the SymPy hang above.
- `test_led_parts.py::test_light_groups_reach_the_obj_under_each_placement` fails, on the default branch too (missing
  `material_catalog`).
- The garage's service bay floor is 3.0 m down; inspection pits are 1.5 to 1.8 m, so nobody could reach a car from it.
- The studio tripods' legs do not follow when the photo desk raises a camera by more than about 28 cm or lowers it by 10 cm.

## 6. Next steps, in order

1. **Inspect the saved vine lay.** The 2026-12-26 file check is done. The Play check waits for an approved start.
   In the Play window: the shed at (17.84, -20.50), look at the Room
   editor, E; it stands in slot 1 of the bar, chosen. Go to the Rumpus Room, front wall, 1 to 2 m away, left click: the wall
   goes away at 3.5 cm a second; click again: it stops; E at the wall: it comes back; click to stop it. Shovel on the lawn:
   E digs, click fills. If the lay stops, look at the three cables in `lay_inventory`.
2. **Play the ten rear switches and the visitor's belt.** The vine lay is saved, with the new head and item assets.
   The checks wait for an approved start. In a browser: Play live, E at a tool in the shed: it shows in the belt under the picture; key 1
   or 2, click at a wall; I shows everything carried, a click takes it. The same with I in the Play window. If the page has a belt
   without pictures, look for `items.json` beside `data-ports.json`.
3. **Connect the remaining rear rockers** (rule in section 1; `rockers.py` counts the original set). Each machine has an
   outlet on its rack's power strip. Ten additional circuits are in the vine lay (N `778e1d0`), awaiting play: press
   the TV's rocker: the TV goes black.
   - **The recorder (`lab-vcr`).** Circuit committed as Nodus `15b2140f`, and its isolated power test passed.
     The owner requires isolated proof that text can restore the recorder while the VCR and picture path are down
     before any full lay or live cut. The Machine Sim extension now lists the POWER control. Wiring a text command
     to the rocker and proving recovery are still open.
     After an approved lay and start, press its rocker during a recording, check that the machine goes dark, and press it again.
     Check that the recording path can run again and record what the player sees during the interruption.
   - **The 19 that make the picture or carry the players**: the workers, renderer, lights, HDR, mixer, materials, tensor library,
     server, camera, geometry filter, Game I/O, joystick reader, projector, SpeakToMe bridge. Connect them all. Test of each: it
     stops at its own rocker, nothing crashes, and it starts again when its rocker is pressed again. What the player loses
     meanwhile is the game. Not looked at yet: whether a press still arrives while Game I/O or the server is off.
   - **The 18 with no board in the house** get the ordinary power board with the switch, not an exception: the 11 synth rack
     machines, the lab's coil winder, fume extractor, power strip (pdu) and network switch, the house network switch, `photo_power`,
     `linear_amp`. The power strip and `photo_power` feed other machines: switched off, those go dark too.
   - **The etcher and the assembler** whole: their rockers must also stop their part of the Fabricator Server's card.
   - Not checked: whether any powered machine has no rocker at all. Such a machine gets one.
   - To add one: a line in `rocker_circuits` (`house_build.cpp`) with the machine's tables in laying order, and
     `machine_power_board` in place of `power_board` where each is laid. The mains outlet, the wires and the paddle follow from it
     (`build_power`, `wire_rocker_circuits` in the last stage).
   - A table that waits for its inputs never sees its mains: give it a small table beside it for the switch, as the Room edit card
     has (`<card> mains`). Its latch's "power good" goes to the asker, which holds questions while the card is off.
   - Known: with the radio mast off the TV keeps its last picture (no signal is not drawn). Presses made on a control of a dark
     machine wait on its cable, up to 8, and act when it is on again.
4. (Done: the "I" page, `a434056`.)
5. **Ground over deep rooms.** The package gives floors, not ceilings. Write each room's roof height beside its floor in
   Turing `machine_studio_property_target.py`, read it in `read_ground` (`build_outdoors.cpp`) into `GroundModel::Keep::high`.
   Check: cut turf over the freight hall and dig to its roof. Do not dig through the dig banks.
6. **Soil to the wall's face.** `GroundModel::kept_out` drops a cell that only partly overlaps a room. Say to the owner in one
   sentence if a new cell shape is needed.
7. **The dyno desk's screen** needs a port on the renderer (`phong_*`, the fast-base-shader lane): agree with that lane.
   Then the garage rollers turning at the drums' speeds.
8. **A pressed rocker, button or knob seen to move: not started, nothing written.** The coordinator said yes: the control desk
   (`control_desk`) sends the pose, like the photo desk's stands. What I found [read in the package `lit-full-house`]:
   - All 190 controls that do something are drawn as a part of their own (`control_parts.py`), but only 2 have a pose of their own.
     148 share their machine's pose and 40 have none. **So it needs an export**, no Turing compile.
   - In Turing `machine_studio_property_target.py`, just before `for index,pose,members in chassis_poses`: give each such control the
     next pose in `owners`. `inventory_chassis_poses` then lists it by itself, so it still travels with a machine pulled out of the
     rack. Skip controls that already move (`service_pointer_poses`, knob mounts, `shifted_controls`). Write that pose in a **new**
     record: the last-but-one number in `face_control` is the stand a control is pressed on, a different thing. Codex has
     uncommitted changes in that file.
   - In `board_controls.cpp`: a new last output "moved controls" (`WalkEdit::pose`), cabled to the walker's `edits` as the photo
     desk's "stands" is (`build_objects.cpp`). A button goes in along its normal and comes back; a rocker tilts about its `right`
     axis and stays, starting where its `power_switch` starts (HAL's starts off); a knob turns a step a press. `ControlDeskSettings`
     is at version 5; give the new pose version 6.
   - Open: a control on a photo stand needs the stand's pose and its own combined.
9. The rest: collars round the pipes; the lab room's purpose and pockets; a working notebook and terminal in the office from
   existing panel rows; the shovel's aquarium, shoring and wheelbarrow (the old handlers are in Turing before `01f1b5fa0`,
   `src/compiler/machine_desktop_runtime/house/studio_property_scene.cpp`); a crystal on the Room edit card; the ground's
   clock; moving joints on the studio stands; more than 3,072 soil boxes.

**What a lay needs from this lane:** `nodus_house_build` and the rows `inventory`, `game_controller`, `sdl_input`, `hotbar`,
`carried_view`, `house_map`, `wall_press`, `pond_ground`, `pixel_hold` and `card_asker` rebuilt; a gateway restart; the head canvas laid with its peer file, because the hotbar and the carried page live there; an **export** for the stands and tripods;
the Room edit chip copied in again; **no Turing compile** for this lane (the first package after 12-25 makes the avatar law again, see `00-coordinator.md`).

## 7. Waiting on the owner

| Question | My recommendation |
|---|---|
| A wall coming back in goes past its built place, up to 1.60 m. Stop it there first? | Yes: stop at the built place, and only a new pull or use goes further in |
| Soil a wall pushes out: a heap on the lawn, or a count as now? | A heap; the old shell had one |
| A raised work platform in the service bay, under the pit? | Yes, about 1.6 m below the garage floor |
| When the owner has seen packing: remove the dig banks and let the ground take their place? | Not to be asked before they have seen it |

Decided, do not ask again: section 8 of `00-coordinator.md`, and the table in section 1. **Every machine goes off at its own power
switch, whatever it interrupts** (owner, 12-26). Footsteps do not press soil for now.
Always needs a yes: merge, push, export or lay, a Turing compile, deleting, anything that restarts the house.

## 8. Still running

Nothing. No server, no background process, no remote job.

## 9. First message

> You take over the lane "grounds-power-dyno" of this project: the house's soil, rear power switches, dyno, rooms, inventory
> and studio stands. Read `F:\nogodsnomasters\engine_toy\bulletin\crossover-to-codex-2026-12-25\00-coordinator.md`, then
> `grounds-power-dyno.md` beside it, then the first section of `F:\nogodsnomasters\AGENTS.md`. Change nothing while you read.
> Then open your own checkouts with `checkout_open`, branch `codex/grounds-power-dyno`, for the repositories a step needs. It starts
> from the default branch, and all earlier work of this lane is on it: there is no other branch to merge and nobody else
> works on this lane. Test programs, notes and orders are in `saved-scratch/grounds-power-dyno/` beside the document. Tell me what the
> running house has of this lane, and start at the first step of section 6 that is not marked done. Do not lay, push, merge into the
> default branch, delete, restart the house or start a Turing compile without a yes. Every machine gets a power switch that really
> switches it off, whatever that interrupts: being able to break the game is part of the game. After each commit bring sections 2, 5 and
> 6 of `grounds-power-dyno.md` up to date. Say of each thing exactly how far it got: committed, test passed, running in the house, or
> played.
