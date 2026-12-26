# Panorama places and the video that holds them (2026-12-24, owner's method)
Places: `places-density.json` (1,051; spacing 0.5 m on busy lines to 4 m), in walking order in `frames.json` (floor, x, floor height, z, spacing); eye = floor + 1.65 m.
Patch: 16 indoor neighbours and 8 garden neighbours, 4096x2048, `lit-lab-house` package, built `phong_raster_test` views stitched by `stitch.py`.
| per frame | every frame a key | key every 8 |
|---|---|---|
| x264 crf16 (the recorder's setting) | 0.17 MB indoor, 0.24 garden | 0.10, 0.15 |
| hevc crf20 | 0.09, 0.18 | 0.06, 0.12 |
| av1 crf28 | 0.04, 0.09 | 0.04 indoor (garden not measured) |
Decode on this PC, x264 all keys: 21 ms a frame on 1 thread, 5 ms on 8.
Cross-fade between neighbours: 11 to 16 dB against the real middle picture, so a tween needs depth. The renderer has a depth buffer but returns none.
Chain (`--panorama`, program time minus loading, RTX 3060, PC busy): 7 runs, 2 to 28 s, middle 9.5 s.
Owner: the panorama mode is to be shader free; the tween would be an AbstractTensor law compiled to WebAssembly and LLVM. Settle the data structure and the tween with the owner before building; no compile without their OK.

The clips `walk-*.mp4` are larger per frame (about 0.44 MB) than the table: at 2 frames a second x264 spends more on each frame. The table was encoded at 30 a second (SSIM 0.999 indoor).

## Which house, and how to make the places again
Source: `F:\nogodsnomasters\studio-game\actor-house\studio-house-lab-native.canvas`, saved 2026-12-24 20:51:13, sha256 `772a846482dc9637...`; its pather row's saved map (10,575,313 bytes, sha256 `c76b7b26bc0b23dd...`) is what `pather.state` holds. Pather library `pather-a566cdc10db83ec1.dll`.

From this folder, after the next house is laid (put its canvas and the pather library it uses; the last argument must be a new folder):

    python remake.py F:/nogodsnomasters/studio-game/actor-house/<new house>.canvas F:/nogodsnomasters/nodus/module_library/bin/pather-<hash>.dll F:/nogodsnomasters/studio-game/build-next/Release/nodus_tensor_core.dll <new folder>

Takes 3.5 minutes at low priority, 8 processes, no GPU; it touches no running house. Tested from an empty folder on the house above: `places.json` and `frames.json` came out byte for byte the same.
It renders nothing. `shoot.py`, `stitch.py`, `encode.py` are the panorama patch and are not part of it.
Check after a new lay:
- floor heights are written in `draw.py`, `dense.py` (0, 3, 6.31, -4.4, -2.1) and `tour.py`; a room at another height is left out until added.
- `crank.py`, `fill.py`, `fillobjects.py` call the row through its ports 11, 12, 13, 17, 19; a pather with other ports or records needs them changed.
- every door counts as open and every object stands where the plan puts it.

## All places in under an hour (measured 21:50-22:00 on the RTX 3060, quieter than the earlier runs; replaces the 9.5 s figure)
`split.py`, 4 runs each, every-light path (`capture_hdr`, 296 lamps): load about 3.0 s; one 320x180 view 3.3 s after loading; six 1024x1024 faces 4.5 s; stitch, exposure and file 1.5 s.
So about 3.3 s of every place is lamp shadows (296 x 6 maps), the same at any picture size and for any eye point: 58 min for 1,051 places before a pixel is drawn.
`capture_hdr` already takes any number of views and draws the shadows once per call; `capture_panorama` hands it six. Handing it many places (40 places = 240 faces, about 4 GB) shares them.
Estimates for 1,051 places, scene kept loaded, not yet run: 4096x2048 about 1.8 h as it is, about 50 min shared. 6144x3072 shared about 1.8 h, or under an hour only if stitching runs alongside. Needs a small caller and a build: owner's OK.

## Done: the raster keeps the lamp shadows (nodus `claude/modal-worker`, 4abd546 and the test commit after it; not merged)
Replaces the estimates above. 4096x2048 on the RTX 3060, scene loaded: 7.2 to 7.7 s with shadows drawn, 2.2 to 2.9 s with them kept, stitching and exposure included. 1,051 places: about 2.2 hours before, about 45 minutes after, saving the pictures not included.
Check: `phong_raster_test.exe <package> x --panoramas 4096` (about 2 minutes; 1024 takes 1). Built with `build-raster-test.cmd` in F:/scratch/modal-worker-raster; run it beside nodus_tensor_core.dll and the other DLLs.
Nodus already takes a panorama of a place on request: a RecordedModeAnchor with standalone=1 on the remote session row's port 18, then board, raster and recorder, which saves take-<ticket>/panorama.webp. Missing: a row that hands out the places one at a time.
Make the places again from the house with the re-laid bright studio (workspace bb9939a), not from this one.

## Taking the places in the house (2026-12-24, late)

Owner's choice: the first full set is **base mode at 2048x1024**. The house takes it itself:

- Row `panorama_places` (nodus, branch `claude/modal-worker`) reads `<house home>/vcr/places/places.txt` once as it loads and asks for one
  place at a time. No list, nothing happens. **Putting the list there and restarting the house starts the set.**
- Road: `panorama_places` -> `remote_session` (pins 19/20, after every journey) -> Phong board -> raster (base shader, live view's exposure,
  no people) -> `vcr_capture` -> `vcr/places/place-<ticket>/panorama.webp` (lossless), `.json`, `.pose`. Not under `take-*`, so old-take
  rolling and the archive refinement leave them alone. A stopped set goes on where it was at the next load.
- Make the list: run `remake.py` on the saved house, then in its folder `python placelist.py <set number> <list>`. Use a new set number for
  each house: a ticket that already names another picture stops the whole list. Set 1 was only a trial, on the 20:51 house's places.
- Measured outside the house (RTX 3060, lit-lab-house, whole chain with the real rows): 41 places in 24 s, so about 10 minutes for 1,051;
  about 0.2 MB each, 0.23 GB in all. The raster is held 0.13 s a place (0.29 s before the stitching was shared among 6 threads; pictures
  byte-identical). Not yet run in a house: graph ticks will add to it.
- Still Python: making the places (map, smoothing, density, order). Not made: the video and the viewer.

## Walking everywhere: the saturating pather job (2026-12-24, late)

Owner: feed the pather a laundry list of places; run it to every map node, the fronts and backs of objects and a dense grid; nothing that goes
out of date when other code changes; written as Nodus work, then fused.

- **In Nodus** (branch `claude/modal-worker`): `path_orders` -> `path_flood` -> `path_sum` -> `path_picture`, header `house/path_work.h`, settings
  `house/path_job.h`. They call the pather's own code (`pather.h`: search, standing places, door leaves) and hold the pather's own map, so a change
  there reaches them with the next build. Laid beside the pather by `build_walk.cpp`; at rest without a list.
- **To start one**: put `<house home>/paths/paths.txt` there and restart the house. First line `job <ticket> <grid, m> nodes objects grid`, then any
  number of `place <x> <floor height> <z>`. Pictures come as `<house home>/paths/walks-<ticket>-<floor, cm>.bmp`. A ticket whose pictures are
  there is not walked again. Or send a `Job` to the canvas port `path_job`, places as float64 [n,3] to `path_places`.
- **Quick run** (`saturated/`, the stand-alone program): garage house, 25 cm grid, 2,551,076 walks, 216 s on 14 threads.
- **The rows on the same map**: 1,285 starting places, 2,342,114 walks, 41,788 km, 196 s on 12 threads, longest visit of the orders row 23 ms.
  Fewer starts than the quick run because places within 20 cm are joined, and the pather's own stair rule is applied.
- Not yet run in a house. The house gives the job a quarter of the processors, so expect it to take longer there.
- **Committed** as nodus `fd3f7ae` (not merged). Checked: `path_work_test`, `pather_test`; `build_walk.cpp` compiles; the four rows run as tables in a
  graph of their own at a 1 m grid, longest tick 22 ms (drawing has its own thread).
- **Fused** (trial `F:/scratch/modal-worker-raster/fuse/fuse_paths.cpp`, against build-next's nodus_headless as it was about midnight and the headers in
  F:/nogodsnomasters/nodus/include then): the four as one row give the same pictures (at most 1 of 255 apart, as two unfused runs are, from the order of
  the sums). Expect no real gain in speed: the time is in the flood's threads.
- **For whoever works on fusing**: a group with no cable in or out is fused without complaint, then never runs: `FusedRow::execute_stack` returns when the
  table has no row ports. The house's four have the two port cables, so they are not affected.
