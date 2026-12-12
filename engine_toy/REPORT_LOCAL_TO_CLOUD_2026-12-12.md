# Report back: the local operator's side, 2026-12-12

An answer to `CONTINUATION_CLOUD_NON_PCB_2026-12-12.md`, item by item, and what else changed in shared code. All
of it is on `claude/vu-bake-amber` (workspace) and submitted for review.

## Changes to code you own or depend on (please read)

* **`pcb.py`: `Connector.lane`.** A connector may bring out one lane of a several-lane pin
  (`Connector("band_3", "split.bands", lane=2)`): the jack's Signal is that lane's (lanes = 1), so a cable from
  it is a one-lane edge. Merged machines keep `channel` and `lane` (the merge used to drop `channel`). Additive;
  `test_pcb` covers it.
* **`pcb_synth.py`: three new boards**, `band_split`, `fft_split`, `fir_split` (below), each with a python chip.
* **`pcb_studio.distributor_board`:** its law is now a Nodus chip, the batched `sync_rows.sync_row`; the
  distributor's OUTPUT_STATE is two lanes (since, last).
* **`cable_factory`:** a `de9-plug` end (a cable D-sub mated with the panel's; `End.gender`).
* **`crt_bench.stacked_bench`:** takes `extras` (a function of the cabled bench returning placements), as
  `racked_bench` does.
* **`ground_law.py` / `rack_ground.py`:** a chassis's Y-capacitor is now the capacitor from live in Norton form
  (j w C V injected, j w C to earth beside it), in the law and its reference solve alike. As a pure current source a
  unit that lost its earth read kilovolts; now it sits on the capacitive divider, under line volts. Units with
  ground terminals fed from an aux strip or the UPS are listed (law `unmodelled`) instead of silently dropped.
  Test: `test_a_chassis_that_has_lost_its_earth_sits_under_line_volts`.
* **`fft_spectrogram.fftfree_config`:** `lanes`, `inverse`, `magnitudes`, `overlap_add` (COLA normalised); the
  analyser's own config is unchanged.
* **`light_table_drive_law`:** the DC supply's current limit (constant voltage until the load would draw more, then
  everything scaled to the limit); reports volts, amps, CV and CC.
* **Default paths:** `cable_bake`, `tone_kernel`, `hot_light_rows` read `TURING_ROOT`, else the `turing` beside the
  workspace (they defaulted to `/home/user/Turing`).
* **`tests/test_rack_ground.py`:** the ground-terminal rule covers powered rack units only (a rack front panel and a
  mains entry), unit by unit; monolights and other free-standing gear are earthed through their cords.

## Your open-work list

| # | Item | State |
|---|---|---|
| 1 | Radio transmitter | **Done** (landed): the camera's hot-shoe transmitter, a receiver dongle (3.5 mm), and a built-in receiver on the sync distributor's IN (its own RX CH DIP and antenna). |
| 2 | Shutter and sync laws; flash pack radio/slave/pre-flash inputs | **Sync done** as a Nodus row (`sync_rows.sync_row`, a lane an output, 50 us ticks: contact closures, not a transient). **Shutter and the flash pack's inputs not done.** |
| 3 | Light-gain calibration constant | Waiting on the user. |
| 4 | Monolights/fresnels as Studio lights; cabinet replacing the stage programmer | Not done. |
| 5 | Detailed spring clip | **Done:** in the detail pass (`lab_instrument._detailed_spring`): lever ridges, pivot pin, steel spring, brass clamp. |
| 6 | Recesses drawn proud; no panel holes | Not done: the OBJ writer can't cut a hole in any panel yet. |
| 7 | DE-9 automation link | **Done:** the synth bench draws it with `cable_factory` (`synth_bench.automation_cable`). |
| 8, 9 | Spectrogram screen in Studio; mono fallback beige | Left to Codex's texture work. |
| 10 | Lowercase in the font | **Done** (landed), merged with your extra glyphs. |
| 11 | Other cables onto `cable_factory`; more ends | Only the DE-9 end added. Not done otherwise. |
| 12, 13, 14 | Conduit; generator chain; battery approximations | Not done. |
| 15 | Max-quality re-renders | Waiting on the user. |
| 16 | Compile the hot-light rows | Not done: compiles belong to the efficiency session. |
| 17 | SymPy laws to AbstractTensor rows | Not done for the seven listed. The sync law went straight to a row instead. |
| 18 | Earth law's native compile | Not done; its compile was stopped at 45 min, and the Norton change above is newer than any compile. |
| 19 | Studio C++ port | Unassigned. |

## New this round: the three band splitters

The user asked for all three kinds, each labelled honestly:

