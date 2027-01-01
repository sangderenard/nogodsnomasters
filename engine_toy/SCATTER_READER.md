# Dark Studio scatter reader

This is an offline Machine Sim bench experiment. It does not launch a Nodus
instance, advance a graph, or change any saved house. The measurement needs
the existing Spectral native kernels and OpenGL compute shader, Turing's
compiler and LLVM toolchain, Electrofluid and the usual Meowdoku imports.
Use the same Python environment as the optical table. On this workstation
the paths for a PowerShell session at the checkout root are

```powershell
$root = "F:/nogodsnomasters"
$env:PYTHONPATH = "$PWD/engine_toy;$root/pcb;$root/turing;$root/spectral-analyzer;$root/turing/examples/meowdoku"
$env:Path = "C:/Program Files/LLVM/bin;$env:Path"
$env:CABLE_DRAPE_TARGET = "python"
python -B engine_toy/scatter_experiment.py F:/scratch/reader-open --mm 280 --wave
python -B engine_toy/scatter_experiment.py F:/scratch/reader-cap --mm 280 --capped
python -B engine_toy/scatter_experiment.py F:/scratch/reader-unplug --mm 280 --unplugged
```

Each run requires a new output directory and uses its own server disk.
`--drive 1 0 1` sets the green, red and cyan controls in programmer order.
The nominal laser power and supply-current estimates come from the bench kit.
The drive report covers the three laser branches. Receiver, link, controller
and server electrical overhead remain unmeasured.

## Following a sample

1. `scatter_mirror.dark_lab` retains the laboratory stage, breadboard, source
   machines, programmer, pots, copper leads and sensor card. The circular
   carrier has a central receive channel. The three offset beams hit different
   relief patches. Each laser has 1,024 equal-area disk samples.
2. T1 intersects the placed facets. `geometry.npz` retains landings, reflected
   directions, fractions, wavelengths and facet IDs. Gaps have zero weight.
   The Turing LLVM vector program transforms points and directions separately.
3. T1 hits the card. With `--wave`, the native T4 propagator samples one
   facet at five incidence angles and each wavelength. The resulting
   `facet.npz` is specific to that card distance. Each facet uses its own
   projected chief ray and interpolated intensity. This estimate neglects
   coherent interference between facets, polarization and partially
   illuminated edge shapes. It does not model a measured coating.
4. `scatter_return.receive` connects diffuse landings to samples of the
   circular entrance pupil via the return flat. It checks the cap and card
   with the native tracer and marches through the actual N-BK7 mesh.
   `measurements.npz` separates the incident card map from the 32 by 32
   return raster. Band isolation assumes separate exposures. A return is a
   simulated optical power estimate. ADC response, noise and time-of-flight
   electronics are unmodeled. The three spot fields are spatially offset.
5. In the plugged configuration the two placed LC connectors and both
   mates resolve to the lossless PCB cable. The bench calls the transmitter
   and the photo server's raster chip using that pinout. The existing
   order worker prints the result. No scene, range, triangle or target
   colour buffer is sent across the link.

## Reading the server disk

The fitted raster chip exposes its last receipt at `GET /raster`. A receipt
identifies an immutable raw capture by its packet digest. The order route
`PUT /orders/submit` accepts `{"raster":"<digest>"}` for a false-colour
preview, or an additional `"band":0` for a single 16-bit plane. The preview
assigns the longest, middle and shortest wavelengths to red, green and blue.
All channels share one peak scale per exposure. Use the archived NPZ
(`wavelengths_m`, `watts`, `samples`, `sequence`) for quantitative comparisons.
A capped shot is a valid dark frame. No packet leaves the previous receipt intact.

The bench command tests the placed PCB interfaces and disk worker. Live
player plugging, row installation, shutter timing and the drone flight
connection still need level integration. The 52 mm aimable shell in
`scatter_ball` is a packaging study with its own uncalibrated transmitter.
It cannot inherit the large bench head's calibration.
