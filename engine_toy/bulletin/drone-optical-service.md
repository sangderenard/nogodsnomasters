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
