# House V retrofit test report

January 1, 2027 · House V Dyno Link · Stopped

The three parts under review share the branch `codex/house-shared-merge` in workspace, Nodus and Turing. They include the earlier House retrofit and the [December 31 continuation](house-retrofit-continuation-2026-12-31.md). The Spectral checkout has the same tree as its default at `a61cbff`. No change there is needed for this set.

## Installed controls

The House has 280 rotary controls and 44 faders, excluding 1,831 cable connectors. **89 rotary controls have keyed V photographs.** The remaining [235 controls by machine](house-open-controls-2027-01-01.md) include 191 rotary controls and 44 faders across 45 locations. A search by name alone missed 53 rotary controls. Of the open controls, 19 lack even a base photo and 217 have no desk route. These categories overlap.

The [assembly inspection](house-inspection-2027-01-01.md) returned 952 findings across 106 owners, down from 955. The assembler and dyno cleared the checks. The Light chamber still has ten findings. Twelve compute rack units have empty drop-in circuit definitions. Confirm the carrier, case clearance, headers, ribbon routing, power and return path on each machine. The assembler's own board cannot be assumed to fit a 1U enclosure.

## What ran

The tests used isolated Houses with an authorized Meowdoku graph connection. Both Dyno runs registered 118 canvases. The native test device walked to the fitted controls, opened V, used the photo's embedded control regions and checked signed commands, measured board returns, picture keys and displayed pixels. The earlier House and Shared Merge stayed stopped. All test hosts, publishers and peers exited.

- **Dyno.** The fabricated, soldered card has BIOS, a 16 MHz carrier crystal, timing gate and six signed inputs alongside five buttons. The 15 W inlet rating is a design choice pending load measurement. The first run took each knob one detent forward and back. On the corrected lay a backward turn from zero reached 9,000 rpm on each hold, 3,000 N·m on each brake, full throttle and fifth gear. A forward turn restored zero, the starting picture key and the original screen pixels on all six. The gear mark has low contrast.
- **Interlocks.** Clicking RELEASE in V cleared holds of 1,000 and 1,500 rpm. STOP closed 20% throttle and returned first gear to neutral. The engine was stationary. A running pull, a shift under load and a mains cycle remain open. The rear face is registered in the cellar. Go To reported “Route blocked” and V still showed the front. Check the rear clearance and room assignment before operating the rocker.
- **Light.** The first run moved the Light panel without moving the chamber. The DB-25 cable had followed the last table row when a photo reader was added. The corrected builder connects to the output driver. Three detents on the chamber moved both readings from 1.10 to 1.55 and back. The separate panel knob took both to 0.65 and back. The two boards independently returned keys 2, 3, 2, 1, 2 and both pointer regions changed and restored.
- **Continuous encoders.** The three Light source and four House map encoders each delivered +1 and −1 at the desk. The receiving display and emitted light still need individual checks. Endless encoders use their actual displays for feedback.
- **Cameras and terminal.** Earlier live runs produced Studio Phong shutters from Studio, oblique, overhead and handheld cameras. Physical MIS presses reached Studio, oblique and handheld. The overhead has no mapped MIS button. A mapped SHOOT press and a terminal SHOOT press produced separate product shots. Windows Ctrl+Q released capture, relative mode and grab and restored pointer visibility. Two longer peer sessions lost focus before Ctrl+Q. Investigate the focus and input queue. A terminal surface does not install the photo-server or volumetric programs. Laser power response remains unverified. No ray-traced shutter or Torch enable flag was used for qualification.

## Reproduction and evidence

Use the matching workspace export, Turing package and Nodus lay and device. Follow [the level guide](../../../HOW_LEVELS_WORK.md) and configure the owned graph before launch. Set `NODUS_WORK_PHOTO_MIB=64` before lay to repeat the tested album allowance. It covers V images only. Keep new V and product-shot folders separate.

The builder estimated 1,355,012,863 bytes at full size. Scaling each dimension by 0.216334 reduced the estimate to 66,525,741 bytes. The 97 exposures produced 38 base images and 661 keyed crops occupying 5,915,338 bytes. The two Dyno lays shared the package and album and had byte-identical native work views. Native album replay passed all 89 pointers and 572 adjacent pairs. Earlier live House V Clear tests covered the original 82 pointers. Seven additions were tested live on Dyno Link.

The pre-submission rerun passed 46 workspace tests after the default merge, 18 Turing tests and five native programs covering terminal focus, V, sheet motion, face photography and the photo desk. A separate broad run including symbolic Fresnel and breaker simulations was stopped after an hour. Those extended tests are unverified.

On the development machine the evidence is under `F:/scratch/house-v-dyno/verification`. See `album-replay.log`, `control-register.json`, `run-da0da992/button-checks.json`, `run-d2b14c88/instrument-checks.json` and `run-d2b14c88/DB25-readbacks.json`. The original logs, images, package and canvases remain local.
