# Survey drone • five-line receiver and optical service

Dark Studio bench record, 31 December 2026. This is a removable instrument and a separate optical test fixture. Only the insert fits the camera ball. The full laser wheel, laboratory power supplies, reducer, coupon and posts stay on the table.

[Studio Phong view of the optical assembly](../../../verification/drone-studio/micro/wheel-phong.png) · [Accumulated opal scatter](../../../verification/drone-studio/micro/420um-reducer-scatter-section.lightbake/pictures/cast-64.png) · [Lower display gain](../../../verification/drone-studio/micro/420um-reducer-scatter-section.lightbake/pictures/cast-4.png)

## Why the source stayed large

The original green phase test recovered a simulated 42 nm coupon movement as 41.94 nm with an underfilled pupil. That established a phase measurement for the light that got in. The larger view exposed a separate problem. The source launches a 3.5 mm beam toward a 1.4 mm stop with a 110 µm hole. In a saved geometric march only 27 of 24,706 forward segments at the stop plane crossed the hole. Another 19,319 passed around the outside. Those are segment counts. They do not measure energy.

A reversed Galilean telescope now fills the aperture with a narrower, nearly parallel beam. Both aspheres use the same N-BK7 dispersion law. The 4 mm entrance lens has a 14 mm design focal length, 668.52 µm centre thickness and 400 µm edge thickness. The 280 µm negative element has a −350 µm focal length, 200 µm centre thickness and 246.21 µm edge thickness. The 532 nm reduction is 40 to 1. A tapered opaque throat surrounds the output cell. Separate detents adjust the positive element axially. These are prescribed positions. A drive and repeatability test are still needed.

| Band | Vertex separation | Geometric exit diameter | Power past both foil faces | Closest secondary ray to clear edge |
| --- | ---: | ---: | ---: | ---: |
| 365 nm | 13.2225 mm | 80.55 µm | 81.43% | 107.87 µm |
| 450 nm | 13.4981 mm | 85.10 µm | 81.60% | 88.92 µm |
| 532 nm | 13.6500 mm | 87.50 µm | 81.50% | 78.45 µm |
| 632.8 nm | 13.7662 mm | 89.28 µm | 80.88% | 72.53 µm |
| 850 nm | 13.9079 mm | 91.40 µm | 79.72% | 66.91 µm |

The first plate was 300 µm thick. When the diffracted pupil was sampled across the common rear baffles, a secondary reflected ray reached 10.82 µm inside the field opening at green and 21.56 µm inside at infrared. The five-line fixture now uses a **420 µm** plate. The clearance column measures the smallest radial margin at the entrance face of the field stop in this aligned ray sample. It does not bound scattered power, diffraction tails or effects of a cocked plate.

## Setting the focusing slide

The [spacing trial](../../../verification/drone-studio/micro/flight-optics/spacing-trial.png) moved the first lens −20, −10, −5, 0, +5, +10 and +20 µm about each nominal setting. For green the nominal spacing gave 81.50% transmission with effectively uniform optical path at the exit. Adding 20 µm raised transmission to 82.01% but introduced 138.7 nm of optical path spread. A controller chasing maximum intensity alone would have made the beam less parallel.

Across those seven samples the smallest peak-to-valley optical path differences occurred at −10, −5, 0, +5 and +5 µm for UV through infrared in order of increasing wavelength. This suggests roughly 0.7 mm coarse travel and micrometre fine adjustment. These are candidate trim settings. The displacement results below use the original nominal spacing. The spacing trial ends at the splitter and does not certify a new measurement or tolerance for the whole receiver.

## What was built