| Machine | Separates cleanly | Reconstructs exactly | Board |
|---|---|---|---|
| Band splitter (`band-split`) | yes | **no** | python chip `iir_coefficients_chip` -> batched band-pass row (`band_split_row`) |
| FFT band splitter (`fft-split`) | yes | yes, a frame late | python chip `crossover_weights_chip` (spectral-analyzer `crossover.py`'s weights per bin), fftfree forward, mask row, fftfree inverse by overlap-add |
| Linear-phase band splitter (`fir-split`) | yes | yes, `fir_latency()` samples late (7873 at 48 kHz) | python chip `fir_taps_chip` -> crossover.py's tree as one row, each low pass a linear-phase FIR on crossover.py's curve, each high side the delayed input less it |

* Every coefficient those rows read that is computed in Python is a **python chip** on the board (nodus's Python
  row), so it can be replaced by a compiled chip later. A python chip runs every tick, so until then the
  coefficients are recomputed each tick.
* Each band has its own jack (`Connector.lane` on the batched splitters).
* Checked through the AbstractTensor rows (not compiled): the linear-phase splitter reconstructs to 1e-9 a fixed
  delay late; the FFT weights sum to one to 1e-12 per bin; tones land in their bands.
* **Not checked:** any of it on native Nodus, and the FFT splitter's resynthesis end to end through fftfree.
* **The FFT splitter's ports (the user's rule):** its band count is `bands_per_octave` over ten octaves
  (catalogue: `fft-split`, and `fft-split/third-octave` with 30 bands). Up to `band_rows.MAX_JACKED_BANDS` (16)
  bands each has a fader and a BAND OUT; past that there are no band jacks or faders, and the bands leave only by
  **SERIAL** (a DE-9, every lane) and **LINK** (an RJ45 with the network board: PHY and REST chip). LINK's
  manifest adds `GET /history` (the last `HISTORY_FRAMES` = 256 magnitude spectra, kept in a DRAM chip the mask
  row writes) and `GET /bands`, beside a PUT for each control. The octave splitter has both: its ten jacks, SERIAL
  and LINK.
* **The FFT splitter's MODE switch:** LINEAR is the fftfree path (bins evenly spaced in Hz, grouped into bands by
  crossover.py's weights: at small sizes the lowest bands are under-resolved). MUSICAL is spectral-analyzer's
  invertible constant-Q transform, `torch_nsgt.CQ_NSGT`, as a **python chip** (`band_rows:musical_split_chip`): it
  transforms the last `MUSICAL_WINDOW` (4) frames and puts out the centre frame, a band the inverse of that band's
  coefficients alone, the top band the rest, so the bands sum to the input exactly, 2 frames late (checked to
  1e-12; a 1 kHz tone 0.89 in its band). A buffer row feeds both paths and a mode row picks which reaches the jacks,
  SERIAL and LINK.
* **Contract question for the board model:** the FFT splitter's outputs are declared at the transform size; a
  reader at 64-sample packets can't take them until the output is declared at the hop. The REST chip's pins are
  rest_chip's fixed control signals, so `/history` and `/bands` name their pins without a trace (as the controls'
  PUTs do until controls move onto boards).

## Other things the user is holding

* The Studio's saved default object (`turing/examples/meowdoku/deploy/studio_defaults.json`, 12-09) uses the old
  material ids; every Phong render refuses ("migration is required"). Migration or re-save is the user's call. It
  blocks the DC supply's photo.
* The DC supply (`dc_supply_parts`): its readouts aren't fed across placements yet (the light table has no page),
  and it hasn't been photographed.
* The cable solver still solves one cable at a time.

## Handing back

* **Where it is:** everything above is on workspace `claude/vu-bake-amber`; the branch's newest open review holds
  all of it (every earlier review of the branch has landed). Once it lands it is on `nogodsnomasters`:
  merge that into `claude/great-wright-fv56a8` to pick it up. Turing (`claude/machine-page-facing`) and nodus
  (`claude/machine-shell`) have nothing unsubmitted.
* **Yours again, as listed in your continuation:** items 2 (shutter, flash pack inputs), 4, 6, 11 to 14, 17, and
  the review requests. 16 and 18 wait on compile rights; 3 and 15 on the user; 8 and 9 are Codex's; 19 is
  unassigned.
* **New with these three splitters, yours if you take the synth rack on:**
  * Compile the new rows (`band_rows`: `band_split_row`, `fir_split_row`, `fft_split_row`, `fft_combine_row`,
    `band_combine_row`, `buffer_row`, `mode_select_row`; `sync_rows.sync_row`) with the row-tool compiler.
  * Replace the python chips (`iir_coefficients_chip`, `crossover_weights_chip`, `fir_taps_chip`,
    `musical_split_chip`) with compiled ones; until then each runs every tick in nodus's Python row.
    **Done by the cloud worker for the first three:** `band_rows.iir_coefficients_row`, `crossover_weights_row`
    and `fir_taps_row` are AbstractTensor row functions (checked against the old Python to rounding), on the
    boards as nodus chips. `musical_split_chip` (torch CQ-NSGT) is still a python chip.
  * The FFT splitter's output frame declared at the hop, and the band combiners' boards (none yet).
  * Photographs of the three splitters, the FFT splitter's LINK and SERIAL ports, and the DC supply, once the
    Studio defaults are migrated.
