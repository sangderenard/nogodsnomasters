# What is here (lane modal-worker, 2026-12-25)

- `scripts/join-modal-worker.sh`, `scripts/watch.py`: for use. The other scripts are a record: they name folders that will go.
- `notes/`: the notes of 2026-12-24; `brief-and-messages.txt` is the whole brief and every message in this lane, dated in UTC.
- `measurements/`: `python tween.py` runs as it is, on the 24 trial panoramas in `trial/` (WebP, quality 92; the numbers match the
  originals within 0.1 dB). `look.py` reads the running house's panoramas. `base-sheet.webp` is a base-mode sample.
- `pather-map/`: the trial's scripts (a record), place lists, and all map pictures; `saturated/` with `full-house.webp` and
  `full-site.webp` beside it is the full set the owner liked. `walk-*.mp4` are the trial walks. `drawn-by-nodus.webp` was drawn by the rows.
- `compiling/`: compiling single tests without the build tree. The scripts now read `F:\nogodsnomasters\nodus` and write to
  `F:\scratch\modal-worker` (make it, with a `tmp` folder, and copy the `.cpp` files there first). **Not run since those paths were
  changed.** `input/pather.state.gz` is the map the stand-alone programs read: unpack it to `F:\scratch\modal-worker\pather.state`.
- Every `.png` has the same picture beside it as a lossless `.webp`: Git ignores `.png` here, so only the `.webp` is in the repository.
- `laws/`: `light_sum` compiled for x86-64 Linux, as it ran on Modal (its source: `turing/examples/nodus_laws/light_sum.py`).