* Five Ø11 mm modules sit on a 12 mm radius at 72° intervals. The two installed Electrofluid programmer banks drive three and two sources. The selected face has to coincide with the common bore and the other four gains have to be zero. The five wheel positions are separate assembly poses. A powered indexer, rotary wiring and position interlock remain open.
* The visible sources use existing emitter profiles. The 365 and 850 nm lines are proposed coherent profiles with assumed linewidth and coherence length. Orange bands identify infrared and violet bands identify ultraviolet. The common kit power, threshold law and can dimensions are engineering assumptions for comparing lines.
* The common-source reflection interferometer uses a bare 45° plate with a 1,280 × 1,200 µm face. Both arms have 1 mm N-BK7 balls, 190 µm rear bores, 15 µm foils and 110 µm front bores. The two outer ball vertices stand 2,400 µm from the splitter pole. Both 200 µm flats sit 230 µm beyond the vertices. The reference flat uses the bench piezo joint. Front-surface returns are the measurement. The chip looks through a 278 µm field opening.
* The detector uses the [OV9281 pitch and array geometry](https://www.ovt.com/wp-content/uploads/2024/05/OV9281-PB-v1.4-WEB.pdf) and a 128 × 128 crop. The camera software's mono sensor back supplies generic quantum efficiency, full well, shot noise, read noise and ADC response. This simulation has no measured band response, minimum shutter, thermal drift or calibrated actuator noise for that part.

## What the pictures mean

The green starburst is a separate LiveLight exposure with opal glass on the table. It uses a green bench source aligned to the same reducer and open head, the native volume bodies and the last 32 of 48 casts at 256 roots per cast. Cells, collars and the long outer barrel are removed for that view. Two display gains show the same accumulation. The picture reveals stray paths. The phase numbers come from the polished coupon experiment.

The reducer uses 257 meridional paths through four physical surfaces, Fresnel transmission, annular power and optical path. Local T4 propagation carries the field through both sides of the launch foil. The reference and sample follow paraxial chief directions from the splitter with the local field as input. The direct arms use the Dark Table glass march with Jones coefficients at the plate and first-surface reflections. A second T4 propagation passes the field stop to the chip. A separate native T4 aperture-rim test returned 2,397 exit records from 22 regions. The end-to-end calculation does not coherently sum all secondary paths. Native wave kernels retain their own internal precision.

Four intensities per pixel are taken at the actual quantized reference positions. At green the codes are 0, 218, 436 and 654. Steps approximate λ/8 of mirror motion. The [phase-shifting method](https://pmc.ncbi.nlm.nih.gov/articles/PMC4928994/) fits the two quadratures and DC from intensity alone. Motion comes from the angle of the summed products between matching valid sites in two exposures, multiplied by λ/(4π). This assumes near-normal piston travel and gives a displacement modulo half a wavelength. The analytic complex field is retained for a separate numerical check. No solver phase or known travel enters the displacement estimator.

[Five-band grating result](../../../verification/drone-studio/micro/grating.png) · [Five-line readings](../../../verification/drone-studio/micro/flight-optics/readings.json)

## A fixed shutter across all five lines

The direct fields at full drive forced automatic exposures between 0.147 and 0.416 µs. Replaying the same fields through the mono sensor at 10 µs clipped 451 to 1,372 pixel sites per band. At a common 2% programmer command, the two bank circuits delivered about 75.9 µW per visible source and 90 µW per proposed UV or infrared source. The fixed-shutter test moved the coupon by 42 nm between sets of four reference poses. All forty sensor frames passed without clipping.

| Line | Sites valid at both positions | Single measurement | Mean of 32 readouts | Readout standard deviation |
| --- | ---: | ---: | ---: | ---: |
| 365 nm | 172 | 42.00 nm | 41.979 nm | 0.015 nm |
| 450 nm | 753 | 41.99 nm | 41.970 nm | 0.021 nm |
| 532 nm | 1,092 | 41.98 nm | 41.980 nm | 0.022 nm |
| 632.8 nm | 1,462 | 41.93 nm | 41.971 nm | 0.023 nm |
| 850 nm | 1,395 | 41.98 nm | 41.966 nm | 0.025 nm |

The repeats draw fresh shot and read noise from the sensor back using the same saved optical fields. All five means are slightly low. Reseating the optics, changing the march sampling, changing the target and fitting real detector curves would test other sources of error. These figures describe one simulated pair of flats. They cannot establish picometre hardware accuracy.

[Five-line plate](../../../verification/drone-studio/micro/flight-optics/fixed/five-lines.png) · [Fixed-shutter comparison](../../../verification/drone-studio/micro/flight-optics/fixed/comparison.json) · [Repeated readouts](../../../verification/drone-studio/micro/flight-optics/fixed/readout-noise.json)

## Servicing the ball

The common cartridge is 8.96 mm across and 16 mm long. The 9.20 mm seat gives 120 µm radial assembly clearance. The shoulder carries the axial datum and the clocking key sets orientation. The model retains it with a 14.8 mm ring at 0.4 mm pitch. The fit check verifies the seated envelope. The current fixed front guides can obstruct withdrawal.

For a future changer, park the ball square, inhibit the source and retract the guides before extraction. Put the clocking slot behind the flange. A hollow tool could engage two holes in the retainer while an independent sleeve grips the plug without rotating the optics. Give the service fixture one empty nest for the removed plug and one for its replacement. Spring contacts and a separable optical input would let the sleeve draw the plug axially. Recheck the datum on a reference flat after every exchange. The tool, contacts and interlocks are proposals.

## Repeating the bench run

Use the workspace's existing engine_toy, Electrofluid, Turing and Spectral Analyzer Python paths. Choose a fresh output directory on the scratch drive. The live picture also requires a native spectral binding with volume-march support. These commands run bench code without launching a house.

~~~powershell
python -B -m drone_phase_bench "$out/flight-optics" --wheel
python -B -m drone_phase_bench "$out/flight-optics" --fixed
python -B -m drone_phase_bench "$out/flight-optics" --readout-noise
python -B -c "from drone_reducer import spacing_trial; import sys; spacing_trial(sys.argv[1])" "$out/flight-optics"
python -B -m drone_phase_plot "$out/flight-optics"
python -B -m drone_phase_photo "$out" --live --section
~~~

For a Studio Phong picture, use `drone_product.product_view` with `drone_laser_wheel.optical_assembly(1)`, the Studio settings host, angle −68, oblique 0.045 and macro enabled. It saves the machine-page region map beside the shot. The optical assembly omits the posts and test wiring.

## Photo studios · Diagram tuner, 1 January 2027

The [light table desk](../light_table_desk.html) publishes [Diagram tuner](../diagram_tuner.html) at `/tuner` on its local origin. The header links the two pages. Run `python -B -m light_table_desk DISK PORT` with the engine and matching Spectral Analyzer on the Python path. This workstation page uses the bench engine on demand. No house or Nodus graph is launched.

Receiver, Reducer, Snoot and T4 rim share the splitter pole as origin. Calipers move along the current square's displayed axes, preserving depth. The desk's nudge_view operation resolves actual stage motion against the same basis. Hold freezes accumulation. Export dimensions records the frame, 3D coordinates, projection, prescription, assembly extents, T4 registration and applied fit as JSON. Full instrument shows the stock article.

Rays use the native live window with exponential decay per burst. Before foil and After foil show T4 sections calculated for the current prescription. Both faces share an intensity scale. Phase hue shows simulated field phase. The 22 outlined patches come from a separate finite-index calibration of the 15 µm steel rim with 7,041 probes and 2,397 wave exits. The wave model includes the openings on both ends of the snoot and foil. The geometric march includes the black anodized sidewalls.

Use Pick glass in the Reducer view. The picker uses the same visible triangle as the glass outline. Each singlet has two editable signed curvatures along +X. Center thickness, conics, material and cell remain fixed. Axial trim changes vertex separation. Trial glass must fit the cell, keep the pupil ordered and clear the snoot.

Choose T4 rim, Right, Before foil, Ocular and Uniform phase. Set A and B to Y = 0 and Z = −45 and +45 µm. Fit both faces proposes a prescription. Try fit on bench rebuilds the glass and traces it. A–B is the target diameter. A single phase is chosen on the starting pupil. The fit minimizes squared complex error against that phase with the original amplitude at each point. Phase RMS uses the original power weights. Line confinement instead retains the original complex samples between A and B and targets zero beyond them on that line.

### Green receiver measurements

The 450 µm long, 120 µm bore snoot cut power outside the opening at the foil from 2.6668% to 0.6825% of source power. The nominal 13.650 mm separation retained 1,095 common detector sites across a 42 nm movement. Increasing it by 5 µm retained only 522. Both tests ran at 532 nm with 2% drive command and 10 µs exposures.

| 90 µm disk at foil entrance | Stock ocular | Two-face fit |
|---|---:|---:|
| Phase RMS at 512², 0.75 µm pitch | 168.01 mrad | 160.64 mrad |
| Phase RMS at 2,048², 0.375 µm pitch | 168.40 mrad | 161.12 mrad |
| Power past foil, finer grid | 81.263% | 81.277% |
| Common detector sites | 1,095 | 1,139 |
| Recovered travel | 41.961 nm | 41.968 nm |
| Clipped sites | 0 | 0 |

The fitted signed curvatures are −5424.938910 and +91.174710 m⁻¹. The central dip deepened while the outer zone improved. The throughput difference is smaller than the grid refinement change. There is no demonstrated power gain. This is one simulated green case. Stock five-line hardware remains unchanged.

The scalar pupil carries the launch phase into both arms. The splitter uses chief-ray polarization. The sensor reads four intensity exposures and recovers relative phase. Native T4 uses float32 real and imaginary planes. The prescription, fit and return reconstruction use double precision.

[Field comparison](../../../verification/drone-studio/micro/diagrams/phase-fit.png) · [Dimensions](../../../verification/drone-studio/micro/diagrams/ocular-flat-90.json) · [Grid refinement](../../../verification/drone-studio/micro/diagrams/flat-refinement.json) · [Motion check](../../../verification/drone-studio/micro/diagrams/flat-return.json)


### Reproducing the compiled page

For the local build use Spectral Analyzer `0b56c97` and a volume-march capable spectral binding. The diagram desk serves exactly the compiled stage, its ABI and Turing's own page shell under `/stages/` from DISK. The build command is `python -B -m build_diagram_fit DISK`. The live desk detects the product on the next refresh. Without those files the same page uses local AbstractTensor and labels the solver accordingly. Both modes send the candidate prescription through the bench.

On 1 January 2027 Turing `728d4831b` stopped in the hierarchy planner at an unresolved type for `_column`'s unsqueeze. Turing `15ae37d59`, the rack power WebAssembly revision, built the same SymPy system via `machine_law_wasm.compile_law_wasm` and its AbstractTensor lowering. The build produced 44,010 bytes of Wasm with SHA-256 `0ea9921ef1f9d592c0bcc756e187f754422d78b139e0836474bce4af485ce750`. A comparison against NumPy on 202 double-precision systems, including a pivot tie, gave maximum scaled component error 1.11 × 10⁻¹⁶. In this mode the browser executes the two-variable linear solve. The damped iteration, glass trace and T4 evaluations run at the workstation.

In the live page the WebAssembly fit from stock returned exactly the same two curvature changes as the local run. The exported values agree at the stored precision. The working 90 µm trial uses the before-foil field. The diagram-only runtime does not model a powered lens-changing actuator.

### Joint wavefront fit at the foil

In **T4 rim**, select **Before foil**, **Uniform phase**, and **Four faces + spacing**.
Use **Stock**, the 120 µm bore and the right-hand view. Set A and B to Y = 0 and
Z = −45 and +45 µm. Press **Fit reducer**. The plot compares the original A–B
diameter trace with the last accepted prescription. The numerical objective uses
all 11,285 disk samples. Rejected steps leave the accepted trace in place.
The receiver controls continue to show the installed glass until **Try fit on bench**.
That action fits both physical lens bodies and applies the fractional spacing trim.
**Selected lens** keeps the other singlet and spacing fixed.

The full fit changes four signed curvatures and the separation together in each
damped correction. It retains the center thicknesses, glass, clear diameters and
conics. The stage accepts ±20 µm translation. All trials keep the same original
complex reference and intensity weighting. A second run initialized with the
earlier ocular fit reached 155.258 mrad. Starting from stock gave the lower
residual in this experiment. This is a local solution at 532 nm.

| Measurement | Stock | Ocular only | Four faces and spacing |
|---|---:|---:|---:|
| Phase RMS at 0.75 µm pitch, mrad | 168.006 | 160.640 | 154.653 |
| Phase RMS at 0.375 µm pitch, 2048², mrad | 168.397 | 161.125 | 155.187 |
| Phase RMS at 0.1875 µm pitch, 2048², mrad | 168.303 | 161.055 | 155.106 |
| Peak absolute phase error at 0.75 µm pitch, mrad | 636.65 | 710.07 | 589.46 |
| Original disk power retained | 100% | 99.731% | 99.681% |

The native fit put the collector faces at −0.123743 and −137.375395 m⁻¹,
the ocular faces at −5076.007085 and +332.058268 m⁻¹, and the separation at
13,668.97846 µm. Both meshes passed the closed-volume check. The joint fit
softened the central dip and reduced outer-zone error. Ring structure remains.
Refitting the result on the 0.375 µm grid accepted no further step.

At this spacing the 16,384-path reader trial used the same 2% source setting,
10 µs exposure and four phase steps for each reading. It recovered 41.954 nm
from a simulated 42 nm displacement, with 1,132 shared sites and zero clipped
sites in either reading. The trial demonstrates reduced phase RMS in the pupil.
It did not improve the displacement estimate over the earlier ocular trial.

[Field comparison](../../../verification/drone-studio/micro/diagrams/train-stock-phase.png) · [Native prescription](../../../verification/drone-studio/micro/diagrams/train-stock.json) · [Grid checks](../../../verification/drone-studio/micro/diagrams/train-stock-refinement.json) · [Reader check](../../../verification/drone-studio/micro/diagrams/train-stock-return.json)

#### Browser receipt

With Spectral Analyzer commit `2e97864`, the same observer feeds accepted forms to
the local and WebAssembly views. Building the train stage with Turing
`15ae37d59` produced a 74,041-byte module. On 100 test systems the compiled
corrections agreed with eager float64 AbstractTensor at stored precision.
The browser run from stock took 107.0 s including 16.4 ms spent invoking 46
linear solves. The designer accepted 19 changes. The workstation traced the
glass, propagated T4 fields, assembled derivatives and checked proposals.
The [applied browser export](../../../verification/drone-studio/micro/diagrams/joint-flat-90.json)
contains the same four bends and trim as the native run, plus the original
and final traces. The fitted trial stays on the diagram bench.

### Manufacturing options for the next solve

The joint fit leaves concentric errors. At the foil entrance the 0.1875 µm
grid puts the first off-axis phase maximum at 4.125 µm radius. With the
original reference held fixed, 155.106 mrad RMS at 532 nm corresponds to
13.13 nm RMS optical path error. An air-to-silica relief directly in that plane
would need about 204 nm peak to valley in the normal-incidence thin-element
limit. The estimate uses the catalog value n = 1.46071. For a transmitted
field with phase error φ, the equivalent local thickness change is
−φ λ / [2π (n − 1)]. Adding a constant to make an etch nonnegative also adds
common phase. Account for it in the interferometer.

[Relief sizing from the T4 field](../../../verification/drone-studio/micro/diagrams/joint-relief-scale.png)
can be regenerated with `drone_phase_plot.relief_scale_plot` using the applied
export. This converts measured simulation error to length. No corrector
has been installed or validated.

| Candidate | Variables to expose | Physical constraints and evidence |
|---|---|---|
| Continuous etched relief | Smooth radial heights on a clear window, axial position, substrate and thickness | [Fraunhofer IOF](https://www.iof.fraunhofer.de/content/dam/iof/en/documents/pb/grayscale-lithography-fraunhofer-iof.pdf) describes ~1 µm grayscale features and etch transfer. Verify depth transfer on a coupon. The [annular exposure experiment](https://www.mdpi.com/2304-6732/10/9/1000) measured 18.8 µm ring width, too broad for this center. [Thermal probe lithography](https://heidelberg-instruments.com/core-technologies/grayscale-lithography/) offers finer resist control. Final glass errors require separate measurement. |
| Glass pair | Separate catalog choice for collector and ocular, followed by a continuous geometry fit | Use each material's Sellmeier curve, measured loss and Fresnel interfaces. Compare fused silica, N-BK7, N-LAK22, N-LASF9 and N-SF11 across the installed lines within valid bands. Check [manufacturer data](https://media.schott.com/api/public/content/38cbbe876d324e03b1881d33f3d26635?v=723d67d6). A uniform material mostly changes optical power and dispersion. |
| Ion-exchanged GRIN | Rod length and a measured radial index profile per process | [GRINTECH](https://www.grintech.de/en/technology/) reports Ag/Li exchange and diameters from 0.2 to 2 mm. The 0.28 mm ocular is in this range. A suitable length and gradient still need verification. The field must bend through the volume. |
| Compositionally graded glass | Dopant concentration versus position, constrained by measured mixing and shrinkage | [LLNL](https://www.llnl.gov/article/46956/3d-printed-glass-enhances-optical-design-flexibility) printed titania-doped silica by varying the feed ratio. This establishes bulk gradient control. It does not establish 4 µm zones in this part. |
| Mixed films and layer stacks | Silica/tantala fraction, layer order, thickness, radial coating profile | [Mixed oxide films](https://www.sciencedirect.com/science/article/pii/0040609094063567) offer composition-dependent optical properties. [Alluxa](https://alluxa.com/learning-center/predictive-modeling-of-transmitted-wavefront-error-in-high-performance-optical-coatings/) illustrates the coupled shift in phase and spectrum. Use complex transmission and reflection versus angle, wavelength and polarization, with measured deposition error and stress. |
| Dielectric metasurface | Validated post or fin geometries, orientation and pitch | [Visible TiO₂ nanofins](https://pmc.ncbi.nlm.nih.gov/articles/PMC5035844/) include a 532 nm example. [Amplitude and phase control](https://pmc.ncbi.nlm.nih.gov/articles/PMC6804926/) depends on polarization. Supply electromagnetic or measured cell responses to the existing Jones operators. The current scalar propagation grid cannot resolve these cells. |

**First experiment.** Place an actual clear carrier near the foil while keeping the
120 µm bore clear. Use the existing Studio phase-slide connection between solids
and T4. Measure a flat carrier first, then fit a smooth axisymmetric relief over
that same carrier. Start with one scale factor for a manufacturable radial
profile. Fit additional radial coefficients only when the simulated fabrication
process can resolve them. Constrain slope, tool footprint, depth quantization,
decenter and spacing. Propagate to the actual foil through the measured stand-off.
Evaluate all five lines with one fixed physical surface, then repeat the powered
return and displacement test. Preserve both field quadratures, throughput and
reference-arm phase. Keep the renderer's enamel fringe approximation out of
this coherent transmission calculation.

### Removable silica cartridge and registration trials · 2027-01-01

The first part now sits in a counterbore at the end of the reducer. The
50 µm thick, 170 µm diameter disk rests against a shoulder and has a separate
retaining ring. A 178 µm pocket leaves 4 µm radial travel. The 120 µm bore
stays fixed. There is a nominal 5 µm air gap from the rear glass datum to
the launch foil. The T4 field traverses the carrier and gap. The lathe,
wave model and inspection drawing share the same signed surface heights.

Use **Load dimensions** in the [diagram tuner](http://127.0.0.1:8947/tuner)
with [the five-line drawings](../five-line-loadout.json) for the green
detent. Pick **T4 rim**, **Right**, **Before foil** and **Phase hue** to see
the field. **Radial microsurface** fits a new master over the caliper disk,
starting from a flat witness with the selected films. **Try fit on bench**
installs the proposal. The linear solves use workstation
`AbstractTensor.linalg.solve` for the radial profile. The two-face and
whole-reducer stages retain their browser solvers.

**Representing a surface.** The smooth version is a shape-preserving
piecewise cubic in radius with 2 µm sites, axial symmetry and a flat seat.
The 90 µm fit uses 24 coupled heights out to 46 µm. The first trial used
all 30 heights and drove poorly illuminated outer rings towards the stock
limit. Those rings are now outside the fit. Larger fits also reserve the
outer land for lateral motion. The drawing reports the maximum slope over
whole segments and a lower bound on local curvature radius. The alternate
etch uses flat annuli at most 16 levels deep, with at least 1 µm radial
lands. These are separate process options. The ±300 nm stock allowance and
site-error distributions are design assumptions. The published
[grayscale process](https://www.iof.fraunhofer.de/content/dam/iof/en/documents/pb/grayscale-lithography-fraunhofer-iof.pdf)
and [etched optics](https://focuslight.com/product/micro-optics-component/etched-micro-optics/diffractive-optics/)
inform feature sizes. Neither establishes production yield at 2 nm RMS.

**Transmission.** Front and rear lists each follow the incident light in
order. Each entry is a measured material and a thickness in nm. The stack
recursion includes absorption, internal reflections and complex phase at
normal incidence. It subtracts the displaced air path. The substrate uses
the first transmitted beam with T4 propagation in silica. This model omits
recirculation between opposite faces of the carrier, film stress, scattering
from roughness, angle-dependent coating polarization and vector diffraction at
individual terrace edges. The surface departure is a thin phase screen.
The studio mesh represents the glass. Read the T4 layer for the coating
effect. The tables are from [Franta et al. on MgF₂](https://refractiveindex.info/?book=MgF2&page=Franta&shelf=main)
and [Rodríguez-de Marcos et al. on oxides](https://doi.org/10.1364/OME.6.003622).
See also the [multilayer derivation](https://arxiv.org/abs/1603.02720).

**Assembly check.** The first integrated bake dropped 45,984 of 46,464
corrector triangles at the general scene area cutoff. Spectral Analyzer
`ed13f9e` keeps finite, nonzero triangles in declared optical volumes and
still checks closure and winding after packing. The original failed input
passed that check on replay. The full assembled green view baked with 85
parts besides the emitting face. Each detent assembled with 86 nodes, five
emitters and one closed corrector. The wheel has one stationary reducer.
Changing cartridges and setting the separation for a different line are
explicit service operations. There is no automatic glass exchanger.

#### Five individual prescriptions

RMS phase in mrad on a 90 µm disk before the foil, referenced to that
wavelength's flat carrier, with its piston held fixed. The verification grid
was 2048² at 0.1875 µm pitch. Displacement comes from the powered four-step
reader with the smooth uncoated surface, a 42 nm witness translation, 16,384
pupil samples, 2% drive and a 10 µs shutter per step. Neither position
clipped. UV and IR use the wheel's design emitters.

| Line (nm) | Flat carrier | Smooth | Stepped | Measured motion (nm) | Shared pixels |
|---:|---:|---:|---:|---:|---:|
| 365 | 366.10 | 35.99 | 49.47 | 42.003 | 514 |
| 450 | 205.51 | 32.43 | 41.07 | 41.962 | 804 |
| 532 | 143.94 | 26.07 | 31.23 | 41.952 | 1120 |
| 632.8 | 123.32 | 18.56 | 25.72 | 41.995 | 1432 |
| 850 | 119.79 | 11.24 | 18.39 | 41.959 | 1642 |

The [one-insert comparison](../../../verification/drone-studio/micro/diagrams/cross-line-comparison.json)
kept the green surface while changing the emitter and its axial setting.
At 1024² it left 284.0 mrad on UV, 117.8 on blue, 69.7 on red and 97.7 on IR.
Matched inserts gave 36.0, 32.3, 18.8 and 11.2 respectively at that grid.
`drone_optical_loadout.install(index)` validates wavelength and separation
against the actual source and builds the selected assembly.

[Convergence data](../../../verification/drone-studio/micro/diagrams/relief-verification.json)
and [powered readouts](../../../verification/drone-studio/micro/diagrams/reader-smooth/fixed/comparison.json)
are separate checks. On green, the [transmission controls](../../../verification/drone-studio/micro/diagrams/reader-controls.json)
gave 81.41% without the plate, 75.87% with the uncoated smooth plate and
78.55% with a quarter-wave MgF₂ film on each face. Thirty-two repeated
reads per control put both bare and coated displacement scatter near
0.022 nm. The phase improvement has yet to earn a distance-precision claim.

#### Fabrication and reseating

**Fabricate** makes one serialized continuous surface. Each patterned
radial site draws a fixed independent Gaussian height departure. Each
installation draws a fresh position uniformly over the allowed seat area.
**Reseat** retains the measured heights and serial. **Align by fringes**
uses the centered master and four witness displacements of ±0.5 µm on Y
and Z to calibrate the response of normalized fringe modulation. A bounded
two-axis least-squares correction is accepted only when measured residual
falls. The controller gets no seat coordinates, simulated phase map or
surface errors. The test instrument knows the applied movements. It rejects
clipping, zero signal and indistinguishable axes. Two micrometres of the
available radial travel are reserved for adjustment. **Export dimensions**
records the master, actual surface, pose, serial and trim history. **Restore
master** returns to the drawing for a fresh fabrication.

[Mounting trials](../../../verification/drone-studio/micro/diagrams/reader-rolls.json)
used four paired random surface patterns, scaled at two grades, and paired
seat draws at three clearances on coated green glass. These are 24 conditions
with eight noisy displacement readings before and after each trim.

| Maximum radial offset | 2 nm site σ, seated → aligned (mrad) | 10 nm site σ, seated → aligned (mrad) |
|---:|---:|---:|
| 0.25 µm | 28.91 → 28.48 | 56.65 → 56.57 |
| 1 µm | 38.47 → 29.30 | 62.64 → 57.46 |
| 2 µm | 58.07 → 29.92 | 77.59 → 57.64 |

Pooled displacement RMS error across 192 readings per state was 0.0327 nm
before and 0.0312 nm after. Start with the 2 nm grade and compare a passive
0.25 µm seat with a 2 µm seat plus active trim. These are simulated design
points. Production limits require more independent parts, angular and
axial errors, thermal drift, thread runout, backlash and a physical mount
with characterized actuators. Current alignment moves the bench pose.
The detector arms are reused only at fixed geometry and power. Their
irradiance stacks matched independent fresh traces exactly at both coupon
positions. The [figure](../../../verification/drone-studio/micro/diagrams/cartridge-test.png)
can be regenerated by calling `drone_phase_plot.cartridge_plot` on the
verification directory.


#### One screw-in part, twelve installations

The live tuner made [die 119124883287005](../../../verification/drone-studio/micro/diagrams/die-119124883287005.json)
from the uncoated green master with 2 nm site σ. After remounting it, the
command was +0.686 µm Y and +1.118 µm Z. The measured residual went from
0.01939 to 0.01165. Inspection after the run found the decenter had fallen
from 1.579 to 0.269 µm. Loading the five-line pack and restoring this die
from its exported dimensions reproduced the same settings, including every
cut height, trim history and final position.

[Another twelve installations](../../../verification/drone-studio/micro/diagrams/one-die.json)
of that exact surface used independent seat seeds 880 through 891 and a
2 µm maximum offset. All twelve improved. The mean decenter fell from 1.380
to 0.247 µm. Seated phase RMS ranged from 39.99 to 88.52 mrad and averaged
68.07. Aligned RMS ranged from 28.46 to 32.13 mrad and averaged 29.88.
Displacement RMSE over the 96 readings at each state fell from 0.0354 to
0.0307 nm without clipping. This measures repeat seating of one die.

To repeat from an exported drawing, use the same Python environment as
the diagram tuner and pass the JSON path as `drawing`. Sensor noise can
change the last digits.

```python
from dataclasses import replace
from pathlib import Path
import json
from diagram_tuner import checked, optics
from drone_registration import AlignmentBench

settings = checked(json.loads(Path(drawing).read_text())["settings"])
spec, cut, spacing = optics(settings)
witness = replace(cut.relief, serial="", shift_um=(0., 0.),
                  heights_nm=tuple(settings["insert"]["witness_nm"]))
bench = AlignmentBench(spec, replace(cut, relief=witness), 1, spacing, check_range=True)
rows = list(bench.trials(diameter_m=90e-6, articles=12, radii_um=(2.,),
                        fixed_part=cut.relief, seat_seed=880))
```

For the paired grade comparison, give the green master a quarter-wave
MgF₂ layer on each side and call `bench.trials(diameter_m=90e-6)` without
a fixed part. The removable insert, its measurement and its service workflow
are bench components. Flight integration and room scanning remain separate.

## Housed phase probe • 1 January 2027

The five-line assembly now has a second mounting option. A removable pod
occupies the left survey flange on the docked drone. The source wheel stays
full size. A 72.8 mm can is longer than the 52 mm ball is wide. Putting the
whole instrument on the flange preserves its free-space beam path and the
front camera's four light panels. The other five stations retain their
survey balls. The original six-ball configuration remains available.

[On the drone](../../../verification/drone-studio/pod/rig56-phong.png) ·
[Reader and reducer](../../../verification/drone-studio/pod/pod-36-phong.png) ·
[Rear contact access](../../../verification/drone-studio/pod/pod58-phong.png) ·
[Service section](../../../verification/drone-studio/pod/section-phong.png)

### How the assembly fits

* Two machined saddles carry the jacket on a rail and the existing 58 mm
  pitch circle. The jacket and end plates enclose all five original laser
  cans and the spindle. Ten holes line up with the individual drive
  contacts. Each color ring identifies a pair. The selected beam goes
  through a dedicated hole in the opposite end plate.
* The ribbed bridge locates the original reducer barrel. A bored end wall,
  a relieved sled and a separate pad locate the interferometer and sensor
  inside the removable lid. The inner end of the sled starts 2.50 mm from
  the splitter on the injection side, clearing the tapered reducer throat.
  The 3.6 mm opening in the lid admits the bench coupon. A flat surface
  larger than the opening cannot reach the recessed working plane.
* The fitted probe uses [the actual green drawing](../phase-probe-green.json)
  with die 119124883287005. It has the same measured heights and trim
  as the exported tuner part. Its live-fit witness differs from the offline
  green master by up to 0.0384 nm at a site. The archived drawing keeps the
  separate witness, fabrication error model and alignment receipt.
* A service change selects the wheel pose, matching optical insert and
  measured lens separation together. The nominal detent files represent
  alternative builds. Only one corrector is installed at a time.

### Preflight

The 143 parts form one connected structure. The installed assembly spans
105.75 × 66.00 × 50.45 mm in its local mounting frame. The polygonal
jacket clears the swept rotating hardware by at least 0.6399 mm radially.
The lowest point of the pod is 196 mm above the highest point of the
deployed graspers, independent of carousel azimuth. The sample stop faces
toward hull −X, at (−259.4, 619.0, 58.0) mm in the docked fixture.

The checks follow the chief and marginal paths through all four prescribed
lens surfaces, then check the physical throat, launch opening, coupon
corners and all ten contact approaches against housing triangles. A full
entrance-width cylinder run straight past the reducer incorrectly flagged
the sled support. The check now follows the actual converging rays. The
continuous T4 field calculation stays on the optical bench. The forward
shutter still gates the illuminators. The camera flank, six-camera stock
configuration and pod are captured in separate machine graphs.

For a new kit, use the same workstation Python paths as the previous
optical bench and include the drone-course worktree's engine_toy for the
Fabricator and airframe. The local studio fixture also uses the existing
ring, docking, cargo and clearance modules. Run
`python -B -m drone_optical_pod OUTPUT_DIRECTORY`. It builds the flight
card through the Fabricator. The stock configuration is the default
`drone_studio.fixture()`. For the fitted configuration use
`fixture(phase_pod=probe(1, drawing=GREEN_DRAWING))`.

[Inspection results](../../../verification/drone-studio/pod/flight-kit/inspection.json) ·
[Packaged machine graphs and photos](../../../verification/drone-studio/pod/phase-probe-kit.zip)

This is a cold mechanical installation. The pod replaces the complete left
ball assembly, including its old raster-controller tail. There is no powered
wheel indexer, onboard laser drive harness or interface from the phase
sensor and piezo to the flight electronics yet. Connect those and repeat
the reference-flat measurement before interpreting any drone readings.
The bench result does not establish flight alignment or a six-head room scan.

## 1 January 2027 · Simultaneous five-line head

The new test article uses five simultaneous paths. The earlier indexed source wheel remains a separate experiment. The two wheels on this head choose the outgoing optic and the finder aperture independently. The normal bench setup uses the protected nose, zero scan, a 50 mm witness and the 5.5 mm focus setting. The dark detent closes either path.

[Studio product photograph](../../../verification/drone-studio/five-focus/olive-case27-phong.png) · [Camera and mesh receipt](../../../verification/drone-studio/five-focus/olive-case27-photo-map.json) · [Light-table results](../../../verification/drone-studio/five-focus/survey-bench.png)

The socket uses 256 circumferential segments and 97 meridian samples. The exposed case parts carry an olive powder finish. The underlying materials still identify the structural parts. Clear apertures, working optics, board and contacts keep their own materials. This finish has no measured spectral response.

The Studio Phong shot at 12° pitch and −15° yaw used the product helper with both faces visible and no mesh reduction. Reference, submitted and Studio opaque plus transparent lists each contained 1,267,504 triangles after resolving printed legends. This count is for that configuration. Changes to parts or markings change the count. Check the three fields in the photo map before accepting a new reference. The local machine-page request limit is 384 MiB. The network limit is unchanged.

### Repeating the measurement

1. Use `drone_five_focus.bench()` and `drone_survey_head.package` to assemble the optics. Use `seated` for the ball, socket and stationary readout. Photograph with `drone_product.product_view` and a current Studio export containing `tactical_olive`. Set `record=True` to preserve the request.
2. Run `node engine_toy/drone_stage.mjs TURING SHOT_DIRECTORY DEFAULTS_JSON TUNER_DIRECTORY CHROME STUDIO_ASSETS_JSON`. The existing directories hold the product request and tuner bakes respectively. The last argument points at the exported Studio assets with their adjacent shaders. This writes the local finder configuration.
3. In the Dark Studio tuner select the projector, protective cover, scanner and finder. Select the focus or grating insert with the finder open. The matrix is valid for one pose, card distance and set of optics. Changing source levels uses the baked response. Moving an optic requires a new bake.
4. Enable the Phong and laser monitor for the low resolution view and the signed exposure difference. The eight virtual film layers use Gaussian response curves and a nominal 10 µm uncoated silicon model. The five illuminated lines are 365, 450, 532, 632.8 and 850 nm. The other film layers can respond to filter overlap. The card return assumes a unit diffuse witness.

Each wheel pose used 85,600 launches with equal inputs. The focused footprint contained five distinct spots. The card received 0.2194% of launch power, with 0.1755% inside an axis-centred 0.715 mm diameter. The grating gave a 2.985 mm diameter for 80% of received power using the central order and two first orders. These are simulated relative readings. The model has no calibrated source wattage or damage threshold.

The insulated card test imposed 100 µJ absorbed in 80 ms. Peak rise was 1.56 K at shutter close and 0.72 K after 250 ms of redistribution. The circuit and flight harness for the new head still need integration and a powered test.
